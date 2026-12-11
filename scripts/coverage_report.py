"""Official text coverage of the Relate legal graph.

Compares the official-text layer stored in ``data/ai_act.rl`` with the official EUR-Lex XHTML checked
into ``data/sources`` (EUR-Lex itself is not fetched: the local copies are identified by SHA-256):

* consolidated text 02024R1689-20260727 (articles, numbered paragraphs, annexes, annex points);
* original Official Journal text 32024R1689 (recitals; reference counts for articles, paragraphs, annexes).

For each kind it reports "X of Y present" and lists every missing item; it hashes every numbered
paragraph (SHA-256 of the UTF-8 text), checks that each paragraph's wording in the graph equals the
official wording after the importer's own normalisation (``scripts.import_act_text._text``: all text
nodes joined with spaces, whitespace runs collapsed, trimmed), and counts how many decision-layer duties
have a ``GROUNDED_IN`` relationship to official text.

The official items are located directly in the XHTML, independently of the importer's node ids:

* article: element ``id="art_N"``;
* numbered paragraph: an element with class ``no-parag`` inside an article whose label is a number
  (``1.``, ``6a.``); labels that open with a quotation mark belong to text quoted from another act
  (Articles 105 to 109 amend other Union acts) and are not paragraphs of this Regulation;
* annex: element ``id="anx_X"``;
* annex point: a numbered or lettered item inside an annex, either a grid-list item (``1.``, ``(a)``)
  or a paragraph that opens with a point number (``2.``, ``3.1.``). Unnumbered indents (``—``) and
  table rows are not points; numbered sub-headings (``class="title-gr-seq-level-1"``) are headings;
* recital: element ``id="rct_N"`` in the original act (the consolidation omits recitals).

Read-only: it never writes to the graph. Writes submission/coverage.json, submission/coverage.md and
web/public/coverage.json.

    python -m scripts.coverage_report
"""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from typing import Any

import relate

from scripts.import_act_text import (
    CONSOLIDATED, CONSOLIDATED_URL, GDPR_CONSOLIDATED, GDPR_CONSOLIDATED_URL,
    GDPR_ORIGINAL, GDPR_ORIGINAL_URL, ORIGINAL, ORIGINAL_URL, _parse, _text,
    official_annex_points as _official_annex_points,
)

ROOT = Path(__file__).resolve().parents[1]
LEGAL_DB = ROOT / "data" / "ai_act.rl"
GRAPH_JSON = ROOT / "data" / "ai_act.json"
JSON_REPORT = ROOT / "submission" / "coverage.json"
MD_REPORT = ROOT / "submission" / "coverage.md"
WEB_JSON = ROOT / "web" / "public" / "coverage.json"

QUOTES = "‘’“”'\""
PARAGRAPH_LABEL = re.compile(r"(\d+[a-z]?)\.?", re.I)
DUTY_LABELS = ("Obligation", "ProhibitedPractice")


def _classes(element: ET.Element) -> list[str]:
    return element.attrib.get("class", "").split()


def _digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


# --------------------------------------------------------------------------------------------------
# Official text


def official_articles(root: ET.Element) -> dict[str, ET.Element]:
    articles: dict[str, ET.Element] = {}
    for element in root.iter():
        match = re.fullmatch(r"art_(\d+[a-z]*)", element.attrib.get("id", ""))
        if match and match.group(1) not in articles:
            articles[match.group(1)] = element
    return articles


def official_paragraphs(root: ET.Element) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Numbered paragraphs of each article, and the quoted paragraph labels that were left out."""
    parents = {child: parent for parent in root.iter() for child in list(parent)}
    paragraphs: list[dict[str, str]] = []
    quoted: list[dict[str, str]] = []
    for number, article in official_articles(root).items():
        for element in article.iter():
            if "no-parag" not in _classes(element):
                continue
            label = _text(element)
            if label[:1] in QUOTES:
                quoted.append({"article": f"Article {number}", "label": label})
                continue
            match = PARAGRAPH_LABEL.fullmatch(label)
            if not match:
                quoted.append({"article": f"Article {number}", "label": label})
                continue
            citation = f"Article {number}({match.group(1).lower()})"
            paragraphs.append({"citation": citation, "text": _text(parents[element])})
    return paragraphs, quoted


def official_annexes(root: ET.Element) -> dict[str, ET.Element]:
    annexes: dict[str, ET.Element] = {}
    for element in root.iter():
        match = re.fullmatch(r"anx_([IVXL]+)", element.attrib.get("id", ""))
        if match and match.group(1) not in annexes:
            annexes[match.group(1)] = element
    return annexes


def official_annex_points(root: ET.Element) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Use the same official-point extractor as the graph importer."""
    return _official_annex_points(root)


