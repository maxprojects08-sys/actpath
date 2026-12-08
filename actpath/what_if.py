"""Compare two screening profiles without overwriting the original result."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile, AuditResult


def compare_what_if(
    original: AuditProfile,
    changes: dict[str, Any],
    database: Path,
) -> tuple[AuditResult, AuditResult, dict[str, list[str]]]:
    """Run the same graph-backed audit before and after a hypothetical change."""
    if any(key not in AuditProfile.__dataclass_fields__ for key in changes):
        unknown = set(changes) - set(AuditProfile.__dataclass_fields__)
        raise ValueError(f"Unknown what-if field(s): {sorted(unknown)}")
    changed = replace(original, **changes)
    before = run_audit(original, database)
    after = run_audit(changed, database)
    before_obligations = {item["obligation_id"] for item in before.obligations + before.transparency_obligations}
    after_obligations = {item["obligation_id"] for item in after.obligations + after.transparency_obligations}
    delta = {
        "added_obligations": sorted(after_obligations - before_obligations),
        "removed_obligations": sorted(before_obligations - after_obligations),
        "added_risk_categories": sorted(set(after.risk_categories) - set(before.risk_categories)),
        "removed_risk_categories": sorted(set(before.risk_categories) - set(after.risk_categories)),
    }
    return before, after, delta
