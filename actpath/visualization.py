"""Readable Graphviz rendering for ActPath evidence, portfolio and session graphs.

Modes
-----
main_chain : decisive path only (default). Drops citation/role scaffolding.
full       : every node, clustered into Legal basis / Obligations / Dates.
diff       : graphviz_diff(before, after) marks added, removed and unchanged.

This module is display-only. It never recomputes a verdict, a duty, a date or a
citation; it renders the serialized paths produced by actpath.graph_audit.
"""
from __future__ import annotations

from textwrap import wrap
from typing import Any, Iterable

FONT_NAME = "Arial"
NODE_FONT_SIZE = 16
EDGE_FONT_SIZE = 16
CITATION_FONT_SIZE = 12
TITLE_FONT_SIZE = 18
DATE_FONT_SIZE = 18

CITATION_COLOR = "#6b7280"
EDGE_COLOR = "#64748b"
BORDER_COLOR = "#64748b"

MAIN_CHAIN = "main_chain"
FULL = "full"

# Kept for backward compatibility with the previous module's public constant.
NODE_COLORS = {
    "AuditFact": "#dbeafe",
    "AnnexIIIArea": "#bfdbfe",
    "AnnexIIIPoint": "#93c5fd",
    "RiskCategory": "#fecaca",
    "ProhibitedPractice": "#fca5a5",
    "Exception": "#fde68a",
    "ExceptionCondition": "#fef3c7",
    "ExceptionTask": "#fef3c7",
    "Profiling": "#fdba74",
    "Obligation": "#bbf7d0",
    "Role": "#ddd6fe",
    "Article": "#e5e7eb",
    "ApplicationDate": "#cbd5e1",
    "LawChange": "#ddd6fe",
    "LegalRef": "#fef08a",
    "DirectSystem": "#fecaca",
    "DownstreamSystem": "#fed7aa",
    "AISystem": "#dbeafe",
    "ModelCategory": "#c7d2fe",
    "LegalNote": "#e0e7ff",
    "Transition": "#cbd5e1",
    "LegalVersion": "#e2e8f0",
    "VoluntaryCode": "#f1f5f9",
    "Law": "#e2e8f0",
    "Scope": "#e2e8f0",
}
DEFAULT_NODE_COLOR = "#e2e8f0"

# Scaffolding that makes the combined evidence graph unreadable. Citations are
# rendered inside each node instead of as separate boxes.
MAIN_CHAIN_HIDDEN_TYPES = frozenset(
    {"Article", "Role", "LegalVersion", "VoluntaryCode", "ExceptionCondition", "ExceptionTask"}
)

# Types that only ever appear in the legal graph (data/ai_act.json).
LEGAL_TYPES = frozenset(
    {
        "Law", "Scope", "Article", "AnnexIIIPoint", "AnnexIIIArea", "RiskCategory",
        "ProhibitedPractice", "Obligation", "Role", "ApplicationDate", "Exception",
        "ExceptionCondition", "ExceptionTask", "Profiling", "ModelCategory",
        "LegalNote", "Transition", "VoluntaryCode", "LegalVersion",
    }
)

DATE_TYPES = frozenset({"ApplicationDate", "Transition"})

CLUSTER_OBLIGATIONS = frozenset({"Obligation", "Role"})
CLUSTER_DATES = frozenset({"ApplicationDate", "Transition", "LegalVersion"})

TYPE_ORDER = {
    "AuditFact": 0,
    "AnnexIIIPoint": 1,
    "ProhibitedPractice": 2,
    "ModelCategory": 3,
    "Profiling": 4,
    "Exception": 5,
    "AnnexIIIArea": 6,
    "RiskCategory": 7,
    "LegalNote": 8,
    "Obligation": 9,
    "Role": 10,
    "Article": 11,
    "Transition": 12,
    "ApplicationDate": 13,
}

ADDED_COLOR = "#15803d"
ADDED_FILL = "#dcfce7"
REMOVED_COLOR = "#b91c1c"
REMOVED_FILL = "#fee2e2"
UNCHANGED_COLOR = "#94a3b8"
UNCHANGED_FILL = "#f1f5f9"

