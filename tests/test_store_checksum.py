"""data/ai_act.rl.sha256 is the published SHA-256 of the shipped Relate store; setup.sh/setup.ps1 check it."""

from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_published_store_checksum_matches_the_committed_store() -> None:
    line = (ROOT / "data" / "ai_act.rl.sha256").read_text(encoding="utf-8").strip()
    expected, name = line.split()
    assert name == "ai_act.rl"
    digest = hashlib.sha256((ROOT / "data" / "ai_act.rl").read_bytes()).hexdigest()
    assert digest == expected, "data/ai_act.rl changed: run `cd data && sha256sum ai_act.rl > ai_act.rl.sha256`"


def test_setup_scripts_read_the_published_checksum() -> None:
    for script in ("setup.sh", "setup.ps1"):
        text = (ROOT / script).read_text(encoding="utf-8")
        assert "ai_act.rl.sha256" in text
        assert "?mode=judge" in text
