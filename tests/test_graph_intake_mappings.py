"""Decision identifiers for user supplied codes must be resolved from the legal graph."""

import json
import re
from pathlib import Path

from actpath.graph_audit import graph_audit
from actpath.audit_types import AuditProfile

ROOT = Path(__file__).resolve().parents[1]


def _nodes() -> list[dict]:
    return json.loads((ROOT / "data" / "ai_act.json").read_text(encoding="utf-8"))["nodes"]


def test_decision_nodes_have_graph_intake_codes() -> None:
    nodes = _nodes()
    for label in ("AnnexIIIArea", "ProhibitedPractice", "ExceptionTask", "ExceptionCondition", "Role"):
        assert all(node.get("intake_code") for node in nodes if node.get("label") == label)

    area = next(node for node in nodes if node["id"] == "annex_iii_area_justice")
    assert area["intake_code"] == ["justice", "democratic_processes"]


def test_area_prohibition_exception_role_and_transparency_codes_resolve_in_cypher() -> None:
    area_result = graph_audit(AuditProfile(
        "Employment area", "AI used in recruitment", "Employment",
        annex_iii_areas=("employment",), role="deployer",
    ))
    assert {item["point_code"] for item in area_result["risks"]} == {"4(a)", "4(b)"}
    assert any(query["name"] == "resolve_role" for query in area_result["query_runs"])
    assert any(item.get("role_id") == "role_deployer" for item in area_result["obligations"])

    democracy = graph_audit(AuditProfile(
        "Election influence", "AI targets political messages", "Electoral influence",
        annex_iii_areas=("democratic_processes",),
    ))
    assert {item["point_code"] for item in democracy["risks"]} == {"8(a)", "8(b)"}

    prohibited = graph_audit(AuditProfile(
        "Emotion detection", "Infers student emotions", "School",
        possible_prohibited_practices=("emotion_workplace_or_school",),
    ))
    assert any(item["id"] == "prohibited_article5_f" for item in prohibited["prohibitions"])
    assert any(query["name"] == "resolve_prohibited_practices" for query in prohibited["query_runs"])

    exception = graph_audit(AuditProfile(
        "CV formatter", "Reformats files without scoring", "Prepare CV files",
        annex_iii_points=("4(a)",), exception_task_codes=("narrow_procedural",),
        exception_no_significant_risk=True, exception_no_material_influence=True,
        human_final_decision=True,
    ))
    assert exception["exception_applies"]
    assert not any(item["is_high_risk"] for item in exception["risks"])

    transparency = graph_audit(AuditProfile(
        "Chatbot", "Answers users directly", "Customer support", direct_human_interaction=True,
    ))
    assert any(item["obligation_id"] == "ai_interaction_notice" for item in transparency["transparency"])


def test_runtime_decision_code_has_no_python_legal_id_mappings() -> None:
    runtime_decision_files = (
        "graph_audit.py", "audit.py", "audit_types.py", "evidence.py", "presentation.py",
    )
    source = "\n".join(
        (ROOT / "actpath" / filename).read_text(encoding="utf-8")
        for filename in runtime_decision_files
    )
    outside_cypher = re.sub(r'(?s)""".*?"""', "", source)
    legal_id_patterns = (
        r"['\"]prohibited_article5_[a-z]+['\"]",
        r"['\"]prohibited_(?:nonconsensual_intimate_material|child_sexual_abuse_material)['\"]",
        r"['\"]exception_(?:no_significant_risk|no_material_influence|narrow_procedural|improve_human_work|pattern_detection|preparatory)['\"]",
        r"['\"]annex_iii_area_[a-z_]+['\"]",
        r"['\"]high_risk_annex_(?:i|iii)['\"]",
        r"['\"]date_annex_(?:i|iii)(?:_original)?['\"]",
    )
    assert not [match.group(0) for pattern in legal_id_patterns for match in re.finditer(pattern, outside_cypher)]
    for obsolete_mapping in ("PROHIBITION_IDS", "TASK_CODES", "AREA_CODES"):
        assert obsolete_mapping not in source
