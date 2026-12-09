"""App-level checks for the guided screening and its demo entry points."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest


APP_FILE = Path(__file__).resolve().parents[1] / "app.py"


def test_guided_intake_reaches_a_cited_result() -> None:
    app = AppTest.from_file(APP_FILE, default_timeout=60).run(timeout=60)
    app.text_area(key="intake_description").set_value(
        "Our bank uses AI to evaluate a person's creditworthiness for a consumer loan."
    )
    next(button for button in app.button if button.label == "Continue").click()
    app.run(timeout=60)
    assert app.session_state["wizard_step"] == 2

    app.radio(key="wizard_role_choice").set_value("We use an AI system someone else built")
    next(button for button in app.button if button.label == "Continue").click()
    app.run(timeout=60)
    assert app.session_state["wizard_step"] == 3

    next(button for button in app.button if button.label == "Analyze").click()
    app.run(timeout=60)
    assert not app.exception
    assert any(item.value == "Evidence graph" for item in app.subheader)
    assert any(item.value == "What you need to do" for item in app.subheader)
    assert any(item.label == "For experts" for item in app.expander)
    assert any(item.label == "What if? Change facts and compare" for item in app.expander)
    next(button for button in app.button if button.label == "Compare scenarios").click()
    app.run(timeout=60)
    assert not app.exception
    assert any(item.value == "Before — graph paths" for item in app.subheader)
    assert any(item.value == "After — graph paths" for item in app.subheader)


def test_every_demo_opens_directly_on_its_result() -> None:
    app = AppTest.from_file(APP_FILE, default_timeout=60).run(timeout=60)
    demo_picker = next(item for item in app.selectbox if item.label == "Choose a demo scenario")
    demo_names = list(demo_picker.options[1:])
    assert len(demo_names) == 9
    for demo_name in demo_names:
        demo_picker.set_value(demo_name)
        app.run(timeout=60)
        next(button for button in app.button if button.label == "Load demo result").click()
        app.run(timeout=60)
        assert not app.exception, f"Demo failed: {demo_name}"
        assert app.session_state["wizard_step"] == 4
        assert app.session_state["analysis_ready"] is True
        assert any(item.value == "Evidence graph" for item in app.subheader), demo_name
        demo_picker = next(item for item in app.selectbox if item.label == "Choose a demo scenario")