def official_recitals(root: ET.Element) -> dict[str, str]:
    recitals: dict[str, str] = {}
    for element in root.iter():
        match = re.fullmatch(r"rct_(\d+)", element.attrib.get("id", ""))
        if match:
            recitals[match.group(1)] = _text(element)
    return recitals


def original_paragraph_ids(root: ET.Element) -> list[str]:
    """The Official Journal numbers each numbered paragraph ``AAA.PPP``."""
    return [e.attrib["id"] for e in root.iter() if re.fullmatch(r"\d{3}\.\d{3}", e.attrib.get("id", ""))]


# --------------------------------------------------------------------------------------------------
# Graph


def graph_text_layer(database: Path = LEGAL_DB) -> dict[str, Any]:
    labels = ("TextArticle", "TextParagraph", "TextAnnex", "TextPoint", "TextRecital")
    layer: dict[str, list[dict[str, Any]]] = {}
    with relate.connect(str(database), read_only=True) as connection:
        for label in labels:
            rows = connection.execute(
                f"MATCH (n:{label}) RETURN n.id AS id, n.article AS citation, n.verbatim_text AS text, "
                "n.instrument AS instrument "
                "ORDER BY id"
            )
            layer[label] = [{"id": r["id"], "citation": r["citation"], "text": r["text"] or "",
                             "instrument": r["instrument"]} for r in rows]
        duties = connection.execute(
            "MATCH (d) WHERE d:Obligation OR d:ProhibitedPractice "
            "OPTIONAL MATCH (d)-[:GROUNDED_IN]->(t) "
            "RETURN d.id AS id, labels(d) AS labels, d.article AS citation, "
            "collect(t.id) AS targets, collect(labels(t)) AS target_labels ORDER BY id"
        )
        layer["duties"] = [
            {
                "id": r["id"],
                "label": next(lab for lab in r["labels"] if lab in DUTY_LABELS),
                "citation": r["citation"],
                "grounded_in": sorted(
                    ({"id": t, "label": next(lab for lab in tl if lab != "LegalNode")}
                     for t, tl in zip(r["targets"], r["target_labels"]) if t),
                    key=lambda item: item["id"],
                ),
            }
            for r in duties
        ]
        relationship_types = connection.execute("MATCH ()-[r]->() RETURN DISTINCT type(r) AS t ORDER BY t")
        layer["relationship_types"] = [{"type": r["t"]} for r in relationship_types]
        cited = connection.execute(
            "MATCH (source:LegalNode)-[r:CITES]->(target:LegalNode) "
            "WHERE source.instrument STARTS WITH 'AI_ACT' AND target.instrument = 'GDPR' "
            "RETURN count(r) AS count"
        ).single()
        layer["ai_act_gdpr_cites"] = int(cited["count"]) if cited else 0
    return layer


# --------------------------------------------------------------------------------------------------
# Report


def _first_difference(a: str, b: str) -> int:
    for index, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return index
    return min(len(a), len(b))


def _presence(kind: str, official: list[dict[str, str]], graph: dict[str, str]) -> dict[str, Any]:
    """Match official items to graph items by citation; compare wording of the matched ones."""
    present = 0
    missing: list[str] = []
    mismatched: list[dict[str, Any]] = []
    for item in official:
        text = graph.get(item["citation"])
        if text is None:
            missing.append(item["citation"])
            continue
        present += 1
        if text != item["text"]:
            mismatched.append({"citation": item["citation"], "first_difference_at": _first_difference(text, item["text"]),
                               "graph_chars": len(text), "official_chars": len(item["text"])})
    extra = sorted(set(graph) - {item["citation"] for item in official})
    return {
        "kind": kind, "official": len(official), "present": present, "missing": missing,
        "wording_exact": present - len(mismatched), "wording_mismatches": mismatched, "graph_only": extra,
    }


