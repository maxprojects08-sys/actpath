"""Process-local, worker-thread read-only Relate connections for API hot paths."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from threading import RLock, local
from typing import Any, Iterator

import relate

_LOCK = RLock()
_CONNECTIONS: list[Any] = []
_LOCAL = local()
_CACHE_READS: ContextVar[bool] = ContextVar("actpath_cache_reads", default=False)


@contextmanager
def cached_reads() -> Iterator[None]:
    """Enable process-cached reads for one API request/task context."""
    token = _CACHE_READS.set(True)
    try:
        yield
    finally:
        _CACHE_READS.reset(token)


@contextmanager
def read_connection(database: str | Path) -> Iterator[Any]:
    """Reuse API read connections; close ad-hoc/test connections at context exit."""
    key = str(Path(database).resolve())
    if not _CACHE_READS.get():
        with relate.connect(key, read_only=True) as connection:
            yield connection
        return
    connections: dict[str, Any] = getattr(_LOCAL, "connections", {})
    _LOCAL.connections = connections
    cached_connection: Any = connections.get(key)
    if cached_connection is None:
        cached_connection = relate.connect(key, read_only=True)
        connections[key] = cached_connection
        with _LOCK:
            _CONNECTIONS.append(cached_connection)
    yield cached_connection


def clear_read_connections() -> None:
    """Close and clear cached connections (used by tests and process shutdown)."""
    with _LOCK:
        for connection in _CONNECTIONS:
            try:
                connection.close()
            except Exception:  # pragma: no cover - best-effort cleanup
                pass
        _CONNECTIONS.clear()
        _LOCAL.connections = {}
