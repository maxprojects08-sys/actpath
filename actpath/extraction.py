"""Consent-based extraction helpers; structured form input remains available offline."""

from __future__ import annotations

import json
import os
import re
from typing import Any


POINT_KEYWORDS = {
    "1(a)": ("remote biometric identification", "real-time facial identification", "identify a person from biometric data", "identify passers-by from live camera feeds", "live facial recognition", "face recognition", "facial recognition", "fingerprint identification"),
    "1(b)": ("biometric categorisation", "infer sensitive traits from biometric data", "categorise people by face", "categorize people by face"),
    "1(c)": ("emotion recognition", "emotion detection", "infer how people feel", "infer how children feel", "emotional state from their faces", "detects employees' emotional state", "read emotions from faces", "read people's emotions"),
    "2": ("critical infrastructure", "electricity grid", "water supply", "drinking-water network", "water network", "water network maintenance"),
    "3(a)": ("admission to school", "access to education", "student admission", "school admissions", "admit students", "admission decisions"),
    "3(b)": ("evaluate learning outcomes", "grade students", "steer learning", "grade students' written work", "measure what they have learned"),
    "3(c)": ("education level", "educational placement", "access to education", "place children into an appropriate education level", "school track"),
    "3(d)": ("monitor exams", "proctoring", "detect cheating during tests", "exam monitoring", "online invigilation", "flags pupils who may be cheating"),
    "4(a)": ("recruitment", "hiring", "job applicants", "candidate selection", "sorts cvs", "rank cvs", "job seekers on an interview shortlist", "open vacancies", "job candidates", "job candidate", "candidate gets an interview", "who gets an interview", "shortlist applicants", "screen applicants", "interview candidates", "recruit candidates", "hire applicants"),
    "4(b)": ("worker promotion", "termination", "allocate tasks to workers", "monitor worker performance", "assign tasks to staff", "recommend promotions", "move into a higher position", "assign shifts", "promote staff", "fire employees", "dismiss workers", "allocate work", "decide who gets promoted"),
    "5(a)": ("public benefits eligibility", "social assistance", "revoke benefits", "residents qualify for social assistance", "welfare entitlement", "healthcare eligibility", "health care eligibility", "public healthcare benefits"),
    "5(b)": ("creditworthiness", "credit score", "loan eligibility", "assess whether a person can repay a consumer loan", "lending model", "borrower repayment", "loan applicants", "scores loan applicants", "decides who gets credit", "who gets credit", "credit application", "mortgage applicants", "mortgage risk", "borrower score"),
    "5(c)": ("life insurance pricing", "health insurance risk", "insurance premium", "price of an individual's life insurance", "life cover pricing", "price insurance", "insurance pricing", "insurance applicants", "set insurance premiums"),
    "5(d)": ("emergency calls", "dispatch emergency services", "patient triage", "which ambulance should respond first"),
    "6(a)": ("victim risk assessment", "risk of becoming a crime victim", "risk of becoming a victim of crime"),
    "6(b)": ("polygraph", "lie detector"),
    "6(c)": ("reliability of evidence", "criminal investigation evidence"),
    "6(d)": ("predict reoffending", "offending risk assessment", "predict whether a convicted person may commit another offence", "repeat-offence prediction"),
    "6(e)": ("criminal investigation profiling", "profile people for law enforcement"),
    "7(a)": ("migration polygraph", "border lie detector"),
    "7(b)": ("migration risk", "irregular migration risk", "border security risk"),
    "7(c)": ("asylum application", "visa application assessment", "residence permit", "applications for refugee status", "permission to remain", "refugee application", "decide if a person can stay"),
    "7(d)": ("border biometric identification", "identify migrants biometrically", "biometric data to establish the identity of people arriving", "border fingerprint identification"),
    "8(a)": ("judicial research", "legal research for a court", "assist a judge", "helps judges research case law"),
    "8(b)": ("referendum", "voting behaviour", "electoral microtargeting", "microtargeting voters", "influence election choices", "target voters", "sway their ballot choices", "tailor political messages to individual voters", "political campaign messages"),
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
    "manipulation_or_deception": ("manipulate people into a decision they would not otherwise make", "deceptive interface designed to trick users", "exploit subconscious cues to change behaviour", "covertly manipulate customers"),
    "exploitation_of_vulnerability": ("exploit a person's age or disability", "exploit social or economic vulnerability", "target vulnerable people because of poverty", "take advantage of children to cause harm"),
    "social_scoring": ("social scoring", "social score", "rates citizens from their conduct in unrelated parts of daily life", "cross-context citizen scoring", "score people across contexts"),
    "untargeted_facial_scraping": ("scrape facial images", "untargeted facial scraping", "harvests faces from public web photos", "collect faces from public photos without targeting"),
    "emotion_workplace_or_school": ("emotion recognition at work", "emotion recognition in school", "school exam emotion recognition", "school uses ai emotion recognition", "infer how children feel while they sit their school exams", "detects employees' emotional state", "read emotions from workers", "read employees emotions", "read pupils emotions"),
    "real_time_remote_biometric": ("real-time remote biometric identification", "identify passers-by from live camera feeds", "identify people from live camera", "live facial recognition in public"),
    "sensitive_biometric_inference": ("infer a person's race from biometric data", "infer political opinions from face or voice", "infer sensitive traits from fingerprints", "categorise people by sensitive biometric traits"),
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
    provider_language = contains(("we build", "we built", "i built", "we made", "i made", "we develop", "i developed", "we provide", "we offer", "our model is", "our system is built", "my own automation", "my own ai", "i created the tool"))
    deployer_language = contains(("we deploy", "we use", "we are using", "i use", "i am using", "i bought", "we bought", "our bank deploys", "a bank deploys", "a school uses", "the school uses", "a campaign uses", "the authority uses", "an authority uses", "law-enforcement authority uses", "authority uses"))
    role = "provider" if provider_language and not deployer_language else "deployer" if deployer_language and not provider_language else None
    if role is None and contains(("our municipality uses", "the municipality uses", "our bank uses", "a municipality uses")):
        role = "deployer"
    if role is None and contains(("chatgpt", "copilot", "microsoft copilot")):
        role = "deployer"
    human_final_decision = (
        True if contains(("human makes the final decision", "a human makes the final decision", "human decision", "hr makes the final decision", "hr staff make the final decision", "a person makes the final decision"))
        else False if contains(("no human makes the final decision", "no human decision", "without human review", "fully automated decision"))
        else None
    )
    narrow_procedural = contains(("only checks whether", "only checks if", "checks whether the application file is complete", "checks application files for completeness", "checks that a form is complete", "only verifies that a file is complete"))
    facts: dict[str, Any] = {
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
        "direct_human_interaction": contains(("chatbot", "chat bot", "bot on our website", "customer-service bot", "virtual assistant", "talks to users", "conversational", "visitors chat with it", "answers users", "answers customer questions", "answers customers", "customer support chat")),
        "generates_synthetic_content": contains(("generate text", "generates text", "generated text", "generates replies", "drafts responses", "drafts a news bulletin", "drafts answers", "write marketing emails", "writes marketing emails", "use chatgpt to write", "generative", "synthetic audio", "synthetic video", "synthetic footage", "synthetic image", "synthetic text", "generate image", "generates images", "creates images", "generates video", "creates video", "generates voice", "creates voice", "deepfake", "realistic fake video", "fake video")),
        "emotion_recognition": contains(("emotion recognition", "emotion detection")),
        "biometric_categorisation": contains(("biometric categorisation", "biometric categorization")),
        "public_interest_text": contains(("public interest", "public news", "inform the public")),
        "uses_gpai_model": contains(("gpt", "llama", "foundation model", "general-purpose model", "general purpose model", "general purpose ai model", "chatgpt", "copilot")),
        "provides_gpai_model": contains(("we provide a general-purpose model", "we provide a general-purpose ai model", "we provide a gpai model", "our model is a general-purpose model", "we develop and sell a general purpose foundation model", "we develop a foundation model")),
        "uses_third_party_gpai_model": contains(("third-party gpai", "third party gpai", "third-party gpt", "third party gpt", "third-party general-purpose model", "third party general-purpose model", "third-party llama model", "third-party general purpose ai model")),
        "deployer_is_employer": contains(("at work", "at the workplace", "employee", "worker", "our hr team", "staff")),
        "used_at_workplace": contains(("at work", "at the workplace", "employee", "worker", "our hr team", "staff")),
        "review_note": "These are local keyword suggestions only. Review every field; missing matches do not establish that a legal duty is absent.",
    }
    facts["fact_confidence"] = {
        "role": 0.9 if role else 0.0,
        "annex_iii_points": {point: 0.9 for point in points},
        "possible_prohibited_practices": {practice: 0.95 for practice in prohibitions},
        "direct_human_interaction": 0.9 if facts["direct_human_interaction"] else 0.0,
        "generates_synthetic_content": 0.85 if facts["generates_synthetic_content"] else 0.0,
        "uses_third_party_gpai_model": 0.9 if facts["uses_third_party_gpai_model"] else 0.0,
        "human_final_decision": 0.9 if human_final_decision is not None else 0.0,
    }
    reason_terms = {
        "role": ("i built", "we built", "i use", "we use", "chatgpt", "copilot", "we provide"),
        "direct_human_interaction": ("bot on our website", "chatbot", "answers customer questions", "virtual assistant"),
        "generates_synthetic_content": ("write marketing emails", "synthetic video", "generated text", "deepfake"),
    }
    facts["fact_reasons"] = {
        key: f"Matched phrase: {matched}"
        for key, terms in reason_terms.items()
        if (matched := next((term for term in terms if term in text), None)) is not None
    }
    point_reasons = {
        point: f"Matched phrase: {next(term for term in terms if term in text)}"
        for point, terms in POINT_KEYWORDS.items()
        if point in points and any(term in text for term in terms)
    }
    for point, reason in point_reasons.items():
        facts["fact_reasons"][f"Annex III {point}"] = reason
    for practice in prohibitions:
        matched = next((term for term in PROHIBITION_KEYWORDS[practice] if term in text), practice)
        facts["fact_reasons"][f"Article 5: {practice}"] = f"Matched phrase: {matched}"
    facts["open_questions"] = []
    return facts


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