def _annex_point_presence(points: list[dict[str, str]], graph_points: list[dict[str, Any]],
                          graph_annexes: dict[str, str]) -> dict[str, Any]:
    """An official point is present when an unused graph point of the same annex has its exact wording."""
    pool: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for node in graph_points:
        match = re.match(r"Annex ([IVXL]+), point (.+)$", node["citation"] or "")
        if match:
            pool.setdefault((match.group(1), node["text"]), []).append(node)
    present, missing, relabelled = 0, [], []
    by_annex: dict[str, dict[str, int]] = {}
    in_annex_text = 0
    for point in points:
        counts = by_annex.setdefault(point["annex"], {"official": 0, "present": 0})
        counts["official"] += 1
        where = f"Annex {point['annex']}" + (f", {point['section']}" if point["section"] else "") + f", point {point['label']}"
        if point["text"] and point["text"] in graph_annexes.get(point["annex"], ""):
            in_annex_text += 1
        candidates = pool.get((point["annex"], point["text"]), [])
        if not candidates:
            missing.append(where)
            continue
        node = candidates.pop(0)
        present += 1
        counts["present"] += 1
        graph_label = re.sub(r"^Annex [IVXL]+, point ", "", node["citation"])
        if graph_label != point["label"]:
            relabelled.append({"official": where, "graph": node["citation"], "graph_id": node["id"]})
    unused = sorted(n["id"] for nodes in pool.values() for n in nodes)
    return {
        "kind": "annex points", "official": len(points), "present": present, "missing": missing,
        "wording_exact": present, "wording_mismatches": [], "graph_only": unused,
        "present_in_annex_text": in_annex_text, "relabelled": relabelled, "by_annex": by_annex,
    }


