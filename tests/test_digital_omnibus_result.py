"""The screening result makes graph-backed Omnibus deadline changes visible."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile

ROOT = Path(__file__).resolve().parents[1]


def test_current_high_risk_result_exposes_the_native_omnibus_path() -> None:
    result = run_audit(AuditProfile(
        "Recruitment", "AI ranks applicants", "Recruitment screening",
        annex_iii_points=("4(a)",), role="provider",
        as_of_date="2026-12-10", as_known_on="2026-12-10",
    ))
    assert len(result.date_impacts) == 1
    impact = result.date_impacts[0]
    assert impact["original_date"] == "2026-08-02"
    assert impact["current_date"] == "2027-12-02"
    assert any(edge["type"] == "SUPERSEDED_BY" for edge in impact["path"]["relationships"])


def test_screening_displays_original_and_current_deadlines() -> None:
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run(timeout=90)
    picker = next(item for item in app.selectbox if item.label == "Choose a demo scenario")
    picker.set_value("Recruitment screening")
    app.run(timeout=90)
    next(button for button in app.button if button.label == "Load demo result").click()
    app.run(timeout=90)

    assert not app.exception
    assert any(item.value == "What changed with the 2026 Digital Omnibus" for item in app.subheader)
    metrics = {item.label: item.value for item in app.metric}
    assert metrics["Original deadline"] == "2 August 2026"
    assert metrics["Current deadline"] == "2 December 2027"
