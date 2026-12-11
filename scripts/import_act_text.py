"""Import the official EU AI Act XHTML into ActPath's Relate legal graph.

Sources are the official EUR-Lex/Cellar XHTML files checked into
``data/sources``. The importer is deterministic and uses only the standard
library; it never fetches or modifies a source document.
"""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CONSOLIDATED = DATA / "sources" / "ai_act_02024R1689-20260727.xhtml"
ORIGINAL = DATA / "sources" / "ai_act_32024R1689.xhtml"
OMNIBUS = DATA / "sources" / "digital_omnibus_32026R1744.xhtml"
GDPR_CONSOLIDATED = DATA / "sources" / "gdpr_02016R0679-20160504.xhtml"
GDPR_ORIGINAL = DATA / "sources" / "gdpr_32016R0679.xhtml"
GRAPH = DATA / "ai_act.json"
CONSOLIDATED_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:02024R1689-20260727"
ORIGINAL_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32024R1689"
OMNIBUS_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32026R1744"
GDPR_CONSOLIDATED_URL = "https://eur-lex.europa.eu/eli/reg/2016/679/ojv"
GDPR_ORIGINAL_URL = "https://eur-lex.europa.eu/eli/reg/2016/679/oj"
NS = "{http://www.w3.org/1999/xhtml}"
ID_RE = re.compile(r"^(cpt|sec|art|anx)_([A-Za-z0-9]+)(?:\.([A-Za-z0-9_.]+))?$")
ARTICLE_REF = re.compile(r"\bArticle\s+(\d{1,3})(?:\((\d+)\))?(?:\(([a-z]{1,2})\))?", re.I)
ANNEX_QUOTES = "‘’“”'\""
ANNEX_GRID_MARKER = re.compile(r"\(([a-z]{1,3}|\d+[a-z]?)\)|(\d+[a-z]?)\.|([a-z])\.", re.I)
ANNEX_NUMBERED_POINT = re.compile(r"(\d+(?:\.\d+)*)\.")


def _parse(path: Path) -> ET.Element:
    raw = path.read_text(encoding="utf-8")
    raw = re.sub(r"<!DOCTYPE[^>]*>", "", raw, flags=re.I)
    return ET.fromstring(raw)


def _tag(element: ET.Element) -> str:
    return element.tag.removeprefix(NS)


def _text(element: ET.Element) -> str:
    return re.sub(r"\s+", " ", " ".join(element.itertext())).strip()


