"""Export the FastAPI contract to web/contract/openapi.json."""

from __future__ import annotations

import json
from pathlib import Path

from api.index import app

ROOT = Path(__file__).resolve().parents[1]
OPENAPI_PATH = ROOT / "web" / "contract" / "openapi.json"


def openapi_json() -> str:
    return json.dumps(app.openapi(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main() -> None:
    OPENAPI_PATH.parent.mkdir(parents=True, exist_ok=True)
    OPENAPI_PATH.write_text(openapi_json(), encoding="utf-8")
    print(f"Exported {OPENAPI_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
