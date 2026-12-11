"""Clean-checkout AppTest that exercises the six-tab hackathon demo workspace."""

from __future__ import annotations

import pytest

import os
import shutil
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _ignore_generated_and_local_state(directory: str, names: list[str]) -> set[str]:
    excluded = {
        ".git", ".venv", ".venv311", "work", "audits", "__pycache__",
        ".pytest_cache", ".mypy_cache", ".ruff_cache", ".env", "secrets.toml",
    }
    ignored = {name for name in names if name in excluded}
    ignored.update(name for name in names if name.endswith(".rl") or ".rl-" in name)
    if Path(directory).name == "data" and "audits" in names:
        ignored.add("audits")
    return ignored


@pytest.mark.slow
def test_clean_checkout_judge_walkthrough_has_demo_data_and_law_impact(tmp_path: Path) -> None:
    clean_project = tmp_path / "ActPath"
    shutil.copytree(PROJECT_ROOT, clean_project, ignore=_ignore_generated_and_local_state)

    assert not (clean_project / "data" / "audits").exists()
    assert not (clean_project / "data" / "portfolio.rl").exists()

    app_test_script = r"""
from pathlib import Path
from streamlit.testing.v1 import AppTest

app = AppTest.from_file(Path('app.py'), default_timeout=60).run(timeout=60)
expected = [
    'Screen AI system', 'Explore the graph', 'Ask ActPath', 'Advanced',
    'Saved audits', 'Law updates', 'AI portfolio', 'Proposals',
]
assert [tab.label for tab in app.tabs] == expected
assert not app.exception
assert not app.error

saved_audit_picker = next(item for item in app.selectbox if item.label == 'Saved audit file')
assert len(saved_audit_picker.options) == 5
assert {item['system_name'] for item in __import__('actpath.storage', fromlist=['list_saved_audits']).list_saved_audits()} == {
    'CandidateMatch', 'CreditLens', 'VoteReach', 'HelpDesk AI', 'InboxGuard'
}
portfolio_rows = [frame.value for frame in app.dataframe if 'name' in frame.value.columns and len(frame.value) == 5]
assert any(set(rows['name']) == {'CandidateMatch', 'CreditLens', 'VoteReach', 'HelpDesk AI', 'InboxGuard'} for rows in portfolio_rows)

law_tab = next(tab for tab in app.tabs if tab.label == 'Law updates')
next(button for button in app.button if button.label == 'Rehearse Digital Omnibus migration').click()
app.run(timeout=60)
assert not app.exception
assert not app.error
impact_rows = [frame.value for frame in app.dataframe if {'name', 'impact_type'} <= set(frame.value.columns)]
assert impact_rows, 'Law updates should show the affected portfolio systems.'
impact_types = set().union(*(set(rows['impact_type']) for rows in impact_rows))
assert 'direct' in impact_types
assert 'downstream' in impact_types

explorer_example = next(item for item in app.selectbox if item.label == 'Example Cypher queries')
explorer_example.set_value('Shortest path from AI system to obligation')
app.run(timeout=60)
target = next(item for item in app.radio if item.label == 'Target Relate database')
assert target.value == 'Company portfolio (portfolio.rl)'
if __import__('shutil').which('relate'):
    next(item for item in app.toggle if item.label == 'PROFILE execution plan').set_value(True)
    app.run(timeout=60)
next(item for item in app.button if item.label == 'Run read-only query').click()
app.run(timeout=60)
assert not app.exception
assert not app.error
assert any(
    'obligation' in frame.value.columns and len(frame.value) > 0
    for frame in app.dataframe
)
"""
    environment = os.environ.copy()
    completed = subprocess.run(
        [sys.executable, "-c", app_test_script],
        cwd=clean_project,
        env=environment,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    assert completed.returncode == 0, (
        "Clean AppTest judge smoke failed.\n"
        f"stdout:\n{completed.stdout}\n"
        f"stderr:\n{completed.stderr}"
    )