TITLE_WIDTH = 26
CITATION_WIDTH = 34


def _quote(value: Any) -> str:
    """Return a quoted DOT attribute value."""
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n")
    return f'"{text}"'


def _html(value: Any) -> str:
    """Escape text for a Graphviz HTML-like label."""
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _lines(value: Any, width: int) -> list[str]:
    text = str(value).strip()
    if not text:
        return []
    wrapped: list[str] = []
    for paragraph in text.split("\n"):
        paragraph = paragraph.strip()
        wrapped.extend(wrap(paragraph, width=width) or [paragraph])
    return wrapped


def _normalise(path: dict[str, Any] | None) -> tuple[dict[str, dict[str, Any]], list[dict[str, str]]]:
    """Return de-duplicated nodes by id and edges by (from, type, to)."""
    source = path or {}
    nodes: dict[str, dict[str, Any]] = {}
    for item in source.get("nodes") or []:
        if not isinstance(item, dict):
            continue
        node_id = str(item.get("id") or "").strip()
        if not node_id:
            continue
        node = dict(item)
        node["id"] = node_id
        node["type"] = str(item.get("type") or "LegalNode")
        nodes[node_id] = node

    edges: dict[tuple[str, str, str], dict[str, str]] = {}
    for item in source.get("relationships") or []:
        if not isinstance(item, dict):
            continue
        src = str(item.get("from") or "").strip()
        dst = str(item.get("to") or "").strip()
        kind = str(item.get("type") or "").strip()
        if not src or not dst:
            continue
        edges[(src, kind, dst)] = {"from": src, "type": kind, "to": dst}
    return nodes, list(edges.values())


def _prune_edges(edges: Iterable[dict[str, str]], kept: set[str]) -> list[dict[str, str]]:
    """Drop edges whose endpoints are not rendered, so no dangling edge remains."""
    result = [edge for edge in edges if edge["from"] in kept and edge["to"] in kept]
    return sorted(result, key=lambda edge: (edge["from"], edge["type"], edge["to"]))


def _binds_roles(
    nodes: dict[str, dict[str, Any]], edges: Iterable[dict[str, str]]
) -> tuple[dict[str, str], dict[str, set[str]]]:
    """Resolve Role titles and the real Obligation -[:BINDS]-> Role bindings."""
    titles = {
        node_id: str(node.get("title") or node_id)
        for node_id, node in nodes.items()
        if node["type"] == "Role"
    }
    bound: dict[str, set[str]] = {}
    for edge in edges:
        if edge["type"] == "BINDS" and edge["to"] in titles:
            bound.setdefault(edge["from"], set()).add(edge["to"])
    return titles, bound


def _select_main_chain(
    nodes: dict[str, dict[str, Any]],
    edges: list[dict[str, str]],
    role_id: str | None,
) -> dict[str, dict[str, Any]]:
    """Keep the decisive chain; never drop a duty whose role binding is unknown."""
    _, bound = _binds_roles(nodes, edges)
    kept: dict[str, dict[str, Any]] = {}
    for node_id, node in nodes.items():
        kind = node["type"]
        if kind in MAIN_CHAIN_HIDDEN_TYPES:
            continue
        if role_id and kind == "Obligation" and node_id in bound:
            if role_id not in bound[node_id]:
                continue
        kept[node_id] = node
    return kept


def _entry_nodes(nodes: dict[str, dict[str, Any]], edges: Iterable[dict[str, str]]) -> list[str]:
    targets = {edge["to"] for edge in edges}
    sources = [node_id for node_id in nodes if node_id not in targets]
    if sources:
        return sorted(sources, key=lambda nid: (TYPE_ORDER.get(nodes[nid]["type"], 99), nid))
    preferred = ("AnnexIIIPoint", "ProhibitedPractice", "ModelCategory", "RiskCategory")
    for kind in preferred:
        matches = sorted(nid for nid, node in nodes.items() if node["type"] == kind)
        if matches:
            return matches[:1]
    return sorted(nodes)[:1]