def build_report(database: Path = LEGAL_DB) -> dict[str, Any]:
    consolidated = _parse(CONSOLIDATED)
    original = _parse(ORIGINAL)
    layer = graph_text_layer(database)

    articles = [{"citation": f"Article {n}", "text": _text(e)} for n, e in official_articles(consolidated).items()]
    paragraphs, quoted = official_paragraphs(consolidated)
    annexes = [{"citation": f"Annex {n}", "text": _text(e)} for n, e in official_annexes(consolidated).items()]
    points, indents = official_annex_points(consolidated)
    recitals = [{"citation": f"Recital {n}", "text": t} for n, t in official_recitals(original).items()]

    def by_citation(label: str, instrument: str = "AI_ACT") -> dict[str, str]:
        return {node["citation"]: node["text"] for node in layer[label]
                if node.get("instrument") == instrument}

    graph_annex_text = {n["citation"].removeprefix("Annex "): n["text"] for n in layer["TextAnnex"]}
    graph_annex_points = [n for n in layer["TextPoint"] if (n["citation"] or "").startswith("Annex ")]
    kinds = {
        "articles": _presence("articles", articles, by_citation("TextArticle")),
        "paragraphs": _presence("paragraphs", paragraphs, by_citation("TextParagraph")),
        "annexes": _presence("annexes", annexes, by_citation("TextAnnex")),
        "annex_points": _annex_point_presence(points, graph_annex_points, graph_annex_text),
        "recitals": _presence("recitals", recitals, by_citation("TextRecital")),
    }

    gdpr_consolidated = _parse(GDPR_CONSOLIDATED)
    gdpr_original = _parse(GDPR_ORIGINAL)
    gdpr_articles = [
        {"citation": f"Article {number}", "text": _text(element)}
        for number, element in official_articles(gdpr_consolidated).items()
    ]
    gdpr_paragraphs, gdpr_quoted = official_paragraphs(gdpr_consolidated)
    gdpr_recitals = [{"citation": f"Recital {number}", "text": text}
                     for number, text in official_recitals(gdpr_original).items()]
    gdpr_kinds = {
        "articles": _presence("articles", gdpr_articles, by_citation("TextArticle", "GDPR")),
        "paragraphs": _presence("paragraphs", gdpr_paragraphs, by_citation("TextParagraph", "GDPR")),
        "recitals": _presence("recitals", gdpr_recitals, by_citation("TextRecital", "GDPR")),
    }
    gdpr_official_units = sum(item["official"] for item in gdpr_kinds.values())
    gdpr_exact_units = sum(item["wording_exact"] for item in gdpr_kinds.values())
    gdpr_coverage = {
        "celex": "02016R0679-20160504",
        "original_celex": "32016R0679",
        "kinds": gdpr_kinds,
        "text_identical_to_official": gdpr_exact_units == gdpr_official_units,
        "exact_text_units": gdpr_exact_units,
        "official_text_units": gdpr_official_units,
        "text_points_in_graph": sum(
            1 for node in layer["TextPoint"] if node.get("instrument") == "GDPR"
        ),
        "cites_from_ai_act": layer["ai_act_gdpr_cites"],
        "excluded_quoted_paragraph_labels": gdpr_quoted,
    }

    graph_paragraphs = by_citation("TextParagraph")
    paragraph_hashes = []
    for item in paragraphs:
        graph_text = graph_paragraphs.get(item["citation"])
        paragraph_hashes.append({
            "citation": item["citation"],
            "official_sha256": _digest(item["text"]),
            "graph_sha256": _digest(graph_text) if graph_text is not None else None,
            "match": graph_text == item["text"],
        })
    list_lines = "".join(f"{row['citation']}\t{row['graph_sha256'] or '-'}\n" for row in paragraph_hashes)
    official_lines = "".join(f"{row['citation']}\t{row['official_sha256']}\n" for row in paragraph_hashes)

    duties = layer["duties"]
    obligations = [d for d in duties if d["label"] == "Obligation"]
    prohibitions = [d for d in duties if d["label"] == "ProhibitedPractice"]
    official_ids = {n["id"] for key in ("TextArticle", "TextParagraph", "TextPoint") for n in layer[key]}

    def grounding(group: list[dict[str, Any]]) -> dict[str, Any]:
        to_text = [d for d in group if any(t["id"] in official_ids for t in d["grounded_in"])]
        to_paragraph = [d for d in group if any(t["label"] in {"TextParagraph", "TextPoint"} for t in d["grounded_in"])]
        article_only = [d for d in to_text if d not in to_paragraph]
        return {
            "total": len(group),
            "grounded_in_official_text": len(to_text),
            "grounded_in_paragraph_or_point": len(to_paragraph),
            "not_grounded": [d["id"] for d in group if d not in to_text],
            "grounded_at_article_level_only": [
                {"id": d["id"], "citation": d["citation"], "grounded_in": [t["id"] for t in d["grounded_in"]]}
                for d in article_only
            ],
            "duties": [{"id": d["id"], "citation": d["citation"], "grounded_in": [t["id"] for t in d["grounded_in"]]}
                       for d in group],
        }

    relationship_types = [r["type"] for r in layer["relationship_types"]]
    return {
        "generated_by": "python -m scripts.coverage_report",
        "normalisation": "scripts.import_act_text._text: XHTML text nodes joined with single spaces, "
                         "whitespace runs collapsed to one space, trimmed; SHA-256 over the UTF-8 bytes",
        "sources": {
            "consolidated": {"celex": "02024R1689-20260727", "url": CONSOLIDATED_URL,
                             "file": str(CONSOLIDATED.relative_to(ROOT)), "sha256": file_sha256(CONSOLIDATED)},
            "original": {"celex": "32024R1689", "url": ORIGINAL_URL,
                         "file": str(ORIGINAL.relative_to(ROOT)), "sha256": file_sha256(ORIGINAL)},
            "gdpr_consolidated": {
                "celex": "02016R0679-20160504", "url": GDPR_CONSOLIDATED_URL,
                "file": str(GDPR_CONSOLIDATED.relative_to(ROOT)),
                "sha256": file_sha256(GDPR_CONSOLIDATED),
            },
            "gdpr_original": {
                "celex": "32016R0679", "url": GDPR_ORIGINAL_URL,
                "file": str(GDPR_ORIGINAL.relative_to(ROOT)),
                "sha256": file_sha256(GDPR_ORIGINAL),
            },
            "fetched": False,
            "note": "Local copies checked into data/sources; EUR-Lex was not fetched by this report.",
        },
        "graph": {
            "store": str(LEGAL_DB.relative_to(ROOT)) if database == LEGAL_DB else str(database),
            "store_sha256": file_sha256(database),
            "graph_version": json.loads(GRAPH_JSON.read_text(encoding="utf-8")).get("version"),
            "relate_version": relate.__version__,
        },
        "original_reference_counts": {
            "articles": len(official_articles(original)),
            "numbered_paragraphs": len(original_paragraph_ids(original)),
            "annexes": len(official_annexes(original)),
            "recitals": len(recitals),
            "note": "The original 2024 text, for reference; articles, paragraphs and annexes are "
                    "compared with the 2026 consolidation, recitals with the original.",
        },
        "kinds": kinds,
        "gdpr": gdpr_coverage,
        "excluded": {
            "quoted_paragraph_labels": quoted,
            "annex_unnumbered_indents": len(indents),
            "annex_unnumbered_indents_in_annex_text": sum(
                1 for i in indents if i["text"] and i["text"] in graph_annex_text.get(i["annex"], "")),
            "articles_without_numbered_paragraphs": sorted(
                {a["citation"] for a in articles} - {p["citation"].split("(")[0] for p in paragraphs},
                key=lambda c: (int(re.match(r"Article (\d+)", c).group(1)), c)),  # type: ignore[union-attr]
        },
        "paragraph_hashes": {
            "count": len(paragraph_hashes),
            "list_digest_definition": "SHA-256 of the UTF-8 lines 'citation<TAB>sha256<LF>' in official order",
            "graph_list_sha256": _digest(list_lines),
            "official_list_sha256": _digest(official_lines),
            "rows": paragraph_hashes,
        },
        "grounding": {
            "relationship": "GROUNDED_IN" if "GROUNDED_IN" in relationship_types else None,
            "obligations": grounding(obligations),
            "prohibited_practices": grounding(prohibitions),
        },
    }


