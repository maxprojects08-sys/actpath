"""Exhaustive Cypher-engine vs reference-engine parity (scripts/exhaustive_parity.py)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.exhaustive_parity import (
    AS_OF_DATES, JSON_PATH, NONE, all_combinations_count, combinations, is_valid, profile_for,
)

ROOT = Path(__file__).resolve().parents[1]


def test_validity_rule_only_drops_annex_iii_facts_without_a_point() -> None:
    assert is_valid("4(a)", True, True)
    assert is_valid(NONE, False, False)
    assert not is_valid(NONE, True, False) and not is_valid(NONE, False, True)
    points, practices = ["1(a)", "4(a)"], ["social_scoring"]
    rows = combinations(points, practices)
    # Dropped: no point with profiling and/or exception = 3 of 4 flag pairs.
    dropped = (len(practices) + 1) * 2 * 2 * 3 * len(AS_OF_DATES)
    assert len(rows) == all_combinations_count(points, practices) - dropped
    assert len({tuple(row.values()) for row in rows}) == len(rows)


def test_exception_profile_uses_the_eval_case_facts() -> None:
    profile = profile_for({"point": "4(a)", "practice": NONE, "role": "deployer", "public_body": True,
                           "profiling": False, "exception": True, "as_of": "2027-12-03"})
    assert profile.annex_iii_points == ("4(a)",) and profile.possible_prohibited_practices == ()
    assert profile.exception_no_significant_risk and profile.exception_no_material_influence
    assert profile.exception_task_codes == ("narrow_procedural",) and profile.human_final_decision is True
    assert profile.role == "deployer" and profile.deployer_is_public_body and profile.as_of_date == "2027-12-03"


@pytest.mark.slow
def test_exhaustive_parity_rerun_matches_committed_json() -> None:
    from scripts.exhaustive_parity import run

    committed = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    summary = run(workers=4)
    for key in ("profiles", "matching", "field_matching", "all_combinations", "excluded_invalid",
                "graph_verdicts", "dimensions", "mismatch_patterns"):
        assert summary[key] == committed[key], key
    assert summary["matching"] == summary["profiles"]
