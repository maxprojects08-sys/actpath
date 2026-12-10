"""Build a portable saved-audit package with integrity and replay metadata."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any
import zipfile

import relate

from actpath.storage import read_saved_audit
from scripts.build_graph import DEFAULT_DATABASE, DEFAULT_SOURCE


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _legal_graph_version(database: Path) -> str:
    with relate.connect(str(database.resolve()), read_only=True) as connection:
        row = connection.execute(
            "MATCH (law:Law {id: 'ai_act'}) RETURN law.graph_version AS version LIMIT 1"
        ).single()
    return str(row["version"]) if row and row["version"] else "unknown"


def build_auditor_package(
    audit_path: Path,
    legal_database: Path = DEFAULT_DATABASE,
    legal_source: Path = DEFAULT_SOURCE,
) -> tuple[str, bytes, dict[str, Any]]:
    """Return a ZIP containing a cloned audit .rl and a replay/integrity manifest."""
    source_audit = Path(audit_path).resolve()
    legal_db = Path(legal_database).resolve()
    legal_json = Path(legal_source).resolve()
    saved = read_saved_audit(source_audit)
    safe_name = re.sub(r"[^a-z0-9]+", "-", saved["system_name"].casefold()).strip("-") or "audit"
    audit_filename = f"{safe_name}-{saved['id'][:8]}.rl"
    executable = shutil.which("relate")
    clone_method = "copy"
    relate_info: dict[str, Any] | None = None

    with tempfile.TemporaryDirectory(prefix="actpath-auditor-") as temporary:
        clone_path = Path(temporary) / audit_filename
        if executable:
            cloned = subprocess.run(
                [executable, "clone", str(source_audit), str(clone_path)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False,
            )
            if cloned.returncode == 0 and clone_path.is_file():
                clone_method = "relate clone"
                info = subprocess.run(
                    [executable, "info", "--database", str(clone_path), "--json"],
                    capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10, check=False,
                )
                if info.returncode == 0:
                    try:
                        relate_info = json.loads(info.stdout)
                    except json.JSONDecodeError:
                        relate_info = {"raw_info": info.stdout.strip()}
            else:
                shutil.copy2(source_audit, clone_path)
        else:
            shutil.copy2(source_audit, clone_path)

        manifest: dict[str, Any] = {
            "manifest_version": 1,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "audit_id": saved["id"],
            "system_name": saved["system_name"],
            "audit_status": saved["status"],
            "audit_file": audit_filename,
            "audit_sha256": _sha256(clone_path),
            "source_audit_sha256": _sha256(source_audit),
            "clone_method": clone_method,
            "legal_graph": {
                "file": "data/ai_act.rl",
                "graph_version": _legal_graph_version(legal_db),
                "sha256": _sha256(legal_db),
                "source_file": "data/ai_act.json",
                "source_sha256": _sha256(legal_json),
            },
            "profile": saved["profile"].__dict__,
            "replay_queries": [
                {
                    "order": run["order"],
                    "name": run["name"],
                    "status": run["status"],
                    "cypher": run["cypher"],
                    "parameters_json": run["params_json"],
                    "row_count": run["row_count"],
                    "touched_legal_ids": run["touched_ids"],
                    "error": run["error"],
                }
                for run in saved["query_runs"]
            ],
            "relate_info": relate_info,
        }
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.write(clone_path, audit_filename)
            archive.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
        return f"{safe_name}-auditor-package.zip", buffer.getvalue(), manifest
