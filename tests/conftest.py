"""Shared immutable Relate store fixtures for read-only test suites."""

from __future__ import annotations

import re
import threading
from pathlib import Path
from typing import Any, Iterator

import pytest
import relate

from scripts.build_graph import DEFAULT_DATABASE, DEFAULT_SOURCE, create_database
from actpath.db import cached_reads, clear_read_connections
from actpath.demo_workspace import seed_demo_workspace

# Opening the 30 MB legal store costs ~0.3 s; the fast suite used to do it ~600 times.
# Read-only opens of the immutable legal stores (the committed store, the session-built
# test store and the API's fingerprinted snapshot copies) are therefore pooled for the
# whole session, per long-lived thread (Relate connections are thread-affine). The pool key carries
# the file's size and mtime, so a rebuilt store always gets a fresh connection. Writable
# opens and every other database (portfolios, audits, sessions) are never pooled.
_IMMUTABLE_STORES: set[str] = {str(DEFAULT_DATABASE.resolve())}
_API_SNAPSHOT = re.compile(r"ai_act-[0-9a-f]{16}\.rl")
_POOL: dict[tuple[Any, ...], tuple[threading.Thread, Any]] = {}
_POOL_LOCK = threading.Lock()
_real_connect = relate.connect


class _PooledReadConnection:
    """A shared read-only connection whose close/exit are no-ops until session end."""

    def __init__(self, connection: Any) -> None:
        object.__setattr__(self, "_connection", connection)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._connection, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self._connection, name, value)

    def __enter__(self) -> "_PooledReadConnection":
        return self

    def __exit__(self, *exc: object) -> bool:
        return False

    def close(self) -> None:
        return None


def _long_lived_thread() -> bool:
    """Pool only on threads that serve many queries: pytest's own and a held-open TestClient's workers.

    Streamlit's ScriptRunner threads end after every rerun; a pooled connection outliving
    them would drop its native results on another thread.
    """
    thread = threading.current_thread()
    return thread is threading.main_thread() or thread.name.startswith("AnyIO worker")


def _pool_key(database: Any, kwargs: dict[str, Any]) -> tuple[Any, ...] | None:
    if not _long_lived_thread() or not kwargs.get("read_only") or not isinstance(database, (str, Path)) or str(database) == ":memory:":
        return None
    path = Path(database).resolve()
    if str(path) not in _IMMUTABLE_STORES and not _API_SNAPSHOT.fullmatch(path.name):
        return None
    try:
        stat = path.stat()
    except OSError:
        return None
    options = tuple(sorted((key, repr(value)) for key, value in kwargs.items()))
    return (threading.get_ident(), str(path), stat.st_size, stat.st_mtime_ns, options)


def _pooled_connect(database: Any, *args: Any, **kwargs: Any) -> Any:
    key = None if args else _pool_key(database, kwargs)
    if key is None:
        return _real_connect(database, *args, **kwargs)
    current = threading.current_thread()
    with _POOL_LOCK:
        entry = _POOL.get(key)
    if entry is not None and entry[0] is current:
        return entry[1]
    pooled = _PooledReadConnection(_real_connect(database, **kwargs))
    with _POOL_LOCK:
        _POOL[key] = (current, pooled)
    return pooled


@pytest.fixture(scope="session", autouse=True)
def pool_immutable_store_connections() -> Iterator[None]:
    relate.connect = _pooled_connect
    try:
        yield
    finally:
        relate.connect = _real_connect
        with _POOL_LOCK:
            entries = list(_POOL.values())
            _POOL.clear()
        for thread, pooled in entries:
            if thread is threading.current_thread():
                try:
                    pooled._connection.close()
                except Exception:  # pragma: no cover - best-effort cleanup
                    pass


@pytest.fixture(autouse=True)
def reuse_relate_connections_during_test():
    """Avoid paying database-open cost for every Cypher query in one test."""
    with cached_reads():
        yield
    clear_read_connections()


@pytest.fixture(scope="session")
def legal_database(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Build the expensive canonical graph once; tests must treat it as read-only."""
    database = tmp_path_factory.mktemp("shared-legal-graph") / "ai_act.rl"
    create_database(DEFAULT_SOURCE, database)
    _IMMUTABLE_STORES.add(str(database.resolve()))
    return database


@pytest.fixture(scope="session")
def demo_workspace(tmp_path_factory: pytest.TempPathFactory, legal_database: Path) -> dict[str, Path]:
    """Seed the five-system demo audits and portfolio once; tests must treat them as read-only."""
    root = tmp_path_factory.mktemp("shared-demo-workspace")
    audits, portfolio = root / "audits", root / "portfolio.rl"
    seed_demo_workspace(audits, portfolio, legal_database)
    return {"audits": audits, "portfolio": portfolio}
