"""Cloud readiness can validate a source copy without a Git index."""

from __future__ import annotations

from pathlib import Path

from scripts import check_cloud_readiness


def test_source_copy_uses_filesystem_fallback(tmp_path: Path, monkeypatch, capsys) -> None:
    (tmp_path / ".streamlit").mkdir()
    (tmp_path / "data").mkdir()
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / "requirements.txt").write_text(
        'streamlit==1.68.0\nrelate-db==1.5.0\npywin32==312; sys_platform == "win32"\n',
        encoding="utf-8",
    )
    (tmp_path / ".streamlit" / "config.toml").write_text("[server]\n", encoding="utf-8")
    (tmp_path / "data" / "ai_act.rl").write_bytes(b"source-copy-graph")
    (tmp_path / ".github" / "workflows" / "tests.yml").write_text(
        "runs-on: ubuntu-latest\n", encoding="utf-8"
    )
    monkeypatch.setattr(check_cloud_readiness, "ROOT", tmp_path)

    assert check_cloud_readiness.check_cloud_readiness() == []
    assert check_cloud_readiness.main() == 0
    assert "not a Git checkout" in capsys.readouterr().out
