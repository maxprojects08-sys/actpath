"""The what-if panel must produce a real, visible change on the hiring demo."""
from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from actpath.audit_types import AuditProfile
from actpath.ui.what_if import build_what_if_changes, render_what_if_panel
from actpath.visualization import ADDED_COLOR, REMOVED_COLOR, combine_paths, graphviz_diff
from actpath.what_if import compare_what_if
from scripts.build_graph import DEFAULT_SOURCE, create_database

ROOT = Path(__file__).resolve().parents[1]
AS_OF = "2026-12-10"


def hiring_profile() -> AuditProfile:
    """Identical to the CandidateMatch demo in actpath/demo_workspace.py."""
    return AuditProfile(
        system_name="CandidateMatch",
        system_description="A recruitment tool ranks job applicants and recommends interview shortlists to HR staff.",
        intended_purpose="Support recruitment and selection of job applicants.",
        annex_iii_points=("4(a)",),
        deployer_is_employer=True,
        used_at_workplace=True,
        profiles_natural_persons=True,
        role="deployer",
        as_of_date=AS_OF,
        as_known_on=AS_OF,
    )


@pytest.fixture(scope="module")
def legal_database(tmp_path_factory) -> Path:
    database = tmp_path_factory.mktemp("what-if") / "ai_act.rl"
    create_database(DEFAULT_SOURCE, database)
    return database


def test_toggle_keys_are_real_profile_fields():
    changes = build_what_if_changes(
        hiring_profile(), human_review=True, narrow_task=True, profiling=True, other_role=True
    )
    assert set(changes) <= set(AuditProfile.__dataclass_fields__)


def test_human_review_alone_asserts_no_exception_condition():
    changes = build_what_if_changes(
        hiring_profile(), human_review=True, narrow_task=False, profiling=False, other_role=False
    )
    assert changes["human_final_decision"] is True
    assert changes["exception_no_significant_risk"] is False
    assert changes["exception_task_codes"] == ()


def test_narrow_task_alone_asserts_no_significant_risk_false():
    changes = build_what_if_changes(
        hiring_profile(), human_review=False, narrow_task=True, profiling=False, other_role=False
    )
    assert changes["exception_task_codes"] == ("narrow_procedural",)
    assert changes["exception_no_significant_risk"] is False


def test_both_toggles_assert_the_limited_exception():
    changes = build_what_if_changes(
        hiring_profile(), human_review=True, narrow_task=True, profiling=False, other_role=False
    )
    assert changes["exception_no_significant_risk"] is True
    assert changes["exception_no_material_influence"] is True
    assert "narrow_procedural" in changes["exception_task_codes"]


def test_other_tasks_are_preserved():
    profile = hiring_profile()
    object.__setattr__(profile, "exception_task_codes", ("preparatory",))
    changes = build_what_if_changes(
        profile, human_review=True, narrow_task=True, profiling=False, other_role=False
    )
    assert changes["exception_task_codes"] == ("narrow_procedural", "preparatory")


def test_narrow_task_toggled_off_removes_only_that_task():
    profile = hiring_profile()
    object.__setattr__(profile, "exception_task_codes", ("narrow_procedural", "preparatory"))
    changes = build_what_if_changes(
        profile, human_review=True, narrow_task=False, profiling=False, other_role=False
    )
    assert changes["exception_task_codes"] == ("preparatory",)


def test_previously_asserted_condition_is_not_cleared():
    profile = hiring_profile()
    object.__setattr__(profile, "exception_no_significant_risk", True)
    changes = build_what_if_changes(
        profile, human_review=False, narrow_task=False, profiling=False, other_role=False
    )
    assert changes["exception_no_significant_risk"] is True


def test_role_toggle_flips_and_off_keeps_role():
    flipped = build_what_if_changes(
        hiring_profile(), human_review=False, narrow_task=False, profiling=False, other_role=True
    )
    assert flipped["role"] == "provider"
    same = build_what_if_changes(
        hiring_profile(), human_review=False, narrow_task=False, profiling=False, other_role=False
    )
    assert "role" not in same


def test_hiring_demo_stays_high_risk_when_exception_toggles_are_on(legal_database):
    profile = hiring_profile()
    changes = build_what_if_changes(
        profile, human_review=True, narrow_task=True, profiling=True, other_role=False
    )
    before, after, delta = compare_what_if(profile, changes, legal_database)
    assert "HIGH-RISK" in " ".join(before.risk_categories).upper()
    assert "NOT HIGH-RISK" not in " ".join(after.risk_categories).upper()
    assert not delta["added_risk_categories"]
    assert "article_6_4_assessment_record" not in delta["added_obligations"]


def test_cv_formatter_profiles_override_article_6_3(legal_database):
    profile = AuditProfile(
        system_name="CV Formatter",
        system_description="Reformats and anonymises CVs without scoring or ranking.",
        intended_purpose="A narrow preparatory task; a human reads every CV and decides.",
        annex_iii_points=("4(a)",),
        role="provider",
        exception_no_significant_risk=True,
        exception_no_material_influence=True,
        exception_task_codes=("narrow_procedural",),
        human_final_decision=True,
        profiles_natural_persons=False,
        as_of_date=AS_OF,
        as_known_on=AS_OF,
    )
    before, after, delta = compare_what_if(
        profile,
        build_what_if_changes(
            profile, human_review=True, narrow_task=True, profiling=True, other_role=False
        ),
        legal_database,
    )
    assert "NOT HIGH-RISK" in " ".join(before.risk_categories).upper()
    assert "NOT HIGH-RISK" not in " ".join(after.risk_categories).upper()
    assert "HIGH-RISK" in " ".join(after.risk_categories).upper()
    assert "article_6_4_assessment_record" in delta["removed_obligations"]


