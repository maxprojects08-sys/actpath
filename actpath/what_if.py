"""Compare two screening profiles without overwriting the original result.

`run_rolled_back` is the execution envelope of every what-if: the audit reads run on a
throwaway /tmp copy of the legal store, through one Relate connection whose transaction is
always rolled back. The canonical data/ai_act.rl is only ever read (to copy it).
"""

from __future__ import annotations

import atexit
from concurrent.futures import Future
from dataclasses import asdict, dataclass, replace
import os
from pathlib import Path
import queue
import shutil
import tempfile
import threading
from typing import Any, Callable, TypeVar

import relate

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile, AuditResult
from actpath.db import read_preview, route_reads
from actpath.retrieval import DEFAULT_DATABASE

PROBE_LABEL = "WhatIfProbe"
T = TypeVar("T")


@dataclass
class WhatIfExecution:
    """What actually happened to the store during one what-if (reported by the API)."""

    transaction: str = "not_started"
    store: str = "disposable copy"
    write_probe: str = "not_run"

    def as_dict(self) -> dict[str, str]:
        return asdict(self)


def _scratch_root() -> Path:
    configured = os.getenv("ACTPATH_DATA_DIR", "").strip()
    return (Path(configured) if configured else Path(tempfile.gettempdir()) / "actpath-api") / "what-if"


class _DisposableStore:
    """One /tmp copy of a store and its one writable connection, owned by the worker thread."""

    def __init__(self, source: Path) -> None:
        stat = source.stat()
        self.key = (str(source), stat.st_size, stat.st_mtime_ns)
        root = _scratch_root()
        root.mkdir(parents=True, exist_ok=True)
        self.workdir = Path(tempfile.mkdtemp(prefix="tx-", dir=root))
        self.path = (self.workdir / "ai_act.rl").resolve()
        if self.path in {source, DEFAULT_DATABASE.resolve()}:  # pragma: no cover - defensive
            raise RuntimeError("Refusing to open the canonical store for a what-if transaction.")
        try:
            shutil.copyfile(source, self.path)
            self.connection = relate.connect(str(self.path), preview=read_preview())
            self.connection.autocommit = False
        except BaseException:
            shutil.rmtree(self.workdir, ignore_errors=True)
            raise

    def discard(self) -> None:
        try:
            self.connection.close()  # closing also rolls back any open transaction
        finally:
            shutil.rmtree(self.workdir, ignore_errors=True)


class _TransactionWorker:
    """A single thread that owns the disposable store (Relate connections are thread-affine).

    The copy and its connection are reused across what-ifs: no transaction on it is ever
    committed, so its data stays identical to its source. Opening the writable store costs far
    more than copying it (scripts/measure_what_if_latency.py prints both), which is why the
    open connection is reused rather than re-opened for every request.
    """

    def __init__(self) -> None:
        self._tasks: queue.Queue[tuple[Callable[[], Any], Future[Any]] | None] = queue.Queue()
        self._store: _DisposableStore | None = None
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self.copies_made = 0

    def _loop(self) -> None:
        while True:
            item = self._tasks.get()
            if item is None:
                return
            task, future = item
            if not future.set_running_or_notify_cancel():
                continue
            try:
                future.set_result(task())
            except BaseException as exc:  # handed to the caller's thread
                future.set_exception(exc)

    def submit(self, task: Callable[[], T]) -> T:
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._loop, name="actpath-what-if", daemon=True)
                self._thread.start()
        future: Future[T] = Future()
        self._tasks.put((task, future))
        return future.result()

    def store_for(self, source: Path) -> tuple[_DisposableStore, bool]:
        stat = source.stat()
        if self._store is not None and self._store.key == (str(source), stat.st_size, stat.st_mtime_ns):
            return self._store, True
        self.drop_store()
        self._store = _DisposableStore(source)
        self.copies_made += 1
        return self._store, False

    def drop_store(self) -> None:
        store, self._store = self._store, None
        if store is not None:
            store.discard()

    def shutdown(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            try:
                self.submit(self.drop_store)
            finally:
                self._tasks.put(None)
                self._thread.join(timeout=5)


_WORKER = _TransactionWorker()
atexit.register(_WORKER.shutdown)


def run_rolled_back(source: Path, work: Callable[[Path], T]) -> tuple[T, WhatIfExecution]:
    """Run `work(store)` on a disposable copy of `source`, inside one Relate transaction that is rolled back.

    Every read_connection() of the copy's path inside `work` is served by the transaction's
    connection. After `work`, a probe node is written inside the same transaction; after the
    rollback it must be gone, otherwise this fails closed with RuntimeError and the copy is
    discarded. The canonical store is only read (copied), never opened.
    """
    source = Path(source).resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Relate store not found: {source}")

    def task() -> tuple[T, WhatIfExecution]:
        execution = WhatIfExecution()
        store, _reused = _WORKER.store_for(source)
        connection = store.connection
        probe_id = f"{store.workdir.name}-{_WORKER.copies_made}-{id(execution)}"
        healthy = False
        try:
            connection.execute("RETURN 1 AS opened").fetchall()  # autocommit is off: this begins the transaction
            execution.transaction = "open"
            with route_reads(store.path, connection):
                result = work(store.path)
            connection.execute(f"CREATE (:{PROBE_LABEL} {{id: $id}})", {"id": probe_id}).fetchall()
            execution.write_probe = "written"
            connection.rollback()
            execution.transaction = "rolled_back"
            row = connection.execute(
                f"MATCH (probe:{PROBE_LABEL} {{id: $id}}) RETURN count(probe) AS n", {"id": probe_id}
            ).single()
            connection.rollback()
            if row is None or int(row["n"]) != 0:
                raise RuntimeError("The what-if transaction was not rolled back: its probe write survived.")
            execution.write_probe = "discarded"
            healthy = True
            return result, execution
        finally:
            if not healthy:
                try:
                    connection.rollback()
                finally:
                    _WORKER.drop_store()

    return _WORKER.submit(task)


def compare_what_if(
    original: AuditProfile,
    changes: dict[str, Any],
    database: Path,
) -> tuple[AuditResult, AuditResult, dict[str, list[str]]]:
    """Run the same graph-backed audit before and after a hypothetical change."""
    if any(key not in AuditProfile.__dataclass_fields__ for key in changes):
        unknown = set(changes) - set(AuditProfile.__dataclass_fields__)
        raise ValueError(f"Unknown what-if field(s): {sorted(unknown)}")
    changed = replace(original, **changes)
    before = run_audit(original, database)
    after = run_audit(changed, database)
    before_obligations = {item["obligation_id"] for item in before.obligations + before.transparency_obligations}
    after_obligations = {item["obligation_id"] for item in after.obligations + after.transparency_obligations}
    delta = {
        "added_obligations": sorted(after_obligations - before_obligations),
        "removed_obligations": sorted(before_obligations - after_obligations),
        "added_risk_categories": sorted(set(after.risk_categories) - set(before.risk_categories)),
        "removed_risk_categories": sorted(set(before.risk_categories) - set(after.risk_categories)),
    }
    return before, after, delta


def compare_what_if_rolled_back(
    original: AuditProfile,
    changes: dict[str, Any],
    database: Path,
) -> tuple[AuditResult, AuditResult, dict[str, list[str]], dict[str, str]]:
    """compare_what_if inside run_rolled_back; also returns the execution report."""
    (before, after, delta), execution = run_rolled_back(
        database, lambda store: compare_what_if(original, changes, store)
    )
    return before, after, delta, execution.as_dict()