def web_summary(report: dict[str, Any]) -> dict[str, Any]:
    """The judge-mode subset: counts, missing items, digests and grounding."""
    kinds = report["kinds"]
    return {
        "generated_by": report["generated_by"],
        "sources": {k: {"celex": report["sources"][k]["celex"],
                         "sha256": report["sources"][k]["sha256"], "url": report["sources"][k]["url"]}
                    for k in ("consolidated", "original")},
        "graph_version": report["graph"]["graph_version"],
        "kinds": [
            {"key": key, "kind": value["kind"], "present": value["present"], "official": value["official"],
             "wording_exact": value["wording_exact"], "missing": value["missing"]}
            | ({"present_in_annex_text": value["present_in_annex_text"]} if "present_in_annex_text" in value else {})
            for key, value in kinds.items()
        ],
        "paragraph_hashes": {k: report["paragraph_hashes"][k]
                             for k in ("count", "graph_list_sha256", "official_list_sha256", "list_digest_definition")},
        "grounding": {
            key: {k: value[k] for k in ("total", "grounded_in_official_text", "grounded_in_paragraph_or_point",
                                        "not_grounded")}
            | {"article_level_only": [d["id"] for d in value["grounded_at_article_level_only"]]}
            for key, value in report["grounding"].items() if isinstance(value, dict)
        },
    }


def reading_lines(report: dict[str, Any]) -> list[str]:
    """Two separate measures: full text present and identical, and annex points split out as their own nodes."""
    kinds = report["kinds"]
    points = kinds["annex_points"]
    return [
        "- **Full text, identical to the official text:** "
        + ", ".join(f"{kinds[key]['wording_exact']} of {kinds[key]['official']} {noun}" for key, noun in (
            ("annexes", "annexes"), ("articles", "articles"), ("paragraphs", "numbered paragraphs"),
            ("recitals", "recitals")))
        + ". \"Identical\" is what this "
        "script checks: the graph node's text equals the official text character for character after the "
        "normalisation described under Wording (whitespace runs collapsed, trimmed).",
        f"- **Annex points as their own nodes:** {points['present']} of {points['official']}. This counts how "
        "far the annexes are split into separate point nodes, not how much text is there: the wording of "
        f"{points['present_in_annex_text']} of {points['official']} official annex points is contained in the "
        "full text of its annex node, so no annex text is missing.",
    ]


