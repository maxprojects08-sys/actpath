"""Compact, readable Graphviz output for audit evidence paths."""

from __future__ import annotations

from textwrap import wrap

NODE_COLORS = {
    "AuditFact": "#dbeafe", "AnnexIIIArea": "#bfdbfe", "AnnexIIIPoint": "#93c5fd",
    "RiskCategory": "#fecaca", "ProhibitedPractice": "#fca5a5", "Exception": "#fde68a",
    "ExceptionCondition": "#fef3c7", "ExceptionTask": "#fef3c7", "Profiling": "#fdba74",
    "Obligation": "#bbf7d0", "Role": "#ddd6fe", "Article": "#e5e7eb", "ApplicationDate": "#cbd5e1",
    "LawChange": "#ddd6fe", "LegalRef": "#fef08a", "DirectSystem": "#fecaca",
    "DownstreamSystem": "#fed7aa", "AISystem": "#dbeafe",
}


def graphviz_for_path(path: dict) -> str:
    """Render a serialized evidence graph as readable, self-contained DOT."""

    def quote(value: str) -> str:
        escaped = str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        return f'"{escaped}"'

    parts = [
        "digraph Evidence {",
        "rankdir=LR;",
        'graph [bgcolor="transparent", pad="0.22", nodesep="0.42", ranksep="0.62"];',
        'node [shape="box", style="rounded,filled", fontname="Arial", fontsize="12", color="#64748b"];',
        'edge [fontname="Arial", fontsize="9", color="#64748b", arrowsize="0.75"];',
    ]
    for node in path.get("nodes", []):
        title = "\n".join(wrap(str(node.get("plain_title") or node.get("title", node["id"])), width=28))
        citation = str(node.get("article", ""))
        label = f"{title}\n{citation}" if citation and citation.casefold() not in title.casefold() else title
        color = NODE_COLORS.get(node.get("type", ""), "#e2e8f0")
        parts.append(f"{quote(node['id'])} [label={quote(label)}, fillcolor={quote(color)}, tooltip={quote(node.get('source', ''))}];")
    for edge in path.get("relationships", []):
        parts.append(f"{quote(edge['from'])} -> {quote(edge['to'])} [label={quote(edge['type'])}];")
    parts.append("}")
    return "\n".join(parts)
