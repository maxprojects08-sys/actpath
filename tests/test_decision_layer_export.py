"""The in-browser console's decision-layer script is current, small and keeps every citation."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

from scripts.export_decision_layer import OUTPUT, render_decision_layer

ROOT = Path(__file__).resolve().parents[1]


def test_committed_decision_layer_script_matches_the_graph_source() -> None:
    script, nodes, relationships = render_decision_layer()
    assert OUTPUT.read_text(encoding="utf-8") == script, "run python scripts/export_decision_layer.py"
    manifest = json.loads(OUTPUT.with_suffix(".cypher.json").read_text(encoding="utf-8"))
    assert manifest["sha256"] == sha256(script.encode("utf-8")).hexdigest()
    assert (manifest["nodes"], manifest["relationships"]) == (nodes, relationships)
    assert manifest["bytes"] < 5_000_000
    creates = [line for line in script.splitlines() if line.startswith("CREATE (")]
    assert len(creates) == nodes and all(" source: '" in line for line in creates)


def test_vendored_relate_wasm_is_the_pinned_release() -> None:
    package = json.loads((ROOT / "web" / "public" / "relate-wasm" / "package.json").read_text(encoding="utf-8"))
    assert (package["name"], package["version"]) == ("@relate/relate-wasm", "1.5.0")