def _layers(nodes: dict[str, dict[str, Any]], edges: list[dict[str, str]]) -> dict[str, int]:
    """Longest-path layering over the real edge directions, bounded for cycles."""
    rank = {node_id: 0 for node_id in nodes}
    usable = [edge for edge in edges if edge["from"] in nodes and edge["to"] in nodes]
    for _ in range(max(1, len(nodes))):
        changed = False
        for edge in usable:
            candidate = rank[edge["from"]] + 1
            if candidate > rank[edge["to"]]:
                rank[edge["to"]] = candidate
                changed = True
        if not changed:
            break
    if not rank:
        return rank
    last = max(rank.values())
    for node_id, node in nodes.items():
        if node["type"] in DATE_TYPES:
            rank[node_id] = max(rank[node_id], last)
    return rank


def _node_label(node: dict[str, Any]) -> str:
    kind = node["type"]
    if kind in DATE_TYPES and node.get("effective_date"):
        head = _lines(node["effective_date"], TITLE_WIDTH)
        body = f'<FONT POINT-SIZE="{DATE_FONT_SIZE}"><B>{_html(head[0])}</B></FONT>'
        detail = _lines(node.get("title") or node["id"], CITATION_WIDTH)
        if detail:
            joined = "<BR/>".join(_html(line) for line in detail)
            body += f'<BR/><FONT POINT-SIZE="{CITATION_FONT_SIZE}" COLOR="{CITATION_COLOR}">{joined}</FONT>'
        return f"<{body}>"

    title = node.get("plain_title") or node.get("title") or node.get("name") or node["id"]
    head = _lines(title, TITLE_WIDTH) or [node["id"]]
    body = f'<FONT POINT-SIZE="{NODE_FONT_SIZE}">' + "<BR/>".join(_html(line) for line in head) + "</FONT>"
    citation = str(node.get("article") or "").strip()
    if citation and citation.casefold() not in str(title).casefold():
        detail = _lines(citation, CITATION_WIDTH)
        joined = "<BR/>".join(_html(line) for line in detail)
        body += f'<BR/><FONT POINT-SIZE="{CITATION_FONT_SIZE}" COLOR="{CITATION_COLOR}">{joined}</FONT>'
    return f"<{body}>"


def _tooltip(node: dict[str, Any]) -> str:
    parts = [str(node.get("article") or "").strip(), str(node.get("source") or "").strip()]
    return " | ".join(part for part in parts if part)


def _edge_label(kind: str) -> str:
    return kind.replace("_", " ").strip().lower()


def _header(label: str | None) -> list[str]:
    parts = [
        "digraph Evidence {",
        "  rankdir=LR;",
        "  splines=spline;",
        "  bgcolor=\"transparent\";",
        f'  graph [pad="0.3", nodesep="0.35", ranksep="0.85", fontname="{FONT_NAME}"];',
        f'  node [shape=box, style="rounded,filled", fontname="{FONT_NAME}", '
        f'fontsize="{NODE_FONT_SIZE}", color="{BORDER_COLOR}", penwidth="1.2", margin="0.14,0.09"];',
        f'  edge [fontname="{FONT_NAME}", fontsize="{EDGE_FONT_SIZE}", '
        f'color="{EDGE_COLOR}", arrowsize="0.8"];',
    ]
    if label:
        parts.append(
            f'  label={_quote(label)}; labelloc="t"; labeljust="l"; '
            f'fontsize="{TITLE_FONT_SIZE}"; fontname="{FONT_NAME}";'
        )
    return parts


def _node_statement(node: dict[str, Any], style: str = "") -> str:
    color = NODE_COLORS.get(node["type"], DEFAULT_NODE_COLOR)
    attributes = [
        f"label={_node_label(node)}",
        f'fillcolor={_quote(color)}',
        f'tooltip={_quote(_tooltip(node))}',
    ]
    if style:
        attributes.append(style)
    return f'  {_quote(node["id"])} [{", ".join(attributes)}];'


def _edge_statement(edge: dict[str, str], style: str = "") -> str:
    attributes = [f"label={_quote(_edge_label(edge['type']))}"]
    if style:
        attributes.append(style)
    return f'  {_quote(edge["from"])} -> {_quote(edge["to"])} [{", ".join(attributes)}];'


