"""Shared immutable Relate store fixtures for read-only test suites."""

from pathlib import Path

import pytest

from scripts.build_graph import DEFAULT_SOURCE, create_database
from actpath.db import cached_reads, clear_read_connections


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
    return database