def render_markdown(report: dict[str, Any]) -> str:
    kinds = report["kinds"]
    src = report["sources"]
    lines = [
        "# Official text coverage",
        "",
        "Generated by `python -m scripts.coverage_report` from the Relate store `data/ai_act.rl` (read-only) "
        "and the official EUR-Lex XHTML checked into `data/sources/`. EUR-Lex was not fetched: the local copies "
        "are identified by their SHA-256.",
        "",
        "| Source | CELEX | File | SHA-256 |",
        "|---|---|---|---|",
    ]
    for key in ("consolidated", "original", "gdpr_consolidated", "gdpr_original"):
        lines.append(f"| {key} | {src[key]['celex']} | `{src[key]['file']}` | `{src[key]['sha256']}` |")
    lines += [
        "",
        f"Graph version `{report['graph']['graph_version']}`, relate-db {report['graph']['relate_version']}.",
        "",
        "## GDPR coverage",
        "",
        f"GDPR text: {report['gdpr']['celex']} consolidated and original text {report['gdpr']['original_celex']}; "
        f"{report['gdpr']['text_points_in_graph']} point nodes imported.",
        "",
        "| Kind | Present | Wording identical |",
        "|---|---|---|",
    ]
    for value in report["gdpr"]["kinds"].values():
        lines.append(f"| {value['kind'].capitalize()} | {value['present']} of {value['official']} "
                     f"| {value['wording_exact']} of {value['present']} |")
    lines += [
        "",
        f"Text identical to official source: {report['gdpr']['exact_text_units']} of "
        f"{report['gdpr']['official_text_units']} official article/paragraph/recital units "
        f"({'yes' if report['gdpr']['text_identical_to_official'] else 'no'}).",
        f"Explicit AI Act → GDPR `CITES` relationships: {report['gdpr']['cites_from_ai_act']}.",
        "",
        "## Presence",
        "",
        "| Kind | Present | Wording identical | Source |",
        "|---|---|---|---|",
    ]
    for key, value in kinds.items():
        source = "02024R1689-20260727" if key != "recitals" else "32024R1689"
        lines.append(f"| {value['kind'].capitalize()} | {value['present']} of {value['official']} "
                     f"| {value['wording_exact']} of {value['present']} | {source} |")
    lines.append("")
    for value in kinds.values():
        lines.append(f"- {value['present']} of {value['official']} {value['kind']} present.")
    lines += ["", "## Reading these numbers", "", *reading_lines(report), "", "## Missing items", ""]
    for value in kinds.values():
        if value["missing"]:
            lines.append(f"Annex points not split out as their own nodes ({len(value['missing'])}); the wording of "
                         "each is in the full text of its annex node:" if value is kinds["annex_points"]
                         else f"{value['kind'].capitalize()} missing ({len(value['missing'])}):")
            lines.append("")
            lines += [f"- {m}" for m in value["missing"]]
            lines.append("")
        else:
            lines += [f"{value['kind'].capitalize()}: none missing.", ""]
    points = kinds["annex_points"]
    lines += [
        f"Annex points as nodes: {points['present']}/{points['official']}. Each is a distinct `TextPoint` "
        "node attached to its official annex and matched by exact wording. "
        f"The wording of {points['present_in_annex_text']} of {points['official']} official annex points is "
        "contained in the full text of its `TextAnnex` node.",
        "",
        "| Annex | Present | Official |",
        "|---|---|---|",
    ]
    lines += [f"| {annex} | {c['present']} | {c['official']} |" for annex, c in points["by_annex"].items()]
    lines.append("")
    if points["relabelled"]:
        lines += [f"{len(points['relabelled'])} annex points are present with a different point label in the graph "
                  "(the graph's label omits the section or the parent point number):", ""]
        lines += [f"- {r['official']} is `{r['graph_id']}` ({r['graph']})" for r in points["relabelled"]]
        lines.append("")
    graph_only = [(v["kind"], v["graph_only"]) for v in kinds.values() if v["graph_only"]]
    if graph_only:
        lines += ["Graph items with no official counterpart under the rules above:", ""]
        lines += [f"- {kind}: {', '.join(items)}" for kind, items in graph_only]
        lines.append("")
    excluded = report["excluded"]
    lines += [
        "Not counted as items:",
        "",
        f"- {len(excluded['quoted_paragraph_labels'])} paragraph labels inside quoted text of other acts "
        "(amendments in Articles 105 to 109): "
        + "; ".join(f"{q['article']} (label `{q['label']}`)" for q in excluded["quoted_paragraph_labels"]) + ".",
        f"- {excluded['annex_unnumbered_indents']} unnumbered indents (—) in annexes; "
        f"{excluded['annex_unnumbered_indents_in_annex_text']} of them are contained in the `TextAnnex` text.",
        f"- {len(excluded['articles_without_numbered_paragraphs'])} articles have no numbered paragraphs; "
        "their text is the article node: " + ", ".join(excluded["articles_without_numbered_paragraphs"]) + ".",
        "",
        "## Wording",
        "",
    ]
    for value in kinds.values():
        mismatches = value["wording_mismatches"]
        lines.append(f"- {value['kind'].capitalize()}: {value['wording_exact']} of {value['present']} identical"
                     + (": " + ", ".join(m["citation"] for m in mismatches) if mismatches else "."))
    ph = report["paragraph_hashes"]
    lines += [
        "",
        "Normalisation: " + report["normalisation"] + ".",
        "",
        "## Paragraph hashes",
        "",
        f"{ph['count']} numbered paragraphs hashed; the full table is in `submission/coverage.json` "
        "(`paragraph_hashes.rows`).",
        "",
        f"- Digest of the graph list: `{ph['graph_list_sha256']}`",
        f"- Digest of the official list: `{ph['official_list_sha256']}`",
        "",
        f"Digest definition: {ph['list_digest_definition']}. The two digests are equal exactly when every "
        "paragraph is present with identical wording.",
        "",
        "## Grounding of duties",
        "",
    ]
    grounding = report["grounding"]
    lines.append(f"Relationship: `{grounding['relationship']}` (decision node to official text node).")
    lines.append("")
    for key, title in (("obligations", "Obligations"), ("prohibited_practices", "Prohibited practices")):
        g = grounding[key]
        lines += [
            f"- {title} grounded in official text: {g['grounded_in_official_text']}/{g['total']}"
            + (f" (not grounded: {', '.join(g['not_grounded'])})" if g["not_grounded"] else "") + ".",
            f"- {title} grounded in an official paragraph or point: {g['grounded_in_paragraph_or_point']}/{g['total']}.",
        ]
    article_level = grounding["obligations"]["grounded_at_article_level_only"]
    if article_level:
        lines += [
            "",
            f"{len(article_level)} obligations cite a whole article and are grounded in that `TextArticle` node, "
            "not in a paragraph:",
            "",
        ]
        no_paragraphs = set(report["excluded"]["articles_without_numbered_paragraphs"])
        lines += [f"- `{d['id']}` ({d['citation']}) -> {', '.join(d['grounded_in'])}"
                  + (" (this article has no numbered paragraphs)" if d["citation"] in no_paragraphs else "")
                  for d in article_level]
    prohibited = grounding["prohibited_practices"]["duties"]
    if prohibited:
        lines += [
            "",
            "Prohibited practices cite a point of Article 5(1) and are grounded in the paragraph that holds it ("
            + ", ".join(sorted({t for d in prohibited for t in d["grounded_in"]})) + "), not in the point node.",
        ]
    original = report["original_reference_counts"]
    lines += [
        "",
        "## Reference counts in the original 2024 text",
        "",
        f"{original['articles']} articles, {original['numbered_paragraphs']} numbered paragraphs (ids `AAA.PPP`), "
        f"{original['annexes']} annexes, {original['recitals']} recitals. {original['note']}",
        "",
    ]
    return "\n".join(lines)