def _sorted_nodes(nodes: dict[str, dict[str, Any]], rank: dict[str, int]) -> list[dict[str, Any]]:
    return sorted(
        nodes.values(),
        key=lambda node: (rank.get(node["id"], 0), TYPE_ORDER.get(node["type"], 99), node["id"]),
    )


def _is_legal_graph(nodes: Iterable[dict[str, Any]]) -> bool:
    return any(node["type"] in LEGAL_TYPES for node in nodes)


def combine_paths(
    paths: Iterable[dict[str, Any]] | None,
    *,
    main_chain: bool = True,
) -> dict[str, Any]:
    """Merge serialized evidence paths into one display payload.

    Display-only. With main_chain=True the citation and role scaffolding is
    dropped, but every Obligation node is kept regardless of role binding, so
    no duty is ever hidden from a before/after comparison.
    """
    merged: dict[str, list[Any]] = {"nodes": [], "relationships": []}
    for path in paths or []:
        merged["nodes"].extend(path.get("nodes") or [])
        merged["relationships"].extend(path.get("relationships") or [])
    nodes, edges = _normalise(merged)
    if main_chain:
        nodes = _select_main_chain(nodes, edges, None) or nodes
    ordered = sorted(nodes.values(), key=lambda node: node["id"])
    return {"nodes": ordered, "relationships": _prune_edges(edges, set(nodes))}



def graphviz_for_path(
    path: dict[str, Any] | None,
    *,
    mode: str = MAIN_CHAIN,
    role_id: str | None = None,
    use_case: str | None = None,
) -> str:
    """Render a serialized evidence graph as readable, self-contained DOT.

    Backward compatible: ``graphviz_for_path(path)`` still returns a valid graph.

    mode      : "main_chain" (default) or "full".
    role_id   : optional real Role id ("role_provider" / "role_deployer"). Used to
                keep duties bound to that role. A duty with no visible BINDS edge
                is always kept, so no obligation is silently hidden.
    use_case  : optional plain-text description of the user's system. Rendered as
                a display-only root annotation, never as a legal graph node.
    """
    nodes, edges = _normalise(path)
    if not nodes:
        return "\n".join(_header(None) + ["}"])

    if mode == FULL:
        kept = dict(nodes)
    else:
        kept = _select_main_chain(nodes, edges, role_id)
        if not kept:
            kept = dict(nodes)

    annotation_id = None
    if use_case and use_case.strip():
        annotation_id = "__use_case__"
        kept[annotation_id] = {
            "id": annotation_id,
            "type": "AuditFact",
            "title": use_case.strip(),
            "article": "",
            "source": "User-supplied description. Not a legal graph node.",
        }

    visible_edges = _prune_edges(edges, set(kept))
    if annotation_id:
        for entry in _entry_nodes({nid: n for nid, n in kept.items() if nid != annotation_id}, visible_edges):
            visible_edges.append({"from": annotation_id, "type": "you described", "to": entry})
        visible_edges = sorted(visible_edges, key=lambda e: (e["from"], e["type"], e["to"]))

    rank = _layers(kept, visible_edges)
    if annotation_id:
        rank[annotation_id] = 0

    label = None
    if role_id:
        titles, _ = _binds_roles(nodes, edges)
        if role_id in titles:
            label = f"Duties shown for: {titles[role_id]}"

    parts = _header(label)

    if mode == FULL and _is_legal_graph(kept.values()):
        groups = (
            ("Legal basis", lambda node: node["type"] not in CLUSTER_OBLIGATIONS | CLUSTER_DATES),
            ("Obligations", lambda node: node["type"] in CLUSTER_OBLIGATIONS),
            ("Dates", lambda node: node["type"] in CLUSTER_DATES),
        )
        for index, (title, predicate) in enumerate(groups):
            members = [node for node in _sorted_nodes(kept, rank) if predicate(node)]
            if not members:
                continue
            parts.append(f"  subgraph cluster_{index} {{")
            parts.append(
                f'    label={_quote(title)}; fontsize="{TITLE_FONT_SIZE}"; '
                f'fontname="{FONT_NAME}"; color="#cbd5e1"; style="rounded";'
            )
            for node in members:
                parts.append("  " + _node_statement(node))
            parts.append("  }")
    else:
        buckets: dict[int, list[str]] = {}
        for node in _sorted_nodes(kept, rank):
            parts.append(_node_statement(node))
            buckets.setdefault(rank.get(node["id"], 0), []).append(node["id"])
        for layer in sorted(buckets):
            layer_ids = buckets[layer]
            if len(layer_ids) > 1:
                joined = " ".join(_quote(node_id) for node_id in layer_ids)
                parts.append(f"  {{ rank=same; {joined} }}")

    for edge in visible_edges:
        parts.append(_edge_statement(edge))
    parts.append("}")
    return "\n".join(parts)


