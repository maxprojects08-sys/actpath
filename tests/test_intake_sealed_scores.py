"""The sealed intake scores published in submission/intake_understanding.md match the committed score files."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = (ROOT / "submission" / "intake_understanding.md").read_text(encoding="utf-8")

SEALED = {
    "intake_blind_120": "5f41d97e15339a1dd8137b46e1e3f18e34e501194cfa903dee1f265a83abcc21",
    "intake_holdout2_200": "77f8dc9b977cadc5afe8a7a5be157a0aa0377dea5e6bbe46ef2c8726584c6839",
}


def test_sealed_sets_unchanged_since_scoring() -> None:
    for name, digest in SEALED.items():
        assert hashlib.sha256((ROOT / "tests" / f"{name}.json").read_bytes()).hexdigest() == digest


def test_published_sealed_scores_match_score_files() -> None:
    for name in SEALED:
        overall = json.loads((ROOT / "submission" / f"{name}_score.json").read_text(encoding="utf-8"))["overall"]
        assert f"**{overall['understood']}/{overall['total']} " in REPORT, name
