"""Validate that serverless bundling includes every API runtime file."""

from __future__ import annotations

import json

from api.index import API_RUNTIME_PATHS, PROJECT_ROOT


def test_vercel_runtime_paths_are_bundled_and_not_ignored() -> None:
    config = json.loads((PROJECT_ROOT / "vercel.json").read_text(encoding="utf-8"))
    include = config["functions"]["api/index.py"]["includeFiles"]
    roots = [part.strip().rstrip("/") for part in include.removesuffix("/**").strip("{}").split(",")]
    ignored = (PROJECT_ROOT / ".vercelignore").read_text(encoding="utf-8").splitlines()
    ignored_roots = {line.strip().strip("/") for line in ignored if line.strip() and not line.startswith("#")}

    for relative_path in API_RUNTIME_PATHS:
        path = relative_path.as_posix()
        assert (PROJECT_ROOT / relative_path).is_file(), path
        assert any(path == root or path.startswith(root + "/") for root in roots), path
        assert relative_path.parts[0] not in ignored_roots, path
