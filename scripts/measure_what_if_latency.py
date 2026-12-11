"""Measure what the rolled-back what-if transaction costs (copy, writable open, per-request overhead).

Run: python -m scripts.measure_what_if_latency [--runs N]
Prints medians in milliseconds on this machine; it publishes nothing.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import statistics
import tempfile
import time

import relate
from fastapi.testclient import TestClient

import api.index as api
from actpath.db import read_preview
from actpath.what_if import run_rolled_back


def _ms(start: float) -> float:
    return (time.perf_counter() - start) * 1000


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=5)
    args = parser.parse_args()
    snapshot, _ = api.legal_graph_snapshot()
    copies, opens, envelopes, requests = [], [], [], []
    with tempfile.TemporaryDirectory() as scratch:
        for run in range(args.runs):
            target = Path(scratch) / f"copy-{run}.rl"
            start = time.perf_counter()
            shutil.copyfile(snapshot, target)
            copies.append(_ms(start))
            start = time.perf_counter()
            connection = relate.connect(str(target), preview=read_preview())
            opens.append(_ms(start))
            connection.close()
    run_rolled_back(snapshot, lambda store: None)  # first call makes the copy and opens it
    for _ in range(args.runs):
        start = time.perf_counter()
        run_rolled_back(snapshot, lambda store: None)
        envelopes.append(_ms(start))
    request = {"demo_id": "cv-formatting-tool", "changes": {"profiles_natural_persons": True}}
    with TestClient(api.app) as client:
        client.post("/api/what-if", json=request)
        for _ in range(args.runs):
            start = time.perf_counter()
            response = client.post("/api/what-if", json=request)
            requests.append(_ms(start))
            assert response.json()["execution"]["transaction"] == "rolled_back"
    size_mb = snapshot.stat().st_size / 1_000_000
    print(f"store size: {size_mb:.1f} MB; runs: {args.runs}")
    print(f"copy to /tmp (median): {statistics.median(copies):.0f} ms")
    print(f"open writable connection (median): {statistics.median(opens):.0f} ms")
    print(f"reused copy: begin + probe + rollback + check (median): {statistics.median(envelopes):.1f} ms")
    print(f"POST /api/what-if, warm (median): {statistics.median(requests):.0f} ms")


if __name__ == "__main__":
    main()
