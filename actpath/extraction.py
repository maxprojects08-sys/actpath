"""Consent-based extraction helpers; structured form input remains available offline."""

from __future__ import annotations

import json
import os
import re
from typing import Any


POINT_KEYWORDS = {
    "1(a)": ("remote biometric identification", "real-time facial identification", "identify a person from biometric data"),
    "1(b)": ("biometric categorisation", "infer sensitive traits from biometric data"),
    "1(c)": ("emotion recognition", "emotion detection"),
    "2": ("critical infrastructure", "electricity grid", "water supply"),
    "3(a)": ("admission to school", "access to education", "student admission"),
    "3(b)": ("evaluate learning outcomes", "grade students", "steer learning"),
    "3(c)": ("education level", "educational placement", "access to education"),
    "3(d)": ("monitor exams", "proctoring", "detect cheating during tests"),
    "4(a)": ("recruitment", "hiring", "job applicants", "candidate selection"),
    "4(b)": ("worker promotion", "termination", "allocate tasks to workers", "monitor worker performance"),
    "5(a)": ("public benefits eligibility", "social assistance", "revoke benefits"),
    "5(b)": ("creditworthiness", "credit score", "loan eligibility"),
    "5(c)": ("life insurance pricing", "health insurance risk", "insurance premium"),
    "5(d)": ("emergency calls", "dispatch emergency services", "patient triage"),
    "6(a)": ("victim risk assessment", "risk of becoming a crime victim"),
    "6(b)": ("polygraph", "lie detector"),
    "6(c)": ("reliability of evidence", "criminal investigation evidence"),
    "6(d)": ("predict reoffending", "offending risk assessment"),
    "6(e)": ("criminal investigation profiling", "profile people for law enforcement"),
    "7(a)": ("migration polygraph", "border lie detector"),
    "7(b)": ("migration risk", "irregular migration risk", "border security risk"),
    "7(c)": ("asylum application", "visa application assessment", "residence permit"),
    "7(d)": ("border biometric identification", "identify migrants biometrically"),
    "8(a)": ("judicial research", "legal research for a court", "assist a judge"),
    "8(b)": ("referendum", "voting behaviour", "electoral microtargeting", "microtargeting voters", "influence election choices", "target voters"),
}


def _configured_openai_key() -> str | None:
    """Read an optional key from the process environment or Streamlit secrets."""
    key = os.getenv("OPENAI_API_KEY")
    if key:
        return key
    try:
        import streamlit as st
        return st.secrets.get("OPENAI_API_KEY")
    except Exception:
        return None


def openai_key_available() -> bool:
    """Return only whether a key is configured; never expose or store its value."""
    return bool(_configured_openai_key())

PROHIBITION_KEYWORDS = {
    "social_scoring": ("social scoring", "social score"),
    "untargeted_facial_scraping": ("scrape facial images", "untargeted facial scraping"),
    "emotion_workplace_or_school": ("emotion recognition at work", "emotion recognition in school", "school exam emotion recognition", "school uses ai emotion recognition"),
    "real_time_remote_biometric": ("real-time remote biometric identification",),
    "predictive_crime_risk": ("predict crime risk from profiling",),
    "nonconsensual_intimate_material": ("non-consensual intimate", "without consent intimate material"),
    "child_sexual_abuse_material_generation": ("generate child sexual abuse material", "generate csam"),
}