def test_profiling_blocks_the_exception(legal_database):
    profile = hiring_profile()
    changes = build_what_if_changes(
        profile, human_review=True, narrow_task=True, profiling=True, other_role=False
    )
    _, after, delta = compare_what_if(profile, changes, legal_database)
    assert "NOT HIGH-RISK" not in " ".join(after.risk_categories).upper()
    assert "article_6_4_assessment_record" not in delta["added_obligations"]


def test_human_review_alone_changes_nothing(legal_database):
    profile = hiring_profile()
    changes = build_what_if_changes(
        profile, human_review=True, narrow_task=False, profiling=True, other_role=False
    )
    before, after, delta = compare_what_if(profile, changes, legal_database)
    assert not any(delta.values())
    assert before.risk_categories == after.risk_categories


def test_role_toggle_alone_changes_the_duty_set(legal_database):
    profile = hiring_profile()
    changes = build_what_if_changes(
        profile, human_review=False, narrow_task=False, profiling=False, other_role=True
    )
    _, _, delta = compare_what_if(profile, changes, legal_database)
    assert delta["added_obligations"]
    assert delta["removed_obligations"]
    assert any(item.startswith("provider_") for item in delta["added_obligations"])


def test_diff_graph_shows_added_and_removed(legal_database):
    profile = hiring_profile()
    changes = build_what_if_changes(
        profile, human_review=True, narrow_task=True, profiling=False, other_role=False
    )
    before, after, _ = compare_what_if(profile, changes, legal_database)
    dot = graphviz_diff(combine_paths(before.paths), combine_paths(after.paths))
    assert ADDED_COLOR in dot
    assert REMOVED_COLOR in dot
    assert "dashed" in dot
    assert "bold" in dot
    assert '"article_6_4_assessment_record"' in dot
    assert '"deployer_worker_notice"' in dot
    assert dot.isascii()


def test_no_change_diff_is_all_grey(legal_database):
    profile = hiring_profile()
    changes = build_what_if_changes(
        profile, human_review=True, narrow_task=False, profiling=True, other_role=False
    )
    before, after, _ = compare_what_if(profile, changes, legal_database)
    dot = graphviz_diff(combine_paths(before.paths), combine_paths(after.paths))
    assert ADDED_COLOR not in dot
    assert REMOVED_COLOR not in dot


def test_combine_paths_drops_scaffolding_but_keeps_every_duty():
    paths = [{
        "nodes": [
            {"id": "annex_iii_4a", "type": "AnnexIIIPoint", "title": "Annex III point 4(a)"},
            {"id": "article_26", "type": "Article", "title": "Article 26"},
            {"id": "role_deployer", "type": "Role", "title": "Deployer"},
            {"id": "ai_literacy", "type": "Obligation", "title": "Support AI literacy"},
        ],
        "relationships": [
            {"from": "ai_literacy", "type": "DEFINED_IN", "to": "article_26"},
            {"from": "ai_literacy", "type": "BINDS", "to": "role_deployer"},
        ],
    }]
    graph = combine_paths(paths)
    ids = {node["id"] for node in graph["nodes"]}
    assert ids == {"annex_iii_4a", "ai_literacy"}
    assert graph["relationships"] == []


def test_combine_paths_handles_empty_input():
    assert combine_paths(None) == {"nodes": [], "relationships": []}
    assert combine_paths([]) == {"nodes": [], "relationships": []}


def test_panel_is_importable_with_the_documented_signature():
    import inspect

    parameters = list(inspect.signature(render_what_if_panel).parameters)
    assert parameters[:3] == ["profile", "result", "database"]


def test_panel_renders_and_flips_in_streamlit(legal_database, tmp_path):
    app_test = pytest.importorskip("streamlit.testing.v1")
    script = tmp_path / "panel_app.py"
    script.write_text(
        textwrap.dedent(
            f"""
            import sys
            from pathlib import Path
            sys.path.insert(0, r"{ROOT}")
            from actpath.audit import run_audit
            from actpath.audit_types import AuditProfile
            from actpath.ui.what_if import render_what_if_panel

            database = Path(r"{legal_database}")
            profile = AuditProfile(
                system_name="CandidateMatch",
                system_description="Reformats and anonymises CVs without ranking applicants.",
                intended_purpose="A narrow preparatory task; a human reads each CV and decides.",
                annex_iii_points=("4(a)",),
                role="provider",
                exception_no_significant_risk=True,
                exception_no_material_influence=True,
                exception_task_codes=("narrow_procedural",),
                human_final_decision=True,
                as_of_date="{AS_OF}",
                as_known_on="{AS_OF}",
            )
            result = run_audit(profile, database)
            render_what_if_panel(profile, result, database)
            """
        ),
        encoding="utf-8",
    )
    at = app_test.AppTest.from_file(str(script), default_timeout=180).run()
    assert not at.exception
    at.toggle(key="what_if_profiling").set_value(True)
    at.run()
    at.button(key="what_if_run").click()
    at.run()
    assert not at.exception
    rendered = " ".join(str(item.value) for item in at.markdown)
    assert "HIGH-RISK" in rendered
    assert "Duties added" in rendered
    assert "Duties removed" in rendered
