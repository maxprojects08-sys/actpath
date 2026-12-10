"""Check the repository configuration needed for Streamlit Community Cloud."""

from __future__ import annotations

import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def check_cloud_readiness() -> list[str]:
    """Return missing cloud prerequisites without contacting external services."""
    issues: list[str] = []
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
    if not any(line.startswith("streamlit==") for line in requirements):
        issues.append("Pin Streamlit in requirements.txt.")
    if not any(line.startswith("relate-db==") for line in requirements):
        issues.append("Pin relate-db in requirements.txt.")
    if not any("pywin32" in line and "sys_platform == \"win32\"" in line for line in requirements):
        issues.append("Keep pywin32 conditional on Windows so Linux installs can succeed.")
    if not (ROOT / ".streamlit" / "config.toml").is_file():
        issues.append("Add .streamlit/config.toml.")
    if not (ROOT / "data" / "ai_act.rl").is_file():
        issues.append("Include the canonical data/ai_act.rl graph file.")
    workflow = ROOT / ".github" / "workflows" / "tests.yml"
    if not workflow.is_file() or "ubuntu-latest" not in workflow.read_text(encoding="utf-8"):
        issues.append("Run the clean-install test workflow on Linux.")
    try:
        tracked = subprocess.run(
            ["git", "ls-files", "--error-unmatch", "data/ai_act.rl"],
            cwd=ROOT,
            capture_output=True,
            check=False,
        )
    except (OSError, FileNotFoundError):
        tracked = None
    if tracked is not None and tracked.returncode != 0 and not (ROOT / ".git").exists():
        # A source archive or copied folder has the required file but no Git index to inspect.
        pass
    elif tracked is None:
        # Git is optional when checking a source copy; the filesystem checks above still apply.
        pass
    elif tracked.returncode != 0:
        issues.append("Track data/ai_act.rl in Git so judges and Cloud receive the persistent store.")
    return issues


def main() -> int:
    issues = check_cloud_readiness()
    if issues:
        print("Streamlit Community Cloud readiness: NOT READY")
        for issue in issues:
            print(f"- {issue}")
        return 1
    print("Streamlit Community Cloud readiness: configuration checks passed")
    print("- Python dependencies are pinned and platform markers preserve Linux compatibility.")
    if (ROOT / ".git").exists():
        print("- The canonical Relate graph is present and tracked.")
    else:
        print("- The canonical Relate graph file is present on disk.")
    print("- A clean-install Ubuntu CI job is configured.")
    if not (ROOT / ".git").exists():
        print("- Note: this folder is not a Git checkout; checked the required graph file on disk instead of Git tracking.")
    print("- This script does not deploy the app or test a live Cloud instance.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
