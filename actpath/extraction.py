"""Consent-based extraction helpers; structured form input remains available offline."""

from __future__ import annotations

import json
import os
import re
from typing import Any


POINT_KEYWORDS = {
    "1(a)": ("remote biometric identification", "real-time facial identification", "identify a person from biometric data", "identify passers-by from live camera feeds", "live facial recognition", "face recognition", "facial recognition", "recognise faces", "recognize faces", "match faces against", "identify people by face", "recognise shoplifters", "recognize shoplifters", "shoplifting watchlist", "store cameras identify faces", "fingerprint identification"),
    "1(b)": ("biometric categorisation", "infer sensitive traits from biometric data", "categorise people by face", "categorize people by face"),
    "1(c)": ("emotion recognition", "emotion detection", "infer how people feel", "infer how children feel", "emotional state from their faces", "detects employees' emotional state", "read emotions from faces", "read people's emotions", "detect students' emotions", "detects students' emotions", "student mood", "pupil mood", "classroom webcam", "webcam detects emotions", "camera estimates feelings", "facial movements to infer feelings"),
    "2": ("critical infrastructure", "electricity grid", "water supply", "drinking-water network", "water network", "water network maintenance"),
    "3(a)": ("admission to school", "access to education", "student admission", "school admissions", "admit students", "admission decisions"),
    "3(b)": ("evaluate learning outcomes", "grade students", "steer learning", "grade students' written work", "measure what they have learned"),
    "3(c)": ("education level", "educational placement", "access to education", "place children into an appropriate education level", "school track"),
    "3(d)": ("monitor exams", "proctoring", "detect cheating during tests", "exam monitoring", "online invigilation", "flags pupils who may be cheating"),
    "4(a)": ("recruitment", "hiring", "job applicants", "candidate selection", "sorts cvs", "rank cvs", "screens cvs", "screen cv", "screens resumes", "screen résumés", "rank applicants", "ranks applicants", "rank candidates", "rank jobseekers", "candidate ranking", "candidate suitability", "shortlists candidates", "shortlist candidates", "résumé screening", "resume screening", "job application ranking", "job seekers on an interview shortlist", "open vacancies", "job candidates", "job candidate", "candidate gets an interview", "who gets an interview", "shortlist applicants", "screen applicants", "interview candidates", "recruit candidates", "hire applicants"),
    "4(b)": ("worker promotion", "termination", "allocate tasks to workers", "monitor worker performance", "assign tasks to staff", "recommend promotions", "move into a higher position", "assign shifts", "promote staff", "fire employees", "dismiss workers", "allocate work", "decide who gets promoted", "rates employees", "rate employees", "employee performance scores", "scores workers", "suggests who to fire", "decide who to fire", "decides who to fire", "decide who to dismiss", "recommend dismissal", "terminate low performers", "lay off employees", "employee layoffs", "assign staff tasks"),
    "5(a)": ("public benefits eligibility", "social assistance", "revoke benefits", "residents qualify for social assistance", "welfare entitlement", "healthcare eligibility", "health care eligibility", "public healthcare benefits", "social benefits", "social benefit eligibility", "welfare benefits", "welfare payments", "public assistance entitlement", "benefits office", "family assistance entitlement", "housing support applicants"),
    "5(b)": ("creditworthiness", "credit score", "loan eligibility", "assess whether a person can repay a consumer loan", "lending model", "borrower repayment", "loan applicants", "scores loan applicants", "decides who gets credit", "who gets credit", "credit application", "mortgage applicants", "mortgage risk", "borrower score", "mortgage", "home loan", "home-loan", "home loan applicants", "mortgage eligibility", "mortgage application", "approve a mortgage", "gets a mortgage", "who gets a mortgage", "borrower for a home loan"),
    "5(c)": ("life insurance pricing", "health insurance risk", "insurance premium", "price of an individual's life insurance", "life cover pricing", "price insurance", "insurance pricing", "insurance applicants", "set insurance premiums"),
    "5(d)": ("emergency calls", "dispatch emergency services", "patient triage", "which ambulance should respond first", "emergency department triage", "emergency room triage", "triage patients", "triage incoming patients", "emergency department patients", "emergency room patients", "patients are seen first", "patients seen first", "prioritise emergency patients", "prioritize emergency patients", "hospital triage", "er triage"),
    "6(a)": ("victim risk assessment", "risk of becoming a crime victim", "risk of becoming a victim of crime"),
    "6(b)": ("polygraph", "lie detector"),
    "6(c)": ("reliability of evidence", "criminal investigation evidence"),
    "6(d)": ("predict reoffending", "offending risk assessment", "predict whether a convicted person may commit another offence", "repeat-offence prediction", "individual reoffending risk", "a named person's chance of committing another offense", "a person's probability of offending again", "risk that an individual will commit another crime"),
    "6(e)": ("criminal investigation profiling", "profile people for law enforcement"),
    "7(a)": ("migration polygraph", "border lie detector"),
    "7(b)": ("migration risk", "irregular migration risk", "border security risk"),
    "7(c)": ("asylum application", "visa application assessment", "residence permit", "applications for refugee status", "permission to remain", "refugee application", "decide if a person can stay"),
    "7(d)": ("border biometric identification", "identify migrants biometrically", "biometric data to establish the identity of people arriving", "border fingerprint identification"),
    "8(a)": ("judicial research", "legal research for a court", "assist a judge", "helps judges research case law"),
    "8(b)": ("referendum", "voting behaviour", "electoral microtargeting", "microtargeting voters", "influence election choices", "target voters", "sway their ballot choices", "tailor political messages to individual voters", "political campaign messages", "campaign persuades voters", "tailored messages to voters", "change voters' choices", "change each voter's choice", "personalised messages to voters", "personalized messages to voters"),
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
    "emotion_workplace_or_school": ("emotion recognition at work", "emotion recognition in school", "school exam emotion recognition", "school uses ai emotion recognition", "infer how children feel while they sit their school exams", "detects employees' emotional state", "read emotions from workers", "read employees emotions", "read pupils emotions", "student mood in class", "students' emotions in class", "students emotions in class", "pupils feel bored", "children's feelings from facial movements", "children's feelings from faces", "webcam mood scores for students", "classroom webcam", "classroom camera infers emotion"),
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
    point_set = set(points)
    employment = contains(("employee", "employees", "worker", "workers", "staff", "workforce", "hr", "personnel"))
    recruiting = contains(("cv", "cvs", "resume", "resumes", "résumé", "résumés", "applicant", "applicants", "candidate", "candidates", "job seeker", "job seekers"))
    job_context = contains(("job", "cv", "cvs", "resume", "résumé", "hire", "hiring", "recruit", "vacanc", "interview", "employer"))
    other_applicant_context = contains(("credit", "loan", "lender", "mortgage", "insurance", "insurer", "admission", "admit", "universit", "visa", "asylum", "benefit"))
    if recruiting and contains(("screen", "filter", "rank", "ranking", "shortlist", "score", "suitability", "select", "hire", "recruit")) and (job_context or not other_applicant_context):
        point_set.add("4(a)")
    if not job_context and other_applicant_context and "4(a)" in point_set and not contains(POINT_KEYWORDS["4(a)"]):
        point_set.discard("4(a)")
    if contains(("consumer loan", "approve loans", "approve a loan", "loan application", "loan applications", "credit applicants", "credit data", "credit scoring", "credit history", "lenders")) and contains(("person", "people", "applicant", "customer", "borrower", "consumer", "individual")):
        point_set.add("5(b)")
    if contains(("admission", "admit")) and contains(("student", "students", "pupil", "pupils", "school", "universit", "college", "programme", "course")):
        point_set.add("3(a)")
    if employment and contains(("rate", "rates", "score", "scores", "rank", "ranking", "monitor", "dismiss", "fire", "terminate", "lay off", "layoff", "promotion", "promote", "assign tasks", "allocate tasks", "assign shifts")):
        point_set.add("4(b)")
    if contains(("mortgage", "home loan", "home-loan")) and contains(("approve", "reject", "decide", "decision", "qualif", "eligibility", "underwriting", "repayment score", "gets a mortgage")):
        point_set.add("5(b)")
    if contains(("patient", "patients")) and contains(("emergency", "emergency room", "emergency department", "er ", "triage", "medical urgency")) and contains(("sort", "priorit", "seen first", "queue", "triage", "decide", "order")):
        point_set.add("5(d)")
    if contains(("emergency call", "emergency calls", "ambulance", "first responder")) and contains(("dispatch", "priorit", "first", "urgent", "respond")):
        point_set.add("5(d)")
    if contains(("face", "faces", "facial", "biometric")) and contains(("recogn", "match", "identify", "watchlist")) and contains(("store", "shop", "retail", "mall", "supermarket", "shoplift", "theft", "suspect")):
        point_set.add("1(a)")
    emotion_signal = contains(("emotion", "emotions", "mood", "feelings", "anxious", "bored", "stressed", "angry", "frustrat", "upset", "facial movements"))
    workplace_emotion = emotion_signal and employment and not contains(("customer", "customers", "caller", "callers", "patient", "patients", "medical reason", "safety reason"))
    if workplace_emotion:
        point_set.add("1(c)")
    education_signal = contains(("school", "classroom", "class", "student", "students", "pupil", "pupils", "lesson", "education"))
    if emotion_signal and education_signal:
        point_set.add("1(c)")
    if contains(("benefit", "benefits", "welfare", "social assistance", "public aid", "public support")) and contains(("eligib", "qualif", "grant", "receive", "revoke", "suspend", "reclaim", "entitlement")):
        point_set.add("5(a)")
    if contains(("housing support", "housing assistance", "housing benefit")) and contains(("municipal", "town hall", "council", "public authority", "government")):
        point_set.add("5(a)")
    individual_crime_risk = contains(("person", "people", "individual", "named person", "suspect", "offender")) and contains(("offend", "reoffend", "re-offend", "criminal", "crime")) and contains(("risk", "chance", "probability", "predict", "assess"))
    if individual_crime_risk:
        point_set.add("6(d)")
    if contains(("neighbourhood", "neighborhood", "hotspot", "hot spot", "patrol district", "crime map", "crime heatmap", "crime heat map")) and contains(("crime", "patrol")):
        point_set.discard("6(a)")
        point_set.discard("6(d)")
    if contains(("voter", "voters", "election", "electoral", "political campaign")) and contains(("tailor", "personal", "persuad", "target", "change", "influence", "choice", "message")):
        point_set.add("8(b)")
    if contains(("insurance", "insurer", "life cover")) and contains(("premium", "pricing", "risk", "underwriting")) and contains(("person", "individual", "customer", "applicant", "life", "health")):
        point_set.add("5(c)")
    if contains(("judge", "judicial", "court")) and contains(("case law", "precedent", "ruling", "legal facts", "apply law")):
        point_set.add("8(a)")
    points = sorted(point_set)
    prohibitions = [code for code, terms in PROHIBITION_KEYWORDS.items() if contains(terms)]
    face_terms = ("face", "faces", "facial")

    def contains_word(terms: tuple[str, ...]) -> bool:
        # Whole words only: "interface", "surface" or "huggingface" are not about faces.
        return any(re.search(rf"\b{re.escape(term)}\b", text) for term in terms)
    composite_prohibitions = {
        "untargeted_facial_scraping": contains(("scrape", "scraping", "crawl", "harvest")) and contains_word(face_terms),
        "nonconsensual_intimate_material": contains(("nudify", "undress", "naked", "nude")) and contains(("photo", "picture", "image", "video")),
        "sensitive_biometric_inference": contains_word(("photo", "photos", "face", "faces", "facial", "voice", "biometric"))
        and contains(("ethnicity", "race", "sexual orientation", "political opinion", "religio", "trade union"))
        and contains(("guess", "infer", "predict", "determine", "detect", "analys", "analyz", "classif", "categor")),
        "predictive_crime_risk": contains(("crime", "criminal", "offend", "offence", "offense"))
        and contains(("predict", "forecast", "risk"))
        and contains(("personality", "profiling", "profile", "traits"))
        and contains(("only", "solely", "purely", "just")),
        "real_time_remote_biometric": contains_word(face_terms + ("biometric",))
        and contains(("live", "real time", "real-time"))
        and contains(("police", "law enforcement", "law-enforcement"))
        and contains(("station", "street", "public", "square", "airport", "stadium", "city centre", "city center", "crowd", "festival")),
        "emotion_workplace_or_school": workplace_emotion,
    }
    for code, hit in composite_prohibitions.items():
        if hit and code not in prohibitions:
            prohibitions.append(code)
    if composite_prohibitions["sensitive_biometric_inference"]:
        point_set.add("1(b)")
        points = sorted(point_set)
    provider_language = contains(("we build", "we built", "i built", "we made", "i made", "we develop", "i developed", "we provide", "we offer", "our model is", "our system is built", "my own automation", "my own ai", "i created the tool", "we designed", "we created", "we sell", "our product"))
    deployer_language = contains(("we deploy", "we use", "we are using", "i use", "i am using", "i bought", "we bought", "our bank deploys", "a bank deploys", "a school uses", "the school uses", "a campaign uses", "the authority uses", "an authority uses", "law-enforcement authority uses", "authority uses", "the town hall uses", "town hall uses", "our town hall uses", "the council uses", "our council uses", "the municipality uses", "municipality uses", "the hospital uses", "our hospital uses", "our supermarket", "our store uses", "retail cameras", "the retail store uses", "the police use", "police use", "police deploy"))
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
    news_context = contains(("news", "journalis", "newspaper", "public affairs"))
    ai_writing = contains(("written by ai", "written entirely by ai", "written by an ai", "generated by ai", "ai-generated", "ai generated", "ai-written", "ai writes", "ai writing"))
    trains_general_model = (
        contains(("train", "training", "pretrain", "pre-train"))
        and contains(("large language model", "foundation model", "language model", "llm", "general-purpose model", "general purpose model"))
        and contains(("from scratch", "release", "open-source", "open source", "publish", "to developers", "through an api", "via an api"))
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
        "deployer_is_public_body": False,
        "annex_i_product": contains(("safety component", "medical device", "toy safety", "vehicle type approval", "ce-marked", "ce marked", "ce marking", "notified body", "safety function"))
        or (contains(("x-ray", "x-rays", "mri", "ct scan", "radiolog", "medical imaging")) and contains(("software", "device", "tool", "system")))
        or (contains(("machinery", "industrial robot", "robot arm", "robots")) and contains(("safety", "stops the", "stop the"))),
        "possible_prohibited_practices": prohibitions,
        "direct_human_interaction": contains(("chatbot", "chat bot", "bot on our website", "customer-service bot", "virtual assistant", "talks to users", "conversational", "visitors chat with it", "answers users", "answers customer questions", "answers customers", "customer support chat")),
        "generates_synthetic_content": contains(("generate text", "generates text", "generated text", "generates replies", "drafts responses", "drafts a news bulletin", "drafts answers", "write marketing emails", "writes marketing emails", "use chatgpt to write", "generative", "synthetic audio", "synthetic video", "synthetic footage", "synthetic image", "synthetic text", "generate image", "generates images", "creates images", "generates video", "creates video", "generates voice", "creates voice", "deepfake", "realistic fake video", "fake video")),
        "emotion_recognition": contains(("emotion recognition", "emotion detection", "detect students' emotions", "detects students' emotions", "student mood", "students' mood", "webcam mood scores", "pupil mood", "webcam detects emotions", "camera estimates feelings", "facial movements to infer feelings", "infers whether pupils feel", "estimates children's feelings")) or (emotion_signal and education_signal) or workplace_emotion,
        "biometric_categorisation": contains(("biometric categorisation", "biometric categorization")),
        "public_interest_text": contains(("public interest", "public news", "inform the public")) or (news_context and ai_writing),
        "uses_gpai_model": contains(("gpt", "llama", "foundation model", "general-purpose model", "general purpose model", "general purpose ai model", "chatgpt", "copilot")),
        "provides_gpai_model": contains(("we provide a general-purpose model", "we provide a general-purpose ai model", "we provide a gpai model", "our model is a general-purpose model", "we develop and sell a general purpose foundation model", "we develop a foundation model")),
        "uses_third_party_gpai_model": contains(("third-party gpai", "third party gpai", "third-party gpt", "third party gpt", "third-party general-purpose model", "third party general-purpose model", "third-party llama model", "third-party general purpose ai model")),
        "deployer_is_employer": contains(("at work", "at the workplace", "employee", "worker", "our hr team", "staff", "workforce tool", "people analytics")),
        "used_at_workplace": contains(("at work", "at the workplace", "employee", "worker", "our hr team", "staff", "workforce tool", "people analytics")),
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
    if emotion_signal and education_signal:
        if "emotion_workplace_or_school" not in facts["possible_prohibited_practices"]:
            facts["possible_prohibited_practices"].append("emotion_workplace_or_school")
            facts["fact_confidence"]["possible_prohibited_practices"]["emotion_workplace_or_school"] = 0.95
    if ai_writing and news_context:
        facts["generates_synthetic_content"] = True
    if trains_general_model:
        facts["provides_gpai_model"] = True
        facts["uses_gpai_model"] = True
    if contains(("government", "ministry", "police")):
        facts["deployer_is_public_body"] = True
    if contains(("town hall", "municipality", "municipal", "council", "public authority", "benefits office", "social services department")):
        facts["deployer_is_public_body"] = True
        if role is None and not provider_language:
            facts["role"] = "deployer"
            facts["role_unclear"] = False
            facts["fact_confidence"]["role"] = 0.9
    if contains(("crime hotspot", "crime hot spots", "neighbourhoods will have more crime", "neighborhoods will have more crime", "forecast crime by area", "predict crime by location", "crime map for patrol", "patrol districts", "patrol scheduling")):
        # Annex III 6(a)-(e) and Article 5(1)(d) concern natural persons, not place-only forecasts.
        facts["annex_iii_points"] = [point for point in facts["annex_iii_points"] if point not in {"6(a)", "6(d)"}]
        facts["possible_prohibited_practices"] = [code for code in facts["possible_prohibited_practices"] if code != "predictive_crime_risk"]
    reason_terms = {
        "role": ("i built", "we built", "i use", "we use", "chatgpt", "copilot", "we provide", "the town hall uses", "the council uses", "police use"),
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
    for practice in facts["possible_prohibited_practices"]:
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