def graphviz_diff(
    before_path: dict[str, Any] | None,
    after_path: dict[str, Any] | None,
    *,
    use_case: str | None = None,
) -> str:
    """Render before/after evidence graphs: added green, removed red, unchanged grey.

    Node identity is the legal node id; edge identity is (from, type, to).
    Display-only: both inputs are rendered exactly as supplied.
    """
    before_nodes, before_edges = _normalise(before_path)
    after_nodes, after_edges = _normalise(after_path)

    before_edge_ids = {(edge["from"], edge["type"], edge["to"]) for edge in before_edges}
    after_edge_ids = {(edge["from"], edge["type"], edge["to"]) for edge in after_edges}

    merged: dict[str, dict[str, Any]] = dict(before_nodes)
    merged.update(after_nodes)

    merged_edges: dict[tuple[str, str, str], dict[str, str]] = {}
    for edge in before_edges + after_edges:
        merged_edges[(edge["from"], edge["type"], edge["to"])] = edge

    if use_case and use_case.strip() and merged:
        annotation_id = "__use_case__"
        merged[annotation_id] = {
            "id": annotation_id,
            "type": "AuditFact",
            "title": use_case.strip(),
            "article": "",
            "source": "User-supplied description. Not a legal graph node.",
        }
        for entry in _entry_nodes({nid: n for nid, n in merged.items() if nid != annotation_id}, list(merged_edges.values())):
            key = (annotation_id, "you described", entry)
            merged_edges[key] = {"from": annotation_id, "type": "you described", "to": entry}

    visible_edges = _prune_edges(list(merged_edges.values()), set(merged))
    rank = _layers(merged, visible_edges)

    parts = _header("What changed: green = added, red = removed, grey = unchanged")
    for node in _sorted_nodes(merged, rank):
        node_id = node["id"]
        if node_id in after_nodes and node_id not in before_nodes:
            style = (
                f'color="{ADDED_COLOR}", fillcolor="{ADDED_FILL}", penwidth="2.6", fontcolor="{ADDED_COLOR}"'
            )
        elif node_id in before_nodes and node_id not in after_nodes:
            style = (
                f'color="{REMOVED_COLOR}", fillcolor="{REMOVED_FILL}", penwidth="2.0", '
                f'style="rounded,filled,dashed", fontcolor="{REMOVED_COLOR}"'
            )
        else:
            style = (
                f'color="{UNCHANGED_COLOR}", fillcolor="{UNCHANGED_FILL}", penwidth="1.0", '
                f'fontcolor="#475569"'
            )
        parts.append(_node_statement(node, style))

    for edge in visible_edges:
        key = (edge["from"], edge["type"], edge["to"])
        if key in after_edge_ids and key not in before_edge_ids:
            style = f'color="{ADDED_COLOR}", penwidth="2.6", style="bold", fontcolor="{ADDED_COLOR}"'
        elif key in before_edge_ids and key not in after_edge_ids:
            style = f'color="{REMOVED_COLOR}", penwidth="2.0", style="dashed", fontcolor="{REMOVED_COLOR}"'
        else:
            style = f'color="{UNCHANGED_COLOR}", penwidth="1.0", fontcolor="#475569"'
        parts.append(_edge_statement(edge, style))

    parts.append("}")
    return "\n".join(parts)
