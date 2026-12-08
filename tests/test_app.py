"""Streamlit shell and demo loading smoke checks."""

from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_streamlit_app_loads_and_demo_fills_the_form():
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py").run()
    assert not app.exception
    assert any("ActPath" in block.value for block in app.markdown)

    app.selectbox[0].select("Recruitment screening").run()
    app.button[0].click().run()
    assert not app.exception
    assert "employment" in app.session_state["form_annex_iii_areas"]
    app.form_submit_button[0].click().run()
    assert not app.exception
    assert app.session_state["last_result"].risk_categories
