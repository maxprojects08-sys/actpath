"""Markdown export for an auditable AI Act screening checklist."""

from __future__ import annotations

from actpath.audit_types import AuditProfile, AuditResult


def build_compliance_checklist(profile: AuditProfile, result: AuditResult) -> str:
    """Render obligations, citations, dates, and graph evidence without internal IDs."""
    lines = [
        "# ActPath compliance screening checklist",
        "",
        f"**System:** {profile.system_name.strip() or 'Unnamed AI system'}  ",
        f"**Screening outcome:** {'; '.join(result.risk_categories) or result.screening_status}  ",
        "**Role screened:** " + ("Deployer" if profile.role.lower() == "deployer" else "Provider"),
        "",
        "> Screening aid for legal information only. Verify each fact and citation with a qualified reviewer.",
        "",
        "## Obligations",
        "",
    ]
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
                lines.extend([
                    f"- [ ] **{item.get('title', 'Legal obligation')}** — {item.get('article', 'Article citation to verify')}",
                    f"  - {item.get('summary', '')}",
                ])
                if item.get("applies_from"):
                    lines.append(f"  - Applies from: {item['applies_from']}")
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
