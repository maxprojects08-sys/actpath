"""Native relate-db vs the vendored Relate WebAssembly build over the same decision.cypher."""

from __future__ import annotations

import shutil

import pytest

from scripts import parity_wasm

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is needed for the WebAssembly side")


def test_canonicalisation_keeps_int_float_and_order_distinct() -> None:
    query = parity_wasm.Query(id="q", category="t", cypher="", ordered=True, rl=False)
    one = {"columns": ["x"], "rows": [{"x": 1}], "error": None}
    one_float = {"columns": ["x"], "rows": [{"x": 1.0}], "error": None}
    identical, total, mismatches = parity_wasm.compare([query], {"q": one}, {"q": one_float})
    assert (identical, total) == (0, 1)
    assert mismatches[0]["explanation"].startswith("number formatting")
    ab = {"columns": ["x"], "rows": [{"x": "a"}, {"x": "b"}], "error": None}
    ba = {"columns": ["x"], "rows": [{"x": "b"}, {"x": "a"}], "error": None}
    assert parity_wasm.compare([query], {"q": ab}, {"q": ba})[2][0]["explanation"].startswith("ordering only")
    assert parity_wasm.canon_rows(ba["rows"], ordered=False) == ab["rows"]


@needs_node
def test_wasm_parity_fast_subset() -> None:
    report = parity_wasm.run(limit=40, write=False, with_rl=False)
    assert report["total"] == 40
    assert report["identical"] == report["total"], report["mismatches"][:3]


@pytest.mark.slow
@needs_node
def test_wasm_parity_full() -> None:
    report = parity_wasm.run(write=False)
    assert report["total"] >= 300
    assert report["identical"] == report["total"], report["mismatches"][:3]
    assert report["decision_cypher"]["sha256"] == report["decision_cypher"]["manifest_sha256"]
    assert report["ai_act_rl"]["identical"] == report["ai_act_rl"]["total"], report["ai_act_rl"]["mismatches"][:3]
