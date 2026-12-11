"""Run one real what-if through the API and record how it ran, for judge mode.

Writes web/public/what_if_transaction.json and submission/what_if_transaction.json (same bytes).
The what-if runs on a /tmp copy of the store inside one Relate transaction that is rolled back;
this script also hashes the canonical data/ai_act.rl and the served snapshot before and after.

Run: python -m scripts.export_what_if_transaction
"""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

import api.index as api
from actpath.retrieval import DEFAULT_DATABASE

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = (ROOT / "web" / "public" / "what_if_transaction.json", ROOT / "submission" / "what_if_transaction.json")
REQUEST = {"demo_id": "cv-formatting-tool", "changes": {"profiles_natural_persons": True}, "as_of": "2027-12-02"}


def _sha(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def build() -> dict[str, Any]:
    snapshot, _ = api.legal_graph_snapshot()
    canonical_before, snapshot_before = _sha(DEFAULT_DATABASE), _sha(snapshot)
    with TestClient(api.app) as client:
        response = client.post("/api/what-if", json=REQUEST)
    response.raise_for_status()
    body = response.json()
    return {
        "generated_by": "python -m scripts.export_what_if_transaction",
        "endpoint": "POST /api/what-if",
        "request": REQUEST,
        "execution": body["execution"],
        "steps": [
            "Copy the served Relate store to a disposable file in /tmp (reused across requests, never committed).",
            "Open one writable connection on the copy with autocommit off; the first statement begins the transaction.",
            "Run both audits (before and after the change) and the evidence replays through that connection.",
            "Write a probe node inside the same transaction, then roll back.",
            "Check that the probe node is gone; if it survived, the request fails and the copy is discarded.",
        ],
        "verdict_before": body["before"]["verdict"]["label"],
        "verdict_after": body["after"]["verdict"]["label"],
        "added_duties": body["delta"]["added_duties"],
        "removed_duties": body["delta"]["removed_duties"],
        "canonical_store": {"path": "data/ai_act.rl", "sha256_unchanged": _sha(DEFAULT_DATABASE) == canonical_before},
        "served_snapshot": {"sha256_unchanged": _sha(snapshot) == snapshot_before},
    }


def render(data: dict[str, Any]) -> str:
    return json.dumps(data, indent=2, sort_keys=False) + "\n"


def main() -> None:
    text = render(build())
    for path in OUTPUTS:
        path.write_text(text, encoding="utf-8")
        print(f"Wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
