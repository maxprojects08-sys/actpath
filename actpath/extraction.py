"""Consent-based extraction helpers; structured form input remains available offline."""

from __future__ import annotations

import json
import os
import re
from typing import Any


AREA_KEYWORDS = {
    "biometrics": ("biometric", "face recognition", "facial recognition"),
    "critical_infrastructure": ("critical infrastructure", "energy grid", "water supply"),
    "education": ("education", "school", "university", "exam scoring"),
    "employment": ("employment", "recruitment", "hiring", "job applicant", "worker"),
    "essential_services": ("essential service", "creditworthiness", "credit score", "insurance eligibility"),
    "law_enforcement": ("law enforcement", "police", "crime prediction"),
    "migration": ("migration", "asylum", "border control"),
    "justice": ("judge", "court", "judicial", "legal research for a court"),
    "democratic_processes": ("election", "voting", "political campaign"),
}

PROHIBITION_KEYWORDS = {
    "social_scoring": ("social scoring", "social score"),
    "untargeted_facial_scraping": ("scrape facial images", "untargeted facial scraping"),
    "emotion_workplace_or_school": ("emotion recognition at work", "emotion recognition in school"),
    "real_time_remote_biometric": ("real-time remote biometric identification",),
    "predictive_crime_risk": ("predict crime risk from profiling",),
    "nonconsensual_intimate_material": ("non-consensual intimate", "without consent intimate material"),
    "child_sexual_abuse_material_generation": ("generate child sexual abuse material", "generate csam"),
}


def suggest_from_description(description: str) -> dict[str, Any]:
    """Suggest form values from local keywords; never classify from text alone."""
    text = re.sub(r"\s+", " ", description.casefold()).strip()
    contains = lambda terms: any(term in text for term in terms)
    areas = [area for area, terms in AREA_KEYWORDS.items() if contains(terms)]
    prohibitions = [code for code, terms in PROHIBITION_KEYWORDS.items() if contains(terms)]
    return {
        "annex_iii_areas": areas,
        "annex_i_product": contains(("safety component", "medical device", "toy safety", "vehicle type approval")),
        "possible_prohibited_practices": prohibitions,
        "direct_human_interaction": contains(("chatbot", "chat bot", "virtual assistant", "talks to users", "conversational")),
        "generates_synthetic_content": contains(("generate text", "generates text", "generated text", "generative", "synthetic audio", "generate image", "deepfake")),
        "emotion_recognition": contains(("emotion recognition", "emotion detection")),
        "biometric_categorisation": contains(("biometric categorisation", "biometric categorization")),
        "public_interest_text": contains(("public interest", "public news", "inform the public")),
        "uses_gpai_model": contains(("gpt", "llama", "foundation model", "general-purpose model", "general purpose model")),
        "review_note": "These are local keyword suggestions only. Review every field; missing matches do not establish that a legal duty is absent.",
    }


def extract_with_optional_llm(description: str, *, user_opted_in: bool, client: Any = None) -> dict[str, Any]:
    """Use OpenAI Responses to suggest structured fields only after explicit opt-in."""
    if not user_opted_in:
        raise PermissionError("LLM extraction requires an explicit user opt-in.")
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("Set OPENAI_API_KEY to enable optional LLM extraction.")
    if client is None:
        try:
            from openai import OpenAI
        except ImportError as error:
            raise RuntimeError("Install the optional dependency with `pip install -r requirements-llm.txt`.") from error
        client = OpenAI()

    schema = {
        "type": "object",
        "properties": {
            "annex_iii_areas": {"type": "array", "items": {"type": "string", "enum": list(AREA_KEYWORDS)}},
            "annex_i_product": {"type": "boolean"},
            "possible_prohibited_practices": {"type": "array", "items": {"type": "string", "enum": list(PROHIBITION_KEYWORDS)}},
            "direct_human_interaction": {"type": "boolean"},
            "generates_synthetic_content": {"type": "boolean"},
            "emotion_recognition": {"type": "boolean"},
            "biometric_categorisation": {"type": "boolean"},
            "public_interest_text": {"type": "boolean"},
            "uses_gpai_model": {"type": "boolean"},
        },
        "required": [
            "annex_iii_areas", "annex_i_product", "possible_prohibited_practices",
            "direct_human_interaction", "generates_synthetic_content", "emotion_recognition",
            "biometric_categorisation", "public_interest_text", "uses_gpai_model",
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