def official_annex_points(root: ET.Element) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Return every numbered or lettered Annex point in official document order."""
    points: list[dict[str, str]] = []
    indents: list[dict[str, str]] = []
    annexes: dict[str, ET.Element] = {}
    for element in root.iter():
        match = re.fullmatch(r"anx_([IVXLCDM]+)", element.attrib.get("id", ""), re.I)
        if match:
            annexes[match.group(1).upper()] = element
    for annex_number, annex in annexes.items():
        section = ""
        major: str | None = None

        def visit(element: ET.Element) -> None:
            nonlocal section, major
            classes = element.attrib.get("class", "").split()
            if "title-gr-seq-level-1" in classes:
                section = _text(element)
                major = None
                return
            if "grid-list" in classes:
                columns = list(element)
                marker_cell = next((child for child in columns
                                    if "grid-list-column-1" in child.attrib.get("class", "").split()), None)
                content_cell = next((child for child in columns
                                     if "grid-list-column-2" in child.attrib.get("class", "").split()), None)
                if marker_cell is not None and content_cell is not None:
                    marker = _text(marker_cell).strip(ANNEX_QUOTES)
                    match = ANNEX_GRID_MARKER.fullmatch(marker)
                    if match:
                        value = next(group for group in match.groups() if group).lower()
                        if value[0].isdigit():
                            major = value
                            label = value
                        else:
                            label = f"{major}({value})" if major else value
                        points.append({"annex": annex_number, "section": section, "label": label,
                                       "text": _text(content_cell)})
                    else:
                        indents.append({"annex": annex_number, "section": section, "marker": marker,
                                        "text": _text(content_cell)})
                    for child in list(content_cell):
                        visit(child)
                    return
            if element.tag.endswith("}p") and "norm" in classes:
                lead = (element.text or "").strip()
                match = ANNEX_NUMBERED_POINT.fullmatch(lead)
                if match:
                    major = match.group(1)
                    body = _text(element)
                    body = body[len(lead):].strip() if body.startswith(lead) else body
                    points.append({"annex": annex_number, "section": section, "label": major, "text": body})
                    return
            for child in list(element):
                visit(child)

        visit(annex)
    return points, indents


def _children_with_class(element: ET.Element, class_name: str) -> Iterator[ET.Element]:
    for child in element.iter():
        if class_name in child.attrib.get("class", "").split():
            yield child


def _node(node_id: str, label: str, title: str, body: str, article: str,
          source_url: str, anchor: str, consolidation_date: str) -> dict[str, Any]:
    is_gdpr = "2016R0679" in source_url or "2016/679" in source_url
    is_omnibus = "32026R1744" in source_url
    regulation = (
        "Regulation (EU) 2016/679" if is_gdpr else
        "Regulation (EU) 2026/1744" if is_omnibus else
        "Regulation (EU) 2024/1689"
    )
    return {
        "id": node_id,
        "label": label,
        "title": title or article,
        "summary": body[:500] or title or article,
        "search_text": body,
        "source": f"{regulation}, {article}; official EUR-Lex text: {source_url}#{anchor}",
        "source_url": f"{source_url}#{anchor}",
        "article": article,
        "number": article,
        "verbatim_text": body,
        "consolidation_date": consolidation_date,
        "instrument": "GDPR" if is_gdpr else "DIGITAL_OMNIBUS" if is_omnibus else "AI_ACT",
        "recorded_from": consolidation_date,
        "valid_from": consolidation_date,
        "needs_review": False,
    }


def _article_heading(element: ET.Element) -> str:
    titles = [e for e in element.iter() if "stitle-article-norm" in e.attrib.get("class", "").split()
              or "oj-sti-art" in e.attrib.get("class", "").split()]
    return _text(titles[0]) if titles else ""


def import_gdpr_text() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Import the GDPR's official consolidated provisions and OJ recitals as text nodes."""
    root = _parse(GDPR_CONSOLIDATED)
    parents = {child: parent for parent in root.iter() for child in list(parent)}
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    article_elements: dict[str, ET.Element] = {}
    by_anchor: dict[str, str] = {}

    for element in root.iter():
        anchor = element.attrib.get("id", "")
        chapter = re.fullmatch(r"cpt_([A-Za-z0-9]+)", anchor)
        section = re.fullmatch(r"sec_([A-Za-z0-9_.]+)", anchor)
        article = re.fullmatch(r"art_(\d+[a-z]*)", anchor, re.I)
        if chapter:
            number = chapter.group(1)
            title = next((_text(item) for item in element.iter()
                          if "title-division-2" in item.attrib.get("class", "").split()), "")
            node_id = f"gdpr_text_chapter_{number.lower()}"
            nodes.append(_node(node_id, "TextChapter", title or f"Chapter {number}", _text(element),
                               f"Chapter {number}", GDPR_CONSOLIDATED_URL, anchor, "2016-05-04"))
            by_anchor[anchor] = node_id
        elif section:
            number = section.group(1)
            title = next((_text(item) for item in element.iter()
                          if "title-division-3" in item.attrib.get("class", "").split()), "")
            node_id = f"gdpr_text_section_{number.lower().replace('.', '_')}"
            nodes.append(_node(node_id, "TextSection", title or f"Section {number}", _text(element),
                               f"Section {number}", GDPR_CONSOLIDATED_URL, anchor, "2016-05-04"))
            by_anchor[anchor] = node_id
        elif article:
            number = article.group(1).lower()
            article_name = f"Article {number}"
            node_id = f"gdpr_text_art_{number}"
            nodes.append(_node(node_id, "TextArticle", _article_heading(element) or article_name, _text(element),
                               article_name, GDPR_CONSOLIDATED_URL, anchor, "2016-05-04"))
            article_elements[number] = element
            by_anchor[anchor] = node_id

    # Preserve the hierarchy of chapter/section/article nodes using their official XHTML nesting.
    for anchor, node_id in by_anchor.items():
        parent = parents.get(next((element for element in root.iter() if element.attrib.get("id") == anchor), None))
        while parent is not None:
            parent_id = by_anchor.get(parent.attrib.get("id", ""))
            if parent_id:
                edges.append({"from": parent_id, "type": "CONTAINS", "to": node_id})
                break
            parent = parents.get(parent)

    for number, article in article_elements.items():
        article_id = f"gdpr_text_art_{number}"
        paragraph_ids: set[str] = set()
        for wrapper in article.iter():
            labels = [child for child in list(wrapper)
                      if "no-parag" in child.attrib.get("class", "").split()]
            if not labels:
                continue
            label = _text(labels[0]).rstrip(".").strip()
            if not re.fullmatch(r"\d+[a-z]?", label, re.I):
                continue
            label = label.lower()
            node_id = f"gdpr_text_art_{number}_par_{label}"
            if node_id in paragraph_ids:
                continue
            paragraph_ids.add(node_id)
            citation = f"Article {number}({label})"
            nodes.append(_node(node_id, "TextParagraph", citation, _text(wrapper), citation,
                               GDPR_CONSOLIDATED_URL, f"art_{number}.par_{label}", "2016-05-04"))
            edges.append({"from": article_id, "type": "CONTAINS", "to": node_id})

        for container in article.iter():
            children = list(container)
            for idx, child in enumerate(children):
                if "list" not in child.attrib.get("class", "").split():
                    continue
                marker = _text(child).strip("‘’“”")
                if not re.fullmatch(r"(?:\(?[a-z]{1,3}\)?|\(?\d+[a-z]?\)?)[.)]?", marker, re.I):
                    continue
                content = children[idx + 1] if idx + 1 < len(children) else child
                point = marker.strip().strip("().").lower()
                ancestor = parents.get(container)
                paragraph = "0"
                while ancestor is not None and ancestor is not article:
                    paragraph_label = next((item for item in list(ancestor)
                                            if "no-parag" in item.attrib.get("class", "").split()), None)
                    if paragraph_label is not None:
                        candidate = _text(paragraph_label).rstrip(".").strip().lower()
                        if re.fullmatch(r"\d+[a-z]?", candidate, re.I):
                            paragraph = candidate
                            break
                    ancestor = parents.get(ancestor)
                node_id = f"gdpr_text_art_{number}_point_{point}_par_{paragraph}"
                if any(node.get("id") == node_id for node in nodes):
                    continue
                citation = f"Article {number}({paragraph}), point {point}" if paragraph != "0" else f"Article {number}, point {point}"
                nodes.append(_node(node_id, "TextPoint", citation, _text(content), citation,
                                   GDPR_CONSOLIDATED_URL, f"art_{number}", "2016-05-04"))
                edges.append({"from": article_id, "type": "CONTAINS", "to": node_id})

    original = _parse(GDPR_ORIGINAL)
    recital_count = 0
    for element in original.iter():
        match = re.fullmatch(r"rct_(\d+)", element.attrib.get("id", ""))
        if not match:
            continue
        recital_number = match.group(1)
        node_id = f"gdpr_text_recital_{recital_number}"
        nodes.append(_node(node_id, "TextRecital", f"Recital {recital_number}", _text(element),
                           f"Recital {recital_number}", GDPR_ORIGINAL_URL,
                           f"rct_{recital_number}", "2016-05-04"))
        recital_count += 1

    if recital_count != 173:
        raise ValueError(f"Expected 173 official GDPR recitals in {GDPR_ORIGINAL.name}; found {recital_count}.")

    instrument = {
        "id": "gdpr_text_instrument",
        "label": "TextInstrument",
        "title": "Regulation (EU) 2016/679 (General Data Protection Regulation)",
        "summary": "Official GDPR text layer: consolidated articles, paragraphs and points plus original Official Journal recitals.",
        "search_text": "General Data Protection Regulation GDPR data protection",
        "source": f"Regulation (EU) 2016/679, CELEX 02016R0679-20160504; {GDPR_CONSOLIDATED_URL}",
        "source_url": GDPR_CONSOLIDATED_URL,
        "article": "Regulation (EU) 2016/679",
        "number": "02016R0679-20160504",
        "instrument": "GDPR",
        "consolidation_date": "2016-05-04",
        "recorded_from": "2016-05-04",
        "valid_from": "2016-05-04",
        "verbatim_text": "Regulation (EU) 2016/679 (General Data Protection Regulation)",
        "needs_review": False,
    }
    nodes.append(instrument)
    top_level_ids = {edge["to"] for edge in edges if edge["type"] == "CONTAINS"}
    for node in nodes:
        if node["id"] == instrument["id"] or node["id"] in top_level_ids:
            continue
        if node["label"] in {"TextChapter", "TextRecital"}:
            edges.append({"from": instrument["id"], "type": "CONTAINS", "to": node["id"]})

    return nodes, edges


