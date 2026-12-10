"""Command-line graph integrity validation for the ActPath legal graph.

Usage:
    python scripts/validate_graph.py                 # JSON + Relate store checks
    python scripts/validate_graph.py --json-only     # skip the .rl cross-check
    python scripts/validate_graph.py --json          # machine-readable output

Exit code 1 when any error-severity finding exists, 0 otherwise (warnings do
not fail the build; they are surfaced for the maintainer).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from actpath.integrity import DEFAULT_DATABASE, DEFAULT_SOURCE, format_report, validate  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the ActPath legal graph (read-only).")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="Legal JSON source path.")
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE, help="Relate .rl store path.")
    parser.add_argument("--json-only", action="store_true", help="Skip the Relate store cross-check.")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Emit the report as JSON.")
    args = parser.parse_args(argv)

    report = validate(args.source, None if args.json_only else args.database)
    if args.as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))
    else:
        print(format_report(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
