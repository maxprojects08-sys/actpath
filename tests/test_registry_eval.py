"""Pin the published totals of the public-register evaluation (submission/scale_eval/registry.md).

Fast: reads committed files only, never runs ActPath.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from scripts.report_registry_eval import BUCKETS, bucket

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "tests" / "registry_cases.json"
RUN = ROOT / "submission" / "scale_eval" / "registry_run.json"
PUBLISHED = ROOT / "submission" / "scale_eval" / "registry.json"
PAGE = ROOT / "submission" / "scale_eval" / "registry.md"
PRE_RUN_SHA256 = "be8d63dfffd407e17a28977c8b2e5a71f6e32196319e17b81454461f9b0ad725"

# group: (agreement k, n, asks, answered-and-right k, answered n, high-risk recall k, expected high-risk n)
PINNED: dict[str, tuple[int, int, int, int, int, int, int]] = {
    "published_all": (215, 293, 173, 76, 120, 9, 49),
    "published_uk": (113, 152, 49, 64, 103, 5, 8),
    "published_nl": (102, 141, 124, 12, 17, 4, 41),
    "nl_english": (97, 141, 74, 36, 67, 15, 41),
    "best_text_all": (210, 293, 123, 100, 170, 20, 49),
}
BUCKET_COUNTS = {
    "published": {"ActPath wrong": 38, "label debatable": 29, "entry text lacks the deciding fact": 11},
    "nl_english": {"ActPath wrong": 14, "label debatable": 25, "entry text lacks the deciding fact": 5},
}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_cases_file_is_the_one_committed_before_the_run() -> None:
    digest = hashlib.sha256(CASES.read_bytes()).hexdigest()
    assert digest == PRE_RUN_SHA256
    assert (ROOT / "tests" / "registry_cases.json.sha256").read_text().split()[0] == PRE_RUN_SHA256
    assert _load(RUN)["cases_sha256"] == PRE_RUN_SHA256
    assert _load(PUBLISHED)["cases_sha256"] == PRE_RUN_SHA256


def test_case_counts_and_label_sources() -> None:
    cases = _load(CASES)["cases"]
    assert len(cases) == 293
    assert sum(case["label_source"] == "register" for case in cases) == 141
    assert sum(case["label_source"] == "agent" for case in cases) == 152
    assert len({case["id"] for case in cases}) == 293
    assert all(case["source_url"].startswith("https://") and case["text"] for case in cases)


def test_published_totals_are_pinned_and_recomputable() -> None:
    run, published = _load(RUN), _load(PUBLISHED)
    rows = run["rows"]
    assert len(rows) == 293 + 141
    for group, (agree, n, asks, prec_k, prec_n, rec_k, rec_n) in PINNED.items():
        item = published["summary"][group]
        assert (item["agreement"]["k"], item["n"], item["asks"]["k"]) == (agree, n, asks), group
        assert (item["precision_when_answered"]["k"], item["precision_when_answered"]["n"]) == (prec_k, prec_n), group
        assert (item["high_risk_recall"]["k"], item["high_risk_recall"]["n"]) == (rec_k, rec_n), group
    assert published["summary"] == run["summary"]
    published_rows = [row for row in rows if row["track"] == "published"]
    assert sum(row["agree"] for row in published_rows) == PINNED["published_all"][0]
    assert sum(row["verdict"] == "ERROR" for row in rows) == 2


def test_every_discrepancy_is_listed_with_a_bucket() -> None:
    run, published = _load(RUN), _load(PUBLISHED)
    cases = {case["id"]: case for case in _load(CASES)["cases"]}
    wrong = [row for row in run["rows"] if not row["agree"]]
    listed = published["discrepancies"]
    assert len(listed) == len(wrong)
    for item, row in zip(listed, wrong, strict=True):
        assert item["bucket"] in BUCKETS and item["explanation"]
        assert item["bucket"] == bucket(cases[row["id"]], row)
    assert published["discrepancy_buckets"] == BUCKET_COUNTS
    page = PAGE.read_text(encoding="utf-8")
    for item in listed:
        assert item["source_url"] in page


def test_page_prints_the_headline() -> None:
    page = PAGE.read_text(encoding="utf-8")
    summary = _load(PUBLISHED)["summary"]
    for group in ("published_all", "best_text_all"):
        item = summary[group]
        assert f"{item['agreement']['k']}/{item['n']} ({item['agreement']['ci']})" in page
