"""Compact classification endpoint for the Atlassian Forge app (Jira, Confluence, Rovo and MCP).

`POST /api/forge/classify` runs the same intake and graph-backed screen as the web app in one call and
returns a short answer that fits in a Jira panel or a Rovo agent's context: verdict, the duties for the
role, their dates and the exact article with a EUR-Lex link. When a decisive fact is missing it returns
the question to ask instead of guessing, with answer options whose `facts` can be sent back as `answers`.

Nothing sent here is stored: arbitrary profiles never enter the demo cache.
"""

from __future__ import annotations

import copy
from datetime import date
import re
from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, field_validator

from actpath.api_models import AuditProfilePayload
from actpath.intake import apply_intent_matcher, needs_one_more_fact, suggest_analysis_facts

router = APIRouter()

# Same threshold as the web wizard (web/components/Wizard.tsx, SURE): below it a fact read from text is asked, not assumed.
SURE = 0.8
MAX_DUTIES = 12
DISCLAIMER = "Legal information, not legal advice. Check the cited articles before relying on this result."
WEB_APP_URL = "https://actpath-eu.vercel.app/"

# Facts a caller may set directly. Everything else in the profile is read from the description.
ANSWERABLE_FACTS = (
    "annex_i_product", "annex_i_non_safety_only_use", "annex_i_failure_endangers_safety",
    "annex_i_conformity_assessment_only_non_safety_risks", "possible_prohibited_practices",
    "direct_human_interaction", "generates_synthetic_content", "emotion_recognition", "biometric_categorisation",
    "public_interest_text", "uses_gpai_model", "provides_gpai_model", "uses_third_party_gpai_model",
    "gpai_systemic_risk", "exception_no_significant_risk", "exception_no_material_influence", "exception_task_codes",
    "profiles_natural_persons", "deployer_is_public_body", "deployer_is_employer", "used_at_workplace",
    "deployer_provides_public_services", "affected_person_explanation_trigger", "human_final_decision",
)
PROFILE_FACTS = ("annex_iii_areas",) + ANSWERABLE_FACTS

ROLE_OPTIONS = [
    {"value": "provider", "label": "We build it or sell it", "facts": {"role": "provider"}},
    {"value": "deployer", "label": "We use an AI built by someone else", "facts": {"role": "deployer"}},
    {"value": "gpai_provider", "label": "We provide the general-purpose AI model itself",
     "facts": {"role": "provider", "provides_gpai_model": True}},
]
YES_NO = [
    {"value": "yes", "label": "Yes", "facts": {"human_final_decision": True}},
    {"value": "no", "label": "No", "facts": {"human_final_decision": False}},
]


class ForgeClassifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field(min_length=1, max_length=10_000)
    title: str | None = Field(default=None, max_length=255)
    role: Literal["provider", "deployer"] | None = None
    annex_iii_points: list[str] | None = Field(default=None, max_length=10)
    answers: dict[str, Any] = Field(default_factory=dict, max_length=40)
    as_of: date | None = None

    @field_validator("answers")
    @classmethod
    def small_answers(cls, value: dict[str, Any]) -> dict[str, Any]:
        """Answers are booleans, short codes or short lists of codes; anything bigger is not a fact."""
        for key, item in value.items():
            if isinstance(item, str) and len(item) > 200:
                raise ValueError(f"Answer '{key}' is too long.")
            if isinstance(item, list) and (len(item) > 20 or any(not isinstance(x, str) or len(x) > 60 for x in item)):
                raise ValueError(f"Answer '{key}' must be a short list of codes.")
            if isinstance(item, dict):
                raise ValueError(f"Answer '{key}' must not be an object.")
        return value


def _sure(facts: dict[str, Any], key: str) -> bool:
    return float((facts.get("fact_confidence") or {}).get(key, 1.0) or 0.0) >= SURE


def _understood(facts: dict[str, Any]) -> list[dict[str, str]]:
    """What was read from the text, each with the user's own phrase that led to it."""
    out: list[dict[str, str]] = []
    for key, reason in (facts.get("fact_reasons") or {}).items():
        phrase = str(reason).removeprefix("Matched phrase: ").strip()
        if key.startswith("topic:"):
            topic = next((t for t in facts.get("topics") or [] if t.get("id") == key[6:]), None)
            label = str(topic["label"]) if topic else key[6:].replace("_", " ")
        elif key == "role":
            label = {"provider": "You build or provide the AI", "deployer": "You use an AI built by someone else"}.get(
                str(facts.get("role")), "Role")
        else:
            label = key.replace("_", " ")
        out.append({"fact": label, "phrase": phrase})
    return out[:8]


