"""Markdown export for an auditable AI Act screening checklist."""

from __future__ import annotations

from datetime import date

from actpath.audit_types import AuditProfile, AuditResult
from actpath.presentation import key_application_date, verdict_for_result


def _obligation_status(item: dict, reference_day: date) -> tuple[str | None, str | None]:
    """Return (status_label, deadline_note) for an obligation row."""
    applies_from = item.get("applies_from")
    status = item.get("applicability_status")
    if not applies_from:
        return status, None
    try:
        target = date.fromisoformat(applies_from)
    except (TypeError, ValueError):
        return status, applies_from
    if not status:
        status = "in force" if target <= reference_day else "not yet applicable"
    if target > reference_day:
        remaining = (target - reference_day).days
        return status, f"{applies_from} ({remaining} days remaining)"
    return status, f"{applies_from} (in force)"


def build_compliance_checklist(profile: AuditProfile, result: AuditResult) -> str:
    """Render obligations, citations, status, deadlines, and graph evidence without internal IDs."""
    reference_day = date.fromisoformat(result.as_of_date) if result.as_of_date else date.today()
    verdict, _, _ = verdict_for_result(result)
    key_deadline = key_application_date(result, today=reference_day)
    lines = [
        "# ActPath compliance screening checklist",
        "",
        f"**System:** {profile.system_name.strip() or 'Unnamed AI system'}  ",
        f"**Status:** {verdict} — {result.screening_status}  ",
        f"**Screening outcome:** {'; '.join(result.risk_categories) or result.screening_status}  ",
        "**Role screened:** " + ("Deployer" if profile.role.lower() == "deployer" else "Provider") + "  ",
    ]
    if result.as_of_date:
        lines.append(f"**Evaluation date (as of):** {result.as_of_date}  ")
    if result.as_known_on:
        lines.append(f"**Legal version known on:** {result.as_known_on}  ")
    if key_deadline:
        lines.append(f"**Key deadline:** {key_deadline}  ")
    lines.extend([
        "",
        "> Screening aid for legal information only. Verify each fact and citation with a qualified reviewer.",
        "",
        "## Obligations",
        "",
    ])
    obligations = result.obligations + result.transparency_obligations
    if not obligations:
        lines.append("No obligation was selected by this screening. Review scope and other applicable duties.")
    else:
        role_labels = {"role_provider": "Provider", "role_deployer": "Deployer"}
        grouped: dict[str, list[dict]] = {}
        seen: set[str] = set()
        for item in obligations:
            key = item.get("obligation_id") or item.get("id") or item.get("title", "obligation")
            if key in seen:
                continue
            seen.add(key)
            grouped.setdefault(item.get("role_id", ""), []).append(item)
        for role_id, items in grouped.items():
            lines.extend([f"### {role_labels.get(role_id, 'Applicable operator')}", ""])
            for item in items:
                status, deadline_note = _obligation_status(item, reference_day)
                lines.extend([
                    f"- [ ] **{item.get('title', 'Legal obligation')}** — {item.get('article', 'Article citation to verify')}",
                    f"  - {item.get('summary', '')}",
                ])
                if status:
                    lines.append(f"  - Status: {status}")
                if deadline_note:
                    lines.append(f"  - Deadline: {deadline_note}")
                if item.get("transition_date"):
                    lines.append(f"  - Pre-existing GPAI model transition deadline: {item['transition_date']}")
                if item.get("source"):
                    lines.append(f"  - Source: {item['source']}")
    lines.extend(["", "## Evidence paths", ""])
    if not result.paths:
        lines.append("No graph evidence paths were returned.")
    for index, path in enumerate(result.paths, start=1):
        title = path.get("group_title") or path.get("conclusion") or f"Evidence path {index}"
        lines.extend([f"### {index}. {title}", ""])
        if path.get("conclusion"):
            lines.append(f"**Conclusion:** {path['conclusion']}  ")
        nodes = path.get("nodes", [])
        if nodes:
            node_titles = {node.get("id"): node.get("title", "Legal node") for node in nodes}
            lines.append("**Nodes:** " + " → ".join(
                f"{node.get('title', 'Legal node')} ({node.get('type', 'LegalNode')}; {node.get('article', 'citation not specified')})"
                for node in nodes
            ))
            lines.append("")
        if path.get("relationships"):
            lines.append("**Relationships:** " + "; ".join(
                f"{node_titles.get(edge['from'], 'Legal node')} —{edge['type']}→ {node_titles.get(edge['to'], 'Legal node')}"
                for edge in path["relationships"]
            ))
            lines.append("")
        if path.get("query"):
            lines.extend(["<details>", "<summary>Cypher query</summary>", "", "```cypher", path["query"], "```", "", "</details>", ""])
    lines.extend(["## Legal notice", "", result.legal_notice, ""])
    return "\n".join(lines)