def suggest_from_description(description: str) -> dict[str, Any]:
    """Suggest form values from local keywords; never classify from text alone."""
    text = re.sub(r"\s+", " ", description.casefold()).strip()

    def contains(terms: tuple[str, ...]) -> bool:
        return any(term in text for term in terms)

    points = [point for point, terms in POINT_KEYWORDS.items() if contains(terms)]
    prohibitions = [code for code, terms in PROHIBITION_KEYWORDS.items() if contains(terms)]
    provider_language = contains(("we build", "we built", "we develop", "we provide", "we offer", "our model is", "our system is built"))
    deployer_language = contains(("we deploy", "we use", "we are using", "our bank deploys", "a bank deploys", "a school uses", "the school uses", "a campaign uses", "the authority uses", "an authority uses", "law-enforcement authority uses", "authority uses"))
    role = "provider" if provider_language and not deployer_language else "deployer" if deployer_language and not provider_language else None
    human_final_decision = (
        True if contains(("human makes the final decision", "a human makes the final decision", "human decision", "hr makes the final decision", "hr staff make the final decision", "a person makes the final decision"))
        else False if contains(("no human makes the final decision", "no human decision", "without human review", "fully automated decision"))
        else None
    )
    narrow_procedural = contains(("only checks whether", "only checks if", "checks whether the application file is complete", "checks application files for completeness", "checks that a form is complete", "only verifies that a file is complete"))
    return {
        "annex_iii_points": points,
        "role": role,
        "role_unclear": role is None,
        "human_final_decision": human_final_decision,
        "exception_task_codes": ["narrow_procedural"] if narrow_procedural else [],
        "exception_no_significant_risk": narrow_procedural and human_final_decision is True,
        "exception_no_material_influence": narrow_procedural and human_final_decision is True,
        "profiles_natural_persons": contains(("profiles natural persons", "profiles people", "profiles applicants", "profiling people")),
        "annex_i_product": contains(("safety component", "medical device", "toy safety", "vehicle type approval")),
        "possible_prohibited_practices": prohibitions,
        "direct_human_interaction": contains(("chatbot", "chat bot", "virtual assistant", "talks to users", "conversational")),
        "generates_synthetic_content": contains(("generate text", "generates text", "generated text", "generates replies", "drafts responses", "generative", "synthetic audio", "synthetic video", "synthetic image", "synthetic text", "generate image", "deepfake")),
        "emotion_recognition": contains(("emotion recognition", "emotion detection")),
        "biometric_categorisation": contains(("biometric categorisation", "biometric categorization")),
        "public_interest_text": contains(("public interest", "public news", "inform the public")),
        "uses_gpai_model": contains(("gpt", "llama", "foundation model", "general-purpose model", "general purpose model")),
        "provides_gpai_model": contains(("we provide a general-purpose model", "we provide a general-purpose ai model", "we provide a gpai model", "our model is a general-purpose model")),
        "uses_third_party_gpai_model": contains(("third-party gpai", "third party gpai", "third-party gpt", "third party gpt", "third-party general-purpose model", "third party general-purpose model")),
        "deployer_is_employer": contains(("at work", "at the workplace", "employee", "worker")),
        "used_at_workplace": contains(("at work", "at the workplace", "employee", "worker")),
        "review_note": "These are local keyword suggestions only. Review every field; missing matches do not establish that a legal duty is absent.",
    }


def extract_with_optional_llm(description: str, *, user_opted_in: bool, client: Any = None) -> dict[str, Any]:
    """Use OpenAI Responses to suggest structured fields only after explicit opt-in."""
    if not user_opted_in:
        raise PermissionError("LLM extraction requires an explicit user opt-in.")
    api_key = _configured_openai_key()
    if not api_key:
        raise RuntimeError("Set OPENAI_API_KEY to enable optional LLM extraction.")
    if client is None:
        try:
            from openai import OpenAI
        except ImportError as error:
            raise RuntimeError("Install the optional dependency with `pip install -r requirements-llm.txt`.") from error
        client = OpenAI(api_key=api_key)

    schema = {
        "type": "object",
        "properties": {
            "annex_iii_points": {"type": "array", "items": {"type": "string", "enum": list(POINT_KEYWORDS)}},
            "annex_i_product": {"type": "boolean"},
            "possible_prohibited_practices": {"type": "array", "items": {"type": "string", "enum": list(PROHIBITION_KEYWORDS)}},
            "direct_human_interaction": {"type": "boolean"},
            "generates_synthetic_content": {"type": "boolean"},
            "emotion_recognition": {"type": "boolean"},
            "biometric_categorisation": {"type": "boolean"},
            "public_interest_text": {"type": "boolean"},
            "uses_gpai_model": {"type": "boolean"},
            "provides_gpai_model": {"type": "boolean"},
            "uses_third_party_gpai_model": {"type": "boolean"},
        },
        "required": [
            "annex_iii_points", "annex_i_product", "possible_prohibited_practices",
            "direct_human_interaction", "generates_synthetic_content", "emotion_recognition",
            "biometric_categorisation", "public_interest_text", "uses_gpai_model", "provides_gpai_model",
            "uses_third_party_gpai_model",
        ],
        "additionalProperties": False,
    }
    response = client.responses.create(
        model=os.getenv("ACTPATH_LLM_MODEL", "gpt-6.2-sol"),
        instructions=(
            "Extract only factual screening suggestions from the supplied description. "
            "Do not determine legal compliance. Use only enum values in the schema. "
            "When uncertain, leave arrays empty and booleans false."
        ),
        input=description,
        text={"format": {"type": "json_schema", "name": "actpath_intake", "strict": True, "schema": schema}},
        store=False,
    )
    return json.loads(response.output_text)
