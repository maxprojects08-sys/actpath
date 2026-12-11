"""Write web/lib/summary.json: the key published numbers, read from the committed evaluator outputs.

The web home page renders this summary on the server, so it can be read without JavaScript
(curl, screen readers that skip scripts, search engines). Nothing here is typed by hand:
every number comes from a file in submission/ or web/public/. Usage:
    python -m scripts.export_web_summary            # write
    python -m scripts.export_web_summary --check    # fail if the committed file is stale
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SUBMISSION = ROOT / "submission"
OUT = ROOT / "web" / "lib" / "summary.json"
REPO = "https://github.com/maxprojects08-sys/actpath"


def _fraction(text: str) -> list[int]:
    match = re.search(r"(\d+)/(\d+)", text)
    if not match:
        raise ValueError(f"no N/M in {text!r}")
    return [int(match.group(1)), int(match.group(2))]


def _row(text: str, label: str) -> list[str]:
    for line in text.splitlines():
        if line.startswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if cells and cells[0].startswith(label):
                return cells
    raise ValueError(f"no row {label!r}")


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def build() -> dict[str, Any]:
    eval_md = (SUBMISSION / "eval_results.md").read_text(encoding="utf-8")
    actpath = _row(eval_md, "ActPath (Relate)")
    keyword = _row(eval_md, "Keyword JSON baseline")
    parity = re.search(r"Parity: [\d.]+% \((\d+)/(\d+)\)", eval_md)
    assert parity
    heldout = _json(SUBMISSION / "heldout_eval.json")
    commission_md = (SUBMISSION / "commission_extra.md").read_text(encoding="utf-8")
    wasm = _json(SUBMISSION / "parity_wasm.json")
    exhaustive = _json(ROOT / "web" / "public" / "exhaustive_parity.json")
    temporal = _json(SUBMISSION / "temporal_eval.json")
    coverage = {k["key"]: k for k in _json(ROOT / "web" / "public" / "coverage.json")["kinds"]}
    intake = {
        name: _json(SUBMISSION / f"intake_{name}_score.json")["overall"]
        for name in ("blind_120", "holdout2_200")
    }
    screen_track = re.search(r"Screen track: (\d+)/(\d+)", commission_md)
    intake_track = re.search(r"Intake track: (\d+)/(\d+)", commission_md)

    def pair(match: re.Match[str] | None) -> list[int]:
        assert match
        return [int(match.group(1)), int(match.group(2))]

    rows: list[dict[str, Any]] = [
        {"label": "Verdicts on our 30-case set", "value": _fraction(actpath[1])},
        {"label": "Exact article assertions", "value": _fraction(actpath[2])},
        {"label": "Exact application dates", "value": _fraction(actpath[3])},
        {"label": "Traps fallen into", "value": _fraction(actpath[4])},
        {"label": "Conclusion claims backed by a returned graph path", "value": _fraction(actpath[5])},
        {"label": "Keyword search baseline, verdicts", "value": _fraction(keyword[1])},
        {"label": "Cypher engine vs independent Python engine, test cases", "value": pair(parity)},
        {"label": "Cypher engine vs independent Python engine, every valid profile", "value": [exhaustive["matching"], exhaustive["profiles"]]},
        {"label": "Duties active on each date vs independent Python engine, case-date pairs", "value": [temporal["pairs_matching"], temporal["pairs"]]},
        {"label": "Native Relate vs Relate in the browser (WASM), identical queries", "value": [wasm["identical"], wasm["total"]]},
        {"label": "Held-out descriptions, verdict after the intake questions", "value": [heldout["verdict_match_after_questions"], heldout["cases"]]},
        {"label": "Commission Article 5 examples, blind, structured screen", "value": pair(screen_track)},
        {"label": "Commission Article 5 examples, blind, from the raw text", "value": pair(intake_track)},
        {"label": "Free-text blind set (no longer sealed), understood after the r4 intake update", "value": [intake["blind_120"]["understood"], intake["blind_120"]["total"]]},
        {"label": "Free-text holdout set (no longer sealed), understood after the r4 intake update", "value": [intake["holdout2_200"]["understood"], intake["holdout2_200"]["total"]]},
        {"label": "Articles with official wording", "value": [coverage["articles"]["wording_exact"], coverage["articles"]["official"]]},
        {"label": "Paragraphs with official wording", "value": [coverage["paragraphs"]["wording_exact"], coverage["paragraphs"]["official"]]},
        {"label": "Annexes with their full official text", "value": [coverage["annexes"]["wording_exact"], coverage["annexes"]["official"]]},
        {"label": "Annex points stored as their own nodes", "value": [coverage["annex_points"]["present"], coverage["annex_points"]["official"]]},
    ]
    return {
        "generated_by": "python -m scripts.export_web_summary",
        "rows": rows,
        "links": [
            {"label": "Source code", "href": REPO},
            {"label": "Evaluation results", "href": f"{REPO}/blob/main/submission/eval_results.md"},
            {"label": "Expert mode (the evidence behind every number)", "href": "/?mode=judge"},
        ],
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if the committed summary is stale")
    args = parser.parse_args(argv)
    text = json.dumps(build(), indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            print(f"{OUT.relative_to(ROOT)} is stale: run python -m scripts.export_web_summary", file=sys.stderr)
            return 1
        return 0
    OUT.write_text(text, encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(build()['rows'])} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