def _candidate_uses(facts: dict[str, Any]) -> list[dict[str, Any]]:
    """Annex III uses the intent matcher considered, for the caller to confirm when none was certain."""
    out = []
    for choice in (facts.get("intent_match") or {}).get("choices") or []:
        category = str(choice.get("category", ""))
        if category.startswith("annex_iii:"):
            out.append({"point_code": category.removeprefix("annex_iii:"), "label": str(choice.get("label", "")),
                        "confidence": round(float(choice.get("confidence") or 0.0), 3)})
    return out[:3]


def _question(missing: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    options: list[dict[str, Any]]
    if missing["id"] == "role":
        options = ROLE_OPTIONS
    elif missing["id"] == "human_final_decision":
        options = YES_NO
    elif missing["id"] == "annex_iii_area":
        options = [{"value": c["point_code"], "label": c["label"], "facts": {"annex_iii_points": [c["point_code"]]}}
                   for c in _candidate_uses(facts)]
        options.append({"value": "none", "label": "None of these", "facts": {"annex_iii_points": []}})
    else:
        options = []
    return {"id": missing["id"], "question": missing["question"], "options": options}


def build_profile(request: ForgeClassifyRequest, facts: dict[str, Any],
                  rule_points: set[str] | None = None) -> tuple[AuditProfilePayload, dict[str, Any]]:
    """Turn intake facts plus the caller's answers into a screening profile, as the web wizard does."""
    answers = dict(request.answers)
    unknown = sorted(set(answers) - set(ANSWERABLE_FACTS) - {"role", "annex_iii_points"})
    if unknown:
        raise ValueError(f"Unknown answer keys: {', '.join(unknown)}.")
    role = request.role or answers.pop("role", None)
    if role is None and facts.get("role") and not facts.get("role_unclear") and _sure(facts, "role"):
        role = facts["role"]
    if role not in (None, "provider", "deployer"):
        raise ValueError("role must be 'provider' or 'deployer'.")
    points = request.annex_iii_points if request.annex_iii_points is not None else answers.pop("annex_iii_points", None)
    answers.pop("annex_iii_points", None)
    area_unclear = False
    if points is None:
        confidence = (facts.get("fact_confidence") or {}).get("annex_iii_points") or {}
        points = [str(c) for c in facts.get("annex_iii_points") or [] if float(confidence.get(c, 1.0)) >= SURE]
        if rule_points is not None:
            # A use suggested only by the similarity matcher (no keyword in the text) is asked, never assumed:
            # "read supplier invoices" must not become credit scoring because the sentences look alike.
            guessed = [code for code in points if code not in rule_points]
            points = [code for code in points if code in rule_points]
            area_unclear = bool(guessed) and not points
    values: dict[str, Any] = {key: facts[key] for key in PROFILE_FACTS if key in facts}
    values.update(answers)
    # Same rule as the intake (actpath/extraction.py): a narrow Article 6(3) task with a person making the final
    # decision meets both exception conditions, unless the caller answered them separately.
    if values.get("exception_task_codes") and values.get("human_final_decision") is True:
        for key in ("exception_no_significant_risk", "exception_no_material_influence"):
            if key not in answers:
                values[key] = True
    title = (request.title or request.description.strip().split("\n")[0].split(".")[0])[:80] or "AI system"
    payload = AuditProfilePayload.model_validate({
        **values,
        "system_name": title,
        "system_description": request.description.strip(),
        "intended_purpose": request.description.strip(),
        "annex_iii_points": list(points),
        "role": role,
        "role_unclear": role is None,
        "area_unclear": area_unclear,
    })
    screen_facts = {
        "role": payload.role,
        "role_unclear": payload.role is None,
        "annex_iii_points": payload.annex_iii_points,
        "exception_task_codes": payload.exception_task_codes,
        "human_final_decision": payload.human_final_decision,
        "human_decision_unclear": bool(payload.exception_task_codes and payload.human_final_decision is None),
        "area_unclear": payload.area_unclear,
    }
    return payload, screen_facts


# Provisions that decide the risk tier (prohibitions, high-risk classification, transparency, GPAI): listed first,
# so the short list a panel or an agent shows still names the reason for the verdict.
_DECISIVE = re.compile(r"\b(?:Annex\s+I{1,3}\b|Articles?\s+(?:5|6|50|51|52|53|55)\b)")


def decisive_first(legal_basis: list[str]) -> list[str]:
    return sorted(legal_basis, key=lambda entry: 0 if _DECISIVE.search(str(entry)) else 1)


def compact(screen: dict[str, Any], payload: AuditProfilePayload, facts: dict[str, Any],
            point_titles: dict[str, dict[str, str]]) -> dict[str, Any]:
    verdict = screen.get("verdict")
    duties = screen.get("duties") or []
    citations: dict[str, str | None] = {}
    for duty in duties:
        citations.setdefault(str(duty["article"]), duty.get("eurlex_url"))
    upcoming = [g for g in screen.get("duties_by_deadline") or [] if g.get("status") == "upcoming"]
    verified = [d for d in duties if d.get("verified")]
    provenance = screen.get("provenance") or {}
    return {
        "status": "classified",
        "system": {
            "title": payload.system_name,
            "role": payload.role,
            "annex_iii_points": [{"point_code": code, **point_titles.get(code, {})} for code in payload.annex_iii_points],
            "understood": _understood(facts),
        },
        "question": None,
        "verdict": {
            "label": verdict["label"],
            "plain_label": verdict["plain_label"],
            "why": verdict["why"],
            "legal_basis": decisive_first(verdict.get("legal_basis") or [])[:8],
            "verified": bool(verdict.get("verified")),
        } if verdict else None,
        "duties": [{
            "id": d["id"], "title": d["plain_title"], "summary": d["plain_summary"], "article": d["article"],
            "eurlex_url": d.get("eurlex_url"), "applies_from": d.get("applies_from"),
            "in_force": bool(d.get("in_force_on_as_of")), "verified": bool(d.get("verified")),
        } for d in duties[:MAX_DUTIES]],
        "duty_count": len(duties),
        # Every duty id, also those cut from "duties", so the what-if tool can diff complete sets.
        "duty_ids": [str(d["id"]) for d in duties],
        "next_deadline": {
            "date": upcoming[0]["date"], "days": upcoming[0]["countdown_days"],
            "duty_count": len(upcoming[0]["duty_ids"]),
        } if upcoming else None,
        "omnibus_changes": len(screen.get("omnibus_changes") or []),
        "candidate_uses": [] if payload.annex_iii_points else _candidate_uses(facts),
        "citations": [{"article": a, "eurlex_url": u} for a, u in list(citations.items())[:12]],
        "provenance": {
            "graph_version": (screen.get("meta") or {}).get("graph_version"),
            "store_sha256": provenance.get("store_sha256"),
            "as_of": (screen.get("meta") or {}).get("as_of_date"),
            "cypher_queries": screen.get("cypher_queries"),
            "verified_claims": len(verified) + int(bool(verdict and verdict.get("verified"))),
            "total_claims": len(duties) + int(bool(verdict)),
        },
        "disclaimer": DISCLAIMER,
        "web_app_url": WEB_APP_URL,
    }


@router.post("/api/forge/classify")
def forge_classify(request: ForgeClassifyRequest) -> dict[str, Any]:
    # Imported lazily to avoid a circular import with api.index, which includes this router.
    from api.index import _screen_payload, legal_graph_snapshot
    from actpath.db import read_connection

    database, _ = legal_graph_snapshot()
    text = "\n".join(part for part in (request.title, request.description) if part)
    rule_facts = suggest_analysis_facts(text, database)
    rule_points = {str(code) for code in rule_facts.get("annex_iii_points") or []}
    facts = apply_intent_matcher(copy.deepcopy(rule_facts), text)
    payload, screen_facts = build_profile(request, facts, rule_points)

    missing = needs_one_more_fact(screen_facts)
    if missing is not None:
        return {
            "status": "needs_input",
            "system": {"title": payload.system_name, "role": payload.role,
                       "annex_iii_points": [{"point_code": c} for c in payload.annex_iii_points],
                       "understood": _understood(facts)},
            "question": _question(missing, facts),
            "verdict": None, "duties": [], "duty_count": 0, "duty_ids": [], "next_deadline": None, "omnibus_changes": 0,
            "candidate_uses": _candidate_uses(facts), "citations": [], "provenance": None,
            "disclaimer": DISCLAIMER, "web_app_url": WEB_APP_URL,
        }

    screen = _screen_payload(payload, screen_facts, request.as_of).model_dump(mode="json")
    point_titles: dict[str, dict[str, str]] = {}
    if payload.annex_iii_points:
        with read_connection(database) as connection:
            rows = connection.execute(
                "MATCH (p:AnnexIIIPoint)-[:PART_OF]->(a:AnnexIIIArea) WHERE p.point_code IN $codes "
                "RETURN p.point_code AS code, p.title AS title, a.title AS area",
                {"codes": list(payload.annex_iii_points)},
            ).fetchall()
        for row in rows:
            item = dict(row)
            point_titles[str(item["code"])] = {"title": str(item["title"]), "area": str(item["area"] or "")}
    return compact(screen, payload, facts, point_titles)
