"""Version-stable Streamlit shell smoke checks."""

from pathlib import Path

from streamlit.testing.v1 import AppTest


APP_FILE = Path(__file__).resolve().parents[1] / "app.py"


def test_streamlit_application_loads_without_an_exception():
    """The UI smoke test checks app execution, not Streamlit's changing widget arrays."""
    app = AppTest.from_file(APP_FILE, default_timeout=60).run(timeout=60)
    assert not app.exception