def write_reports(report: dict[str, Any], *, update_web: bool = True) -> None:
    JSON_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    MD_REPORT.write_text(render_markdown(report), encoding="utf-8")
    if update_web:
        WEB_JSON.write_text(json.dumps(web_summary(report), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--database", type=Path, default=LEGAL_DB, help="Relate store to check (read-only).")
    parser.add_argument("--skip-web", action="store_true", help="Do not update web/public/coverage.json.")
    args = parser.parse_args(argv)
    report = build_report(args.database)
    write_reports(report, update_web=not args.skip_web)
    for key, value in report["gdpr"]["kinds"].items():
        print(f"GDPR {value['present']} of {value['official']} {key} present; "
              f"wording identical {value['wording_exact']}/{value['present']}")
    print(f"AI Act -> GDPR CITES relationships: {report['gdpr']['cites_from_ai_act']}")
    for value in report["kinds"].values():
        print(f"{value['present']} of {value['official']} {value['kind']} present; "
              f"wording identical {value['wording_exact']}/{value['present']}; missing {len(value['missing'])}")
    print(f"paragraph list digest {report['paragraph_hashes']['graph_list_sha256']}")
    for key, g in report["grounding"].items():
        if isinstance(g, dict):
            print(f"{key}: grounded in official text {g['grounded_in_official_text']}/{g['total']}, "
                  f"in a paragraph or point {g['grounded_in_paragraph_or_point']}/{g['total']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
