"""Auditor package integrity and replay metadata tests."""

from __future__ import annotations

import pytest

import hashlib
import io
import json
from pathlib import Path
import shutil
import zipfile

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.auditor_package import build_auditor_package
from actpath.storage import save_audit
from scripts.build_graph import create_database

SOURCE = Path(__file__).resolve().parents[1] / "data" / "ai_act.json"


@pytest.mark.slow
def test_export_contains_cloned_audit_and_replay_manifest(tmp_path: Path) -> None:
    legal = tmp_path / "legal.rl"
    create_database(SOURCE, legal)
    profile = AuditProfile(
        "Auditor package demo", "Ranks job applicants", "Recruitment", role="deployer",
        annex_iii_points=("4(a)",),
    )
    result = run_audit(profile, legal)
    audit = save_audit(profile, result, tmp_path / "audits")

    filename, package, manifest = build_auditor_package(audit, legal, SOURCE)

    assert filename.endswith("-auditor-package.zip")
    assert manifest["clone_method"] in {"relate clone", "copy"}
    if shutil.which("relate"):
        assert manifest["clone_method"] == "relate clone"
        assert manifest["relate_info"] is not None
    assert manifest["legal_graph"]["graph_version"] != "unknown"
    assert manifest["legal_graph"]["sha256"] == hashlib.sha256(legal.read_bytes()).hexdigest()
    assert manifest["replay_queries"]
    assert any(item["cypher"].startswith("MATCH") for item in manifest["replay_queries"])
    with zipfile.ZipFile(io.BytesIO(package)) as archive:
        assert {"manifest.json", manifest["audit_file"]} == set(archive.namelist())
        audit_bytes = archive.read(manifest["audit_file"])
        actual_manifest = json.loads(archive.read("manifest.json"))
    assert hashlib.sha256(audit_bytes).hexdigest() == actual_manifest["audit_sha256"]
    assert actual_manifest["audit_id"] == manifest["audit_id"]
