"""App-level checks for minimal-intake question flows and direct demo results."""

import pytest
from pathlib import Path

from streamlit.testing.v1 import AppTest


APP_FILE = Path(__file__).resolve().parents[1] / "app.py"


def _app() -> AppTest:
    return AppTest.from_file(APP_FILE, default_timeout=60).run(timeout=60)


@pytest.mark.slow
def test_internal_business_answer_needs_only_one_question_and_has_article_4():
    app = _app()
    app.text_area(key="intake_description").set_value("I built my own automation that picks which clients I take on.")
    next(button for button in app.button if button.label == "Analyze").click()
    app.run(timeout=60)
    assert any(item.value == "What does it decide or influence?" for item in app.subheader)
    app.multiselect(key="intake_question_answer").set_value(["internal_business"])
    next(button for button in app.button if button.label == "Continue").click()
    app.run(timeout=60)
    assert app.session_state["question_count"] == 1
    assert not app.exception
    assert any(item.value == "Evidence graph" for item in app.subheader)
    assert any("Article 4" in item.value for item in app.markdown)
    chips = app.multiselect(key="assumption_chips")
    updated = list(chips.value)
    point_chip = next(value for value in chips.options if value.startswith("Annex III 4(a):"))
    updated.append(point_chip)
    chips.set_value(updated)
    app.run(timeout=60)
    assert "4(a)" in app.session_state["form_annex_iii_points"]
    assert app.session_state["last_result"].risk_categories
    assert not app.exception


@pytest.mark.slow
def test_credit_screening_asks_at_most_two_multiple_choice_questions():
    app = _app()
    app.text_area(key="intake_description").set_value("Our tool scores loan applicants and decides who gets credit.")
    next(button for button in app.button if button.label == "Analyze").click()
    app.run(timeout=60)
    assert any(item.value == "Who are you in relation to this AI?" for item in app.subheader)
    app.radio(key="intake_question_answer").set_value("deployer")
    next(button for button in app.button if button.label == "Continue").click()
    app.run(timeout=60)
    assert any(item.value.startswith("Are you a public body") for item in app.subheader)
    app.radio(key="intake_question_answer").set_value("no")
    next(button for button in app.button if button.label == "Continue").click()
    app.run(timeout=60)
    assert app.session_state["question_count"] == 2
    assert app.session_state["analysis_ready"] is True
    assert not app.exception
    assert any(item.value == "Evidence graph" for item in app.subheader)


@pytest.mark.slow
def test_chatbot_role_question_changes_provider_transparency_path():
    app = _app()
    app.text_area(key="intake_description").set_value("A bot on our website answers customer questions.")
    next(button for button in app.button if button.label == "Analyze").click()
    app.run(timeout=60)
    assert any(item.value == "Who are you in relation to this AI?" for item in app.subheader)
    app.radio(key="intake_question_answer").set_value("provider")
    next(button for button in app.button if button.label == "Continue").click()
    app.run(timeout=60)
    assert app.session_state["analysis_ready"] is True
    assert app.session_state["question_count"] == 1
    assert any("TRANSPARENCY" in item.value for item in app.markdown)
    assert not app.exception


@pytest.mark.slow
def test_every_demo_opens_directly_on_its_result():
    app = _app()
    demo_picker = next(item for item in app.selectbox if item.label == "Choose a demo scenario")
    demo_names = list(demo_picker.options[1:])
    assert len(demo_names) == 11
    for demo_name in demo_names:
        demo_picker.set_value(demo_name)
        app.run(timeout=60)
        next(button for button in app.button if button.label == "Load demo result").click()
        app.run(timeout=60)
        assert not app.exception, f"Demo failed: {demo_name}"
        assert app.session_state["wizard_step"] == 4
        assert app.session_state["analysis_ready"] is True
        if demo_name == "Ambiguous hiring role":
            assert any("Needs one more fact" in item.value for item in app.warning)
            assert any("Did you build" in item.value for item in app.warning)
            assert not any(item.value == "Evidence graph" for item in app.subheader)
            next(button for button in app.button if button.label == "We built or provide it").click()
            app.run(timeout=60)
        assert any(item.value == "Evidence graph" for item in app.subheader), demo_name
        demo_picker = next(item for item in app.selectbox if item.label == "Choose a demo scenario")


def test_reviewed_wizard_copy_renders_scenarios_and_reuses_engine_fact_ids():
    app = _app()
    assert any(item.value == "What does your AI do?" for item in app.subheader)
    assert any(item.value == "Describe it like you'd explain it to a friend. What it does matters more than the tech." for item in app.caption)
    chip = next(button for button in app.button if button.label == "Hiring / CV screening")
    chip.click()
    app.run(timeout=60)
    assert app.session_state["intake_description"].startswith("Our tool reads CVs")
    assert not app.exception