def import_original_ai_act_article_10_paragraph_5() -> dict[str, Any]:
    """Retain the cited original Article 10(5) wording as historical source text."""
    root = _parse(ORIGINAL)
    paragraph = next((element for element in root.iter() if element.attrib.get("id") == "010.005"), None)
    if paragraph is None:
        raise ValueError(f"Article 10 is missing from {ORIGINAL.name}.")
    node = _node("text_ai_act_original_art_10_par_5", "TextParagraph",
                 "Article 10(5), original 2024 text", _text(paragraph), "Article 10(5)",
                 ORIGINAL_URL, "art_10", "2024-07-12")
    node["instrument"] = "AI_ACT_ORIGINAL"
    node["version_status"] = "original_official_journal_text"
    return node


def _explicit_gdpr_citations(ai_nodes: list[dict[str, Any]], gdpr_nodes: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Link only an explicit GDPR article citation found in an AI Act provision's own wording."""
    citation_pattern = re.compile(
        r"\bArticles?\s+(\d{1,3}[a-z]?)(?:\((\d+[a-z]?)\))?"
        r"(?:\s*,?\s*point\s*\(([a-z0-9]+)\))?\s*,?\s*of\s+(?:the\s+)?"
        r"Regulation\s+\(EU\)\s*2016/679\b",
        re.I,
    )
    reverse_pattern = re.compile(
        r"Regulation\s+\(EU\)\s*2016/679\s*,?\s*Articles?\s+"
        r"(\d{1,3}[a-z]?)(?:\((\d+[a-z]?)\))?",
        re.I,
    )
    citation_to_node = {str(node.get("article", "")): str(node["id"]) for node in gdpr_nodes
                        if node["label"] in {"TextArticle", "TextParagraph", "TextPoint"}}
    edges: list[dict[str, str]] = []
    seen: set[tuple[str, str, str]] = set()
    for node in ai_nodes:
        if node.get("instrument") not in {"AI_ACT", "AI_ACT_ORIGINAL"} \
                or node.get("label") not in {"TextParagraph", "TextPoint", "TextRecital"}:
            continue
        body = str(node.get("verbatim_text", ""))
        matches = list(citation_pattern.finditer(body)) + list(reverse_pattern.finditer(body))
        for match in matches:
            groups = match.groups()
            article_number = groups[0]
            paragraph = groups[1]
            point = groups[2] if len(groups) > 2 else None
            article_number = article_number.lower()
            citation = f"Article {article_number}({paragraph.lower()})" if paragraph else f"Article {article_number}"
            target_id: str | None = None
            if point:
                candidate = (
                    f"Article {article_number}({paragraph.lower()}), point {point.lower()}"
                    if paragraph else f"Article {article_number}, point {point.lower()}"
                )
                target_id = citation_to_node.get(candidate)
            if target_id is None:
                target_id = citation_to_node.get(citation)
            if target_id is None:
                continue
            edge_key = (str(node["id"]), target_id, match.group(0))
            if edge_key in seen:
                continue
            seen.add(edge_key)
            edges.append({"from": str(node["id"]), "type": "CITES", "to": target_id,
                          "matched_phrase": match.group(0)})
    return edges


def import_act_text() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return deterministic text-layer nodes and relationships."""
    root = _parse(CONSOLIDATED)
    parents = {child: parent for parent in root.iter() for child in list(parent)}
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    by_anchor: dict[str, str] = {}
    article_nodes: dict[str, ET.Element] = {}
    containers: list[tuple[str, ET.Element]] = []
    seen_anchors: set[str] = set()

    for element in root.iter():
        anchor = element.attrib.get("id", "")
        match = ID_RE.fullmatch(anchor)
        if not match or anchor in seen_anchors:
            continue
        kind, number, _suffix = match.groups()
        # Ignore title/subdivision IDs: the primary cpt/sec/art/anx element is canonical.
        if kind == "art" and anchor != f"art_{number}":
            continue
        if kind in {"cpt", "sec", "art", "anx"}:
            seen_anchors.add(anchor)
            containers.append((anchor, element))
            if kind == "art":
                article_nodes[number] = element

    for anchor, element in containers:
        kind, number, _suffix = ID_RE.fullmatch(anchor).groups()  # type: ignore[union-attr]
        label = {"cpt": "TextChapter", "sec": "TextSection", "art": "TextArticle", "anx": "TextAnnex"}[kind]
        article_name = {"cpt": f"Chapter {number}", "sec": f"Section {number}",
                        "art": f"Article {number}", "anx": f"Annex {number}"}[kind]
        heading = _article_heading(element) if kind == "art" else ""
        if kind == "cpt":
            heading = next((_text(e) for e in element.iter() if "title-division-2" in e.attrib.get("class", "").split()), "")
        elif kind == "sec":
            heading = next((_text(e) for e in element.iter() if "title-division-3" in e.attrib.get("class", "").split()), "")
        elif kind == "anx":
            heading = next((_text(e) for e in element.iter() if "title-annex-2" in e.attrib.get("class", "").split()), "")
        nid = f"text_{kind}_{number.lower()}"
        by_anchor[anchor] = nid
        nodes.append(_node(nid, label, heading or article_name, _text(element), article_name,
                           CONSOLIDATED_URL, anchor, "2026-07-27"))

    # Build structural containment by walking the XHTML tree with the current legal container.
    section_index = 0

    def walk(element: ET.Element, parent_id: str | None = None) -> None:
        nonlocal section_index
        anchor = element.attrib.get("id", "")
        current = by_anchor.get(anchor, parent_id)
        if anchor in by_anchor and parent_id and anchor != parent_id:
            edges.append({"from": parent_id, "type": "CONTAINS", "to": by_anchor[anchor]})
        if "title-gr-seq-level-1" in element.attrib.get("class", "").split():
            section_index += 1
            section_title = _text(element)
            section_number = re.search(r"\bSection\s+([A-Z0-9]+)", section_title, re.I)
            number_text = section_number.group(1) if section_number else str(section_index)
            section_id = f"text_section_{section_index}"
            parent_node = next((node for node in nodes if node["id"] == current), None)
            anchor_source = parent_node.get("source_url", CONSOLIDATED_URL) if parent_node else CONSOLIDATED_URL
            citation_anchor = anchor_source.split("#", 1)[-1]
            nodes.append(_node(section_id, "TextSection", section_title, section_title,
                               f"Section {number_text}", CONSOLIDATED_URL, citation_anchor, "2026-07-27"))
            if current:
                edges.append({"from": current, "type": "CONTAINS", "to": section_id})
            current = section_id
        for child in list(element):
            walk(child, current)
    walk(root)

    # Paragraphs: EUR-Lex marks each numbered paragraph with ``no-parag``.
    for number, article in article_nodes.items():
        article_id = f"text_art_{number}"
        paragraph_index = 0
        for wrapper in article.iter():
            labels = [child for child in list(wrapper) if "no-parag" in child.attrib.get("class", "").split()]
            if not labels:
                continue
            label_text = _text(labels[0]).rstrip(".").strip()
            if not re.fullmatch(r"\d+[a-z]?", label_text, re.I):
                continue
            paragraph_index += 1
            p_id = f"text_art_{number}_par_{label_text}"
            body = _text(wrapper)
            if any(n["id"] == p_id for n in nodes):
                continue
            nodes.append(_node(p_id, "TextParagraph", f"Article {number}({label_text})", body,
                               f"Article {number}({label_text})", CONSOLIDATED_URL,
                               f"art_{number}.par_{label_text}", "2026-07-27"))
            edges.append({"from": article_id, "type": "CONTAINS", "to": p_id})

        # Enumerated point rows (including subpoints) are represented as separate nodes.
        for container in article.iter():
            children = list(container)
            for idx, child in enumerate(children):
                if "list" not in child.attrib.get("class", "").split():
                    continue
                marker = _text(child).strip("\u2018\u2019\u201c\u201d")
                if not re.fullmatch(r"(?:\(?[a-z]{1,3}\)?|\(?\d+[a-z]?\)?)[.)]?", marker, re.I):
                    continue
                content = children[idx + 1] if idx + 1 < len(children) else child
                point_text = _text(content)
                point = marker.strip().strip("().")
                ancestor = parents.get(container)
                point_paragraph = "0"
                while ancestor is not None and ancestor is not article:
                    paragraph_label = next((child for child in list(ancestor)
                                            if "no-parag" in child.attrib.get("class", "").split()), None)
                    if paragraph_label is not None:
                        candidate = _text(paragraph_label).rstrip(".").strip()
                        if re.fullmatch(r"\d+[a-z]?", candidate, re.I):
                            point_paragraph = candidate.lower()
                            break
                    ancestor = parents.get(ancestor)
                p_id = f"text_art_{number}_point_{point.lower()}_par_{point_paragraph}"
                if any(n["id"] == p_id for n in nodes):
                    continue
                point_citation = f"Article {number}({point_paragraph}), point {point}" if point_paragraph != "0" else f"Article {number}, point {point}"
                nodes.append(_node(p_id, "TextPoint", point_citation, point_text,
                                   point_citation, CONSOLIDATED_URL,
                                   f"art_{number}", "2026-07-27"))
                edges.append({"from": article_id, "type": "CONTAINS", "to": p_id})

    # All 180 recitals come from the original Official Journal act: the 2026 consolidation omits them.
    original = _parse(ORIGINAL)
    for element in original.iter():
        match = re.fullmatch(r"rct_(\d+)", element.attrib.get("id", ""))
        if not match:
            continue
        number = match.group(1)
        rid = f"text_recital_{number}"
        nodes.append(_node(rid, "TextRecital", f"Recital {number}", _text(element),
                           f"Recital {number}", ORIGINAL_URL, f"rct_{number}", "2024-07-12"))

    # Import the exact complete numbered/lettered list used by coverage validation.
    annex_points, _annex_indents = official_annex_points(root)
    point_indices: dict[str, int] = {}
    for point in annex_points:
        annex_number = point["annex"]
        point_indices[annex_number] = point_indices.get(annex_number, 0) + 1
        section = point["section"]
        legal_point = point["label"]
        point_id = f"text_anx_{annex_number.lower()}_point_{point_indices[annex_number]:03d}"
        citation = f"Annex {annex_number}, point {legal_point}"
        node = _node(point_id, "TextPoint", f"{citation}: {section}" if section else citation,
                     point["text"], citation, CONSOLIDATED_URL, f"anx_{annex_number}", "2026-07-27")
        node["point_label"] = legal_point
        node["section"] = section
        nodes.append(node)
        edges.append({"from": f"text_anx_{annex_number.lower()}", "type": "CONTAINS", "to": point_id})

    # Article 3 definitions are derived from the exact official point text.
    act_data = json.loads(GRAPH.read_text(encoding="utf-8"))
    decision_nodes = [node for node in act_data["nodes"] if not node["id"].startswith("text_")]
    definition_ids: dict[str, str] = {}
    for point in list(nodes):
        match = re.fullmatch(r"Article 3(?:\((\d+[a-z]?)\))?, point (\d+[a-z]?)", point.get("article", ""), re.I)
        term_match = re.match(r"^[\u2018\u201c](.+?)[\u2019\u201d]\s+means\b", point.get("verbatim_text", ""), re.I)
        if not match or not term_match:
            continue
        point_number = match.group(2).lower()
        definition_id = f"definition_art_3_point_{point_number}"
        term = term_match.group(1).strip()
        node = _node(definition_id, "Definition", term, point["verbatim_text"],
                     f"Article 3({point_number})", CONSOLIDATED_URL, "art_3", "2026-07-27")
        node.update({"term": term, "point_number": point_number})
        nodes.append(node)
        edges.append({"from": definition_id, "type": "DEFINED_IN", "to": point["id"]})
        definition_ids[term.casefold()] = definition_id

    # These links record explicit concept use in the decision layer; they do
    # not participate in runtime classification.
    ai_system_definition = definition_ids.get("ai system")
    provider_definition = definition_ids.get("provider")
    deployer_definition = definition_ids.get("deployer")
    gpai_definition = definition_ids.get("general-purpose ai model")
    for decision in decision_nodes:
        label = decision.get("label")
        if ai_system_definition and label in {
            "Obligation", "ProhibitedPractice", "AnnexIIIPoint", "Exception", "ExceptionTask",
            "ExceptionCondition", "RiskCategory", "ModelCategory", "ScopeCondition",
        }:
            edges.append({"from": decision["id"], "type": "USES_TERM", "to": ai_system_definition})
        if label == "Role":
            target = provider_definition if decision["id"] == "role_provider" else deployer_definition
            if target:
                edges.append({"from": decision["id"], "type": "USES_TERM", "to": target})
        if label == "Obligation":
            bound_roles = [edge["to"] for edge in act_data["edges"]
                           if edge["from"] == decision["id"] and edge["type"] == "BINDS"]
            if "role_provider" in bound_roles and provider_definition:
                edges.append({"from": decision["id"], "type": "USES_TERM", "to": provider_definition})
            if "role_deployer" in bound_roles and deployer_definition:
                edges.append({"from": decision["id"], "type": "USES_TERM", "to": deployer_definition})
            if gpai_definition and decision["id"].startswith("gpai_"):
                edges.append({"from": decision["id"], "type": "USES_TERM", "to": gpai_definition})

    # Cited fine tiers are first-class nodes; links follow explicit provisions
    # named in the fine paragraph. SME/SMC mitigation rules stay separate.
    paragraphs = {node.get("article"): node for node in nodes if node["label"] == "TextParagraph"}
    penalty_specs = [
        ("Article 99(3)", "Article 99(3) prohibition fine", "general"),
        ("Article 99(4)", "Article 99(4) operator and notified-body fine", "general"),
        ("Article 99(5)", "Article 99(5) incorrect-information fine", "general"),
        ("Article 99(6)", "Article 99(6) SME fine adjustment", "SME"),
        ("Article 99(6a)", "Article 99(6a) SMC fine adjustment", "SMC"),
        ("Article 101(1)", "Article 101(1) GPAI model-provider fine", "GPAI"),
    ]
    penalty_ids: dict[str, str] = {}
    for citation, title, tier in penalty_specs:
        paragraph = paragraphs.get(citation)
        if paragraph is None:
            continue
        penalty_id = "penalty_" + citation.casefold().replace("article ", "art_").replace("(", "_").replace(")", "").replace(".", "")
        node = _node(penalty_id, "Penalty", title, paragraph["verbatim_text"], citation,
                     CONSOLIDATED_URL, "art_" + citation.split()[1].split("(")[0], "2026-07-27")
        node.update({"tier": tier, "fine_text": paragraph["verbatim_text"]})
        nodes.append(node)
        edges.append({"from": penalty_id, "type": "DEFINED_IN", "to": paragraph["id"]})
        penalty_ids[citation] = penalty_id

    for decision in decision_nodes:
        label = decision.get("label")
        if label not in {"Obligation", "ProhibitedPractice"}:
            continue
        citation = decision.get("article", "")
        if label == "ProhibitedPractice" and "Article 5(1)" in citation and "Article 99(3)" in penalty_ids:
            edges.append({"from": decision["id"], "type": "PENALISED_BY", "to": penalty_ids["Article 99(3)"]})
        para4 = paragraphs.get("Article 99(4)")
        if para4 and "Article 99(4)" in penalty_ids:
            referenced_articles = {m.group(1) for m in ARTICLE_REF.finditer(para4["verbatim_text"])}
            article_number = re.search(r"Article\s+(\d+)", citation)
            if article_number and article_number.group(1) in referenced_articles:
                edges.append({"from": decision["id"], "type": "PENALISED_BY", "to": penalty_ids["Article 99(4)"]})
        if label == "Obligation" and decision.get("id", "").startswith("gpai_") and "Article 101(1)" in penalty_ids:
            edges.append({"from": decision["id"], "type": "PENALISED_BY", "to": penalty_ids["Article 101(1)"]})
    for adjustment in ("Article 99(6)", "Article 99(6a)"):
        if adjustment not in penalty_ids:
            continue
        for base_tier in ("Article 99(3)", "Article 99(4)", "Article 99(5)"):
            if base_tier in penalty_ids:
                edges.append({"from": penalty_ids[adjustment], "type": "ADJUSTS", "to": penalty_ids[base_tier]})

    # Explicit article/annex citations become navigable references with the matched wording.
    article_ids = {n["id"] for n in nodes if n["label"] == "TextArticle"}
    provision_ids = {n["id"] for n in nodes}
    external_references: dict[str, tuple[str, str]] = {}
    for node in nodes:
        body = node.get("verbatim_text", "")
        for match in ARTICLE_REF.finditer(body):
            target = f"text_art_{match.group(1)}"
            if target in article_ids and target != node["id"]:
                paragraph_target = f"text_art_{match.group(1)}_par_{match.group(2)}" if match.group(2) else target
                if paragraph_target in provision_ids:
                    target = paragraph_target
                relation = "RECITAL_EXPLAINS" if node["label"] == "TextRecital" else "REFERS_TO"
                edges.append({"from": node["id"], "type": relation, "to": target,
                              "matched_phrase": match.group(0)})
        local_article = re.match(r"Article\s+(\d+)", node.get("article", ""))
        if local_article:
            for match in re.finditer(r"\bpoint\s+\(([a-z0-9]{1,2})\)\s+of\s+paragraph\s+(\d+)\b", body, re.I):
                target = f"text_art_{local_article.group(1)}_par_{match.group(2)}"
                if target in provision_ids and target != node["id"]:
                    edges.append({"from": node["id"], "type": "REFERS_TO", "to": target,
                                  "matched_phrase": match.group(0)})
            for match in re.finditer(
                r"\bparagraph\s+(\d+)(?:\s*,\s*(?:first|second|third|fourth)\s+subparagraph)?"
                r"(?:[^.;:]{0,80})?\bpoint\s+\(([a-z0-9]{1,2})\)", body, re.I,
            ):
                target = f"text_art_{local_article.group(1)}_par_{match.group(1)}"
                if target in provision_ids and target != node["id"]:
                    edges.append({"from": node["id"], "type": "REFERS_TO", "to": target,
                                  "matched_phrase": match.group(0)})
        for match in re.finditer(r"\bAnnex\s+([IVX]+)", body, re.I):
            target = f"text_anx_{match.group(1).lower()}"
            if target in {n["id"] for n in nodes} and target != node["id"]:
                edges.append({"from": node["id"], "type": "REFERS_TO", "to": target,
                              "matched_phrase": match.group(0)})
        for match in re.finditer(
            r"\b(Regulation|Directive|Decision|Recommendation)\s+\((EU|EEC|EC)\)\s+(?:No\s+)?(\d{4})/(\d{1,5})\b",
            body, re.I,
        ):
            kind, jurisdiction, year, number = match.groups()
            reference_id = f"external_{kind.lower()}_{jurisdiction.lower()}_{year}_{number}"
            external_references[reference_id] = (f"{kind} ({jurisdiction}) {year}/{number}", match.group(0))
            edges.append({"from": node["id"], "type": "REFERS_TO", "to": reference_id,
                          "matched_phrase": match.group(0)})
    for reference_id, (title, phrase) in external_references.items():
        nodes.append({
            "id": reference_id, "label": "ExternalReference", "title": title,
            "summary": f"External legal instrument explicitly cited in the EU AI Act: {phrase}.",
            "search_text": title, "verbatim_text": phrase,
            "source": f"Regulation (EU) 2024/1689, explicit cross-reference to {phrase}; {CONSOLIDATED_URL}",
            "source_url": CONSOLIDATED_URL, "article": "Cross-reference in Regulation (EU) 2024/1689",
            "number": title, "consolidation_date": "2026-07-27", "recorded_from": "2026-07-27",
            "valid_from": "2026-07-27", "needs_review": False,
        })

    # Digital Omnibus provisions are retained as source nodes and linked to provisions they amend.
    omnibus = _parse(OMNIBUS)
    omnibus_articles: list[tuple[str, ET.Element]] = []
    for element in omnibus.iter():
        match = re.fullmatch(r"art_(\d+)", element.attrib.get("id", ""))
        if match:
            omnibus_articles.append((match.group(1), element))
    for number, element in omnibus_articles:
        nid = f"text_omnibus_art_{number}"
        body = _text(element)
        nodes.append(_node(nid, "OmnibusArticle", f"Regulation 2026/1744, Article {number}", body,
                           f"Regulation (EU) 2026/1744 Article {number}", OMNIBUS_URL,
                           f"art_{number}", "2026-12-02"))
        if number == "1":
            # Article 1 is laid out as one sibling table per numbered amendment
            # item. Read the item's instruction cell and never infer amendments
            # from article references in the replacement quotation.
            annex_ids = {n["id"] for n in nodes if n["label"] == "TextAnnex"}
            for amendment_table in [child for child in list(element) if _tag(child) == "table"]:
                top_row = next((row for row in amendment_table.iter() if _tag(row) == "tr"), None)
                if top_row is None:
                    continue
                cells = [child for child in list(top_row) if _tag(child) in {"td", "th"}]
                if len(cells) < 2 or not re.fullmatch(r"\(\d+\)", _text(cells[0])):
                    continue
                directive = next((_text(child) for child in list(cells[1]) if _tag(child) == "p"), "")
                table_text = _text(amendment_table)
                art_match = re.search(r"\bArticle\s+(\d{1,3}[a-z]?)", directive, re.I)
                if not art_match and re.search(r"following articles?\b", directive, re.I):
                    art_match = re.search(r"\bArticle\s+(\d{1,3}[a-z]?)", table_text, re.I)
                target: str | None = None
                if art_match:
                    candidate = f"text_art_{art_match.group(1).lower()}"
                    if candidate in article_ids:
                        target = candidate
                if target is None:
                    annex_match = re.search(r"\bAnnex\s+([IVX]+)", directive, re.I)
                    if annex_match:
                        candidate = f"text_anx_{annex_match.group(1).lower()}"
                        if candidate in annex_ids:
                            target = candidate
                if target:
                    edges.append({"from": nid, "type": "AMENDS", "to": target,
                                  "matched_phrase": directive or table_text[:250]})

    historical_10_5 = import_original_ai_act_article_10_paragraph_5()
    nodes.append(historical_10_5)
    gdpr_nodes, gdpr_edges = import_gdpr_text()
    nodes.extend(gdpr_nodes)
    edges.extend(gdpr_edges)
    edges.extend(_explicit_gdpr_citations(nodes, gdpr_nodes))

    # Deduplicate relationships while preserving order.
    seen: set[tuple[str, str, str, str]] = set()
    unique_edges: list[dict[str, Any]] = []
    for edge in edges:
        key = (edge["from"], edge["type"], edge["to"], edge.get("matched_phrase", ""))
        if key not in seen:
            seen.add(key)
            unique_edges.append(edge)
    return nodes, unique_edges


def merge_graph(source: Path = GRAPH) -> tuple[int, int]:
    data = json.loads(source.read_text(encoding="utf-8"))
    text_nodes, text_edges = import_act_text()
    kept = [node for node in data["nodes"]
            if not node["id"].startswith(("text_", "gdpr_text_"))]
    ids = {node["id"] for node in kept}
    imported_ids: set[str] = set()
    for node in text_nodes:
        if node["id"] not in ids and node["id"] not in imported_ids:
            kept.append(node)
            imported_ids.add(node["id"])
    # Article 54's authorised-representative duty is conditional on the GPAI
    # model provider being established outside the Union. Keep it as a cited
    # graph obligation and condition; it is not added to the audit verdict path.
    if not any(node["id"] == "role_gpai_model_provider" for node in kept):
        kept.append({
            "id": "role_gpai_model_provider", "label": "Role", "title": "GPAI model provider",
            "summary": "The provider that places a general-purpose AI model on the market.",
            "source": "Regulation (EU) 2024/1689, Article 3(63); official consolidated EUR-Lex text.",
            "article": "Article 3(63)", "source_url": f"{CONSOLIDATED_URL}#art_3",
            "intake_code": "gpai_model_provider", "needs_review": False,
            "recorded_from": "2024-07-12", "valid_from": "2024-08-01",
        })
    if not any(node["id"] == "gpai_authorised_representative" for node in kept):
        kept.append({
            "id": "gpai_authorised_representative", "label": "Obligation",
            "title": "Appoint an authorised representative for a GPAI model",
            "summary": "A GPAI model provider established outside the Union must appoint an authorised representative in writing before placing the model on the Union market.",
            "source": "Regulation (EU) 2024/1689, Article 54(1); official consolidated EUR-Lex text.",
            "article": "Article 54(1)", "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_54",
            "effective_date": "2025-08-02", "intake_code": "gpai_authorised_representative",
            "needs_review": False, "recorded_from": "2024-07-12", "valid_from": "2024-08-01",
            "plain_title": "Appoint an EU representative when based outside the EU",
            "plain_summary": "If the GPAI model provider is established outside the EU, appoint an authorised representative before placing the model on the EU market.",
        })
    for node in kept:
        if node["id"] == "gpai_authorised_representative":
            node["source_url"] = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_54"
    if not any(node["id"] == "gpai_provider_outside_union" for node in kept):
        kept.append({
            "id": "gpai_provider_outside_union", "label": "ScopeCondition",
            "title": "GPAI model provider established outside the Union",
            "summary": "The Article 54(1) authorised-representative duty applies where the GPAI model provider is established outside the Union.",
            "source": "Regulation (EU) 2024/1689, Article 54(1); official consolidated EUR-Lex text.",
            "article": "Article 54(1)", "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_54",
            "needs_review": False, "recorded_from": "2024-07-12", "valid_from": "2024-08-01",
        })
    data["edges"] = [edge for edge in data["edges"]
                     if not edge["from"].startswith(("text_", "gdpr_text_"))
                     and not edge["to"].startswith(("text_", "gdpr_text_"))]
    existing = {(edge["from"], edge["type"], edge["to"], edge.get("matched_phrase", "")) for edge in data["edges"]}
    data["nodes"] = kept
    data["edges"].extend(edge for edge in text_edges if (edge["from"], edge["type"], edge["to"], edge.get("matched_phrase", "")) not in existing)
    text_by_id = {node["id"]: node for node in text_nodes}
    # Ground every decision provision in its cited paragraph/point. This is a
    # deterministic citation mapping, not a classification rule.
    for decision in kept:
        if decision.get("label") not in {"Obligation", "ProhibitedPractice", "AnnexIIIPoint", "Exception", "ApplicationDate"}:
            continue
        citation = str(decision.get("article", ""))
        targets: list[str] = []
        annex_match = re.search(r"Annex\s+III,?\s+point\s+(\d+)(?:\(([a-z])\))?", citation, re.I)
        if annex_match:
            point, subpoint = annex_match.groups()
            search = f"Annex III, point {point}" + (f"({subpoint})" if subpoint else "")
            candidates = [n["id"] for n in text_nodes if n.get("article", "").casefold() == search.casefold()]
            targets.extend(candidates[:1])
        else:
            for match in ARTICLE_REF.finditer(citation):
                art, paragraph, _point = match.groups()
                target = f"text_art_{art}_par_{paragraph}" if paragraph else f"text_art_{art}"
                if target not in text_by_id:
                    target = f"text_art_{art}"
                if target in text_by_id:
                    targets.append(target)
        for target in dict.fromkeys(targets):
            edge = {"from": decision["id"], "type": "GROUNDED_IN", "to": target}
            key = (edge["from"], edge["type"], edge["to"], "")
            if key not in existing:
                data["edges"].append(edge)
                existing.add(key)
    article54_edges = [
        {"from": "gpai_authorised_representative", "type": "BINDS", "to": "role_gpai_model_provider"},
        {"from": "gpai_authorised_representative", "type": "DEFINED_IN", "to": "article_54"},
        {"from": "gpai_authorised_representative", "type": "APPLIES_FROM", "to": "date_gpai_application"},
        {"from": "gpai_authorised_representative", "type": "ONLY_WHEN", "to": "gpai_provider_outside_union"},
        {"from": "gpai_authorised_representative", "type": "GROUNDED_IN", "to": "text_art_54_par_1"},
        {"from": "gpai_documentation", "type": "BINDS", "to": "role_gpai_model_provider"},
        {"from": "gpai_systemic_risk", "type": "BINDS", "to": "role_gpai_model_provider"},
    ]
    for edge in article54_edges:
        key = (edge["from"], edge["type"], edge["to"], "")
        if edge["from"] in {node["id"] for node in kept} and edge["to"] in {node["id"] for node in kept} and key not in existing:
            data["edges"].append(edge)
            existing.add(key)
    law_id = next((node["id"] for node in kept if node.get("label") == "Law"), None)
    if law_id:
        for node in text_nodes:
            if (node.get("instrument") != "GDPR"
                    and (node["label"] in {"TextChapter", "TextAnnex", "TextRecital", "OmnibusArticle"}
                         or (node.get("instrument") == "AI_ACT_ORIGINAL"
                             and node["label"] == "TextParagraph"))):
                edge = {"from": law_id, "type": "CONTAINS", "to": node["id"]}
                key = (edge["from"], edge["type"], edge["to"], "")
                if key not in existing:
                    data["edges"].append(edge)
                    existing.add(key)
    data["version"] = "2026-12-10-official-act-text-v24"
    source.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return len(text_nodes), len(text_edges)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Merge imported nodes into data/ai_act.json.")
    args = parser.parse_args()
    if args.write:
        nodes, edges = merge_graph()
        print(f"Imported {nodes} text nodes and {edges} text relationships.")
    else:
        nodes, edges = import_act_text()
        print(f"Preview: {len(nodes)} text nodes, {len(edges)} text relationships.")


if __name__ == "__main__":
    main()
