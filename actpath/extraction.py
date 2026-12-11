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


_NEGATION = r"(?:no|not|never|without|nobody|nothing|doesn't|does not|don't|do not|isn't|is not|won't|cannot|can't)"


def _stems(text: str, stems: tuple[str, ...]) -> bool:
    """Whole-word prefix match: "detect" matches "detects" but "face" never matches "interface"."""
    return any(re.search(rf"\b{re.escape(stem)}", text) for stem in stems)


def _words(text: str, words: tuple[str, ...]) -> bool:
    """Exact whole-word (or whole-phrase) match."""
    return any(re.search(rf"\b{re.escape(word)}\b", text) for word in words)


def _affirmed(text: str, stems: tuple[str, ...]) -> bool:
    """A stem that occurs at least once without a negation in the three words before it."""
    for stem in stems:
        for match in re.finditer(rf"\b{re.escape(stem)}", text):
            before = text[max(0, match.start() - 40):match.start()]
            if not re.search(rf"\b{_NEGATION}\b(?:\W+\w+){{0,2}}\W*$", before):
                return True
    return False


# Emotion recognition is inference from biometric data (Art 3(39)): a sensing channel or an inference verb must be present.
EMOTION_STEMS = ("emotion", "emotional", "mood", "feelings", "anxious", "anxiety", "bored", "boredom", "stress", "angry", "anger",
                 "frustrat", "upset", "annoyed", "nervous", "facial movements", "facial expression", "engagement score",
                 "emocion", "emoció", "emocio", "estrés", "aburrid", "avorrit")
BIOMETRIC_CHANNEL_STEMS = ("camera", "webcam", "cctv", "video", "face", "faces", "facial", "voice", "voices", "microphone", "biometric",
                           "eye movement", "heart rate", "recording", "cámara", "càmera", "rostro")
INFERENCE_STEMS = ("detect", "infer", "recogni", "analys", "analyz", "estimat", "measur", "track", "monitor", "guess",
                   "tells ", "tells the", "flag", "assess", "scores", "score ", "classif", "reads ", "read ", "reading ", "detecta", "analiza")
WORKPLACE_STEMS = ("employee", "worker", "staff", "workforce", "personnel", "colleague", "team member", "call centre agent",
                   "call center agent", "our agents", "the agents", "agents' voices", "agents voices", "trabajador", "empleado", "treballador")
EDUCATION_STEMS = ("school", "classroom", "class ", "classes", "student", "pupil", "lesson", "education", "teacher", "lecture",
                   "alumn", "estudiant", "escuela", "escola", "aula ", "colegio", "clase", "class.", "class,")
SENSITIVE_TRAIT_STEMS = ("ethnic", "race", "racial", "sexual orientation", "gay", "lesbian", "homosexual", "bisexual", "sexuality",
                         "political opinion", "political view", "political leaning", "religio", "trade union", "union member", "philosophical belief")

PROVIDER_VERB_RE = (r"\b(we|i)(?:'ve| have| are|'re| am|'m)?\s+(?:also\s+|just\s+|now\s+)?(build|built|building|develop|developed|developing|design|designed|"
                    r"create|created|creating|train|trained|training|pretrain|pretrained|fine-tuned|finetuned|program|programmed|code|coded|"
                    r"manufacture|manufactured|produce|produced|make|made|making|sell|sold|selling|license|licence)\b(?!\s+sure)")
DEPLOYER_VERB_RE = (r"\b(we|i)(?:'ve| have| are|'re| am|'m)?\s+(?:also\s+|just\s+|now\s+)?(use|used|using|deploy|deployed|deploying|bought|buy|purchased|"
                    r"rent|subscribe|subscribed|license it from|licensed it from|are thinking of buying)\b")
PROVIDER_FOREIGN = ("hemos desarrollado", "desarrollamos", "hemos creado", "lo hemos hecho", "hacemos", "fabricamos", "hem desenvolupat", "desenvolupem")
DEPLOYER_EXTRA = ("from a vendor", "bought it", "we bought", "vendor tool", "usamos", "utilizamos", "fem servir", "utilitzem", "using claude",
                  "using chatgpt", "using copilot", "using gemini", "wants to buy", "want to buy", "wants to use", "want to use")
CHAT_WITH_RE = (r"\b(chats?|chatting|talks?|talking|speaks?|speaking|converses?|conversing)\s+(?:live\s+|directly\s+)?(?:with|to)\s+(?:the\s+|our\s+|its\s+|their\s+)?(?:[\w-]+\s+)?"
                r"(users?|people|customers?|visitors?|viewers?|children|kids|students?|pupils?|patients?|residents?|clients?|staff|callers?|guests?|members|citizens|the public|them|you)\b")
GENERATE_MEDIA_RE = (r"\b(generat\w*|creat(?:e|es|ing)|mak(?:e|es|ing)|produc(?:e|es|ing)|compos(?:e|es|ing)|render(?:s|ing)?)\b(?:\W+\w+){0,5}?\W+"
                     r"(images?|photos?|pictures?|videos?|audio|voices?|songs?|music|speech|avatars?|presenters?|portraits?)\b")
AI_WRITTEN_RE = r"\b(written|drafted|produced|generated|authored|composed)\b(?:\s+\w+){0,2}\s+by\s+(?:an?\s+|the\s+)?(ai|machine|algorithm|bot|chatgpt|gpt|llm|language model)\b"
AI_WRITES_RE = r"\b(ai|chatgpt|the model|the bot)\s+(writes|drafts|generates|produces|composes)\b"
CLONE_LIKENESS_RE = r"\bclon(?:e|es|ed|ing)\s+(?:[\w']+\s+){0,3}(face|voice|likeness)"
SUBLIMINAL_RES = (r"\b(too fast|too quickly|too briefly)\b.{0,40}\b(notice|perceive|see)", r"\bwithout\b.{0,20}\b(noticing|realising|realizing|knowing|being aware)",
                  r"\bmanipulat\w*\s+(people|users|customers|voters|consumers|players|children|them)\b")
MACHINE_STOP_RE = r"\b(stops?|stopping|halts?|shuts? (?:it |the \w+ )?down|cuts? the power|emergency stop)\b"


def _sub(terms: tuple[str, ...]) -> list[str]:
    return [re.escape(term) for term in terms]


def _stem(terms: tuple[str, ...]) -> list[str]:
    return [rf"\b{re.escape(term.strip())}" for term in terms]


def _first_phrase(text: str, patterns: list[str]) -> str | None:
    """The words of the first pattern (in priority order) that matches, widened to whole words."""
    for pattern in patterns:
        match = re.search(pattern, text)
        if match and match.group(0).strip():
            start, end = match.start(), match.end()
            while start > 0 and (text[start - 1].isalnum() or text[start - 1] == "_"):
                start -= 1
            while end < len(text) and (text[end].isalnum() or text[end] == "_"):
                end += 1
            phrase = text[start:end].strip(" ,.;:!?()\"")
            if phrase:
                return phrase
    return None


def _source_phrase(description: str, phrase: str) -> str | None:
    """The same words as they stand in the user's own text (lowercased), so the wizard can underline them."""
    pattern = r"\s+".join(re.escape(part).replace("'", "['’]") for part in phrase.split())
    match = re.search(pattern, description, flags=re.IGNORECASE)
    return match.group(0).lower() if match else None


# Words that make the composite rules fire, per Annex III point and Article 5 practice (used to explain a match).
POINT_TRIGGERS: dict[str, list[str]] = {
    "1(a)": _stem(("facial", "face", "faces", "biometric", "fingerprint")),
    "1(b)": _stem(SENSITIVE_TRAIT_STEMS),
    "1(c)": _stem(EMOTION_STEMS),
    "2": _stem(("electricity", "power", "gas", "water", "traffic", "grid")),
    "3(a)": _stem(("admission", "admit")),
    "4(a)": _sub(("candidate", "applicant", "job seeker", "résumé", "resume", "cv", "recruit", "hiring", "hire")),
    "4(b)": _stem(WORKPLACE_STEMS) + [r"\bhr\b"],
    "5(a)": _stem(("benefit", "welfare", "social assistance", "public aid", "public support", "housing support", "housing assistance", "housing benefit")),
    "5(b)": _sub(("consumer loan", "approve loans", "approve a loan", "loan application", "credit applicants", "credit data", "credit scoring", "credit history",
                  "lenders", "mortgage", "home loan", "home-loan")),
    "5(c)": _sub(("life cover", "insurance", "insurer")),
    "5(d)": _sub(("emergency call", "ambulance", "first responder", "triage", "emergency")),
    "6(d)": _sub(("reoffend", "re-offend", "offend", "criminal", "crime")),
    "7(a)": _sub(("polygraph", "lie detector", "detects lies", "detect lies", "not telling the truth", "lying", "deception")),
    "8(a)": _sub(("case law", "precedent", "judge", "judicial", "court")),
    "8(b)": _sub(("political campaign", "voters", "voter", "electoral", "election")),
}
PRACTICE_TRIGGERS: dict[str, list[str]] = {
    "emotion_workplace_or_school": _stem(EMOTION_STEMS),
    "untargeted_facial_scraping": _sub(("scrape", "scraping", "crawl", "harvest")),
    "nonconsensual_intimate_material": _sub(("nudify", "undress", "naked", "nude")),
    "sensitive_biometric_inference": _stem(SENSITIVE_TRAIT_STEMS),
    "predictive_crime_risk": _sub(("personality", "profiling", "profile", "traits")),
    "real_time_remote_biometric": _sub(("real-time", "real time", "live")),
    "manipulation_or_deception": _stem(("subliminal", "dark pattern", "psychological weak", "fake countdown", "fake scarcity", "fake urgency")) + list(SUBLIMINAL_RES),
    "exploitation_of_vulnerability": _stem(("in debt", "desperate", "poverty", "low-income", "low income", "addict", "gambling problem", "problem gambler",
                                            "dementia", "lonely elderly", "dares", "dare", "risky stunt", "dangerous challenge", "dangerous stunt", "self-harm")),
    "social_scoring": _stem(("trust score", "citizen score", "social credit", "score", "rating", "rates", "rated", "ranks", "ranking")),
}


def suggest_from_description(description: str) -> dict[str, Any]:
    """Suggest form values from local keywords; never classify from text alone."""
    text = re.sub(r"\s+", " ", description.casefold()).strip()
    text = text.replace("’", "'")

    def contains(terms: tuple[str, ...]) -> bool:
        return any(term in text for term in terms)

    def stems(terms: tuple[str, ...]) -> bool:
        return _stems(text, terms)

    points = [point for point, terms in POINT_KEYWORDS.items() if contains(terms)]
    point_set = set(points)
    # Whole words: "hr" must not match "through" or "three".
    employment = stems(WORKPLACE_STEMS) or contains(("hr",))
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
    # An emotion word only signals emotion recognition when something senses or infers it (not a self-reported mood diary).
    emotion_signal = stems(EMOTION_STEMS) and (stems(BIOMETRIC_CHANNEL_STEMS) or _affirmed(text, INFERENCE_STEMS))
    workplace_emotion = emotion_signal and employment and not contains(("customer", "customers", "caller", "callers", "patient", "patients", "medical reason", "safety reason"))
    if workplace_emotion:
        point_set.add("1(c)")
    education_signal = stems(EDUCATION_STEMS)
    if emotion_signal and education_signal:
        point_set.add("1(c)")
    if contains(("benefit", "benefits", "welfare", "social assistance", "public aid", "public support")) and contains(("eligib", "qualif", "grant", "receive", "revoke", "suspend", "reclaim", "entitlement")):
        point_set.add("5(a)")
    if contains(("housing support", "housing assistance", "housing benefit")) and contains(("municipal", "town hall", "council", "public authority", "government")):
        point_set.add("5(a)")
    if contains(("polygraph", "lie detector", "detect lies", "detects lies", "lying", "not telling the truth", "deception")) and stems((
            "border", "airport", "migra", "immigra", "asylum", "visa", "traveller", "traveler", "arriving")):
        point_set.add("7(a)")
        if not stems(("police", "law enforcement", "criminal", "suspect", "detective")):
            point_set.discard("6(b)")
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
        "sensitive_biometric_inference": stems(("photo", "selfie", "picture", "image", "video", "face", "faces", "facial", "voice", "biometric", "fingerprint", "iris", "gait"))
        and stems(SENSITIVE_TRAIT_STEMS)
        and stems(("person", "people", "someone", "user", "customer", "face", "faces", "facial", "voice", "selfie", "individual", "employee",
                   "visitor", "passenger", "applicant", "citizen", "they are", "whether they", "whether he", "whether she", "who is", "member"))
        and _affirmed(text, ("guess", "infer", "predict", "determin", "detect", "analys", "analyz", "classif", "categor", "sort", "label", "tell", "estimat", "identif")),
        "predictive_crime_risk": contains(("crime", "criminal", "offend", "offence", "offense"))
        and contains(("predict", "forecast", "risk"))
        and contains(("personality", "profiling", "profile", "traits"))
        and contains(("only", "solely", "purely", "just")),
        "real_time_remote_biometric": contains_word(face_terms + ("biometric",))
        and contains(("live", "real time", "real-time"))
        and contains(("police", "law enforcement", "law-enforcement"))
        and contains(("station", "street", "public", "square", "airport", "stadium", "city centre", "city center", "crowd", "festival")),
        "emotion_workplace_or_school": workplace_emotion,
        # Article 5(1)(a): a covert or deceptive technique aimed at changing what people decide or buy.
        "manipulation_or_deception": (
            stems(("subliminal", "dark pattern", "psychological weak", "fake countdown", "fake scarcity", "fake urgency"))
            or any(re.search(pattern, text) for pattern in SUBLIMINAL_RES)
        )
        and stems(("buy", "purchas", "spend", "sign", "pay", "vote", "decision", "decide", "choice", "push", "pressure", "keep playing", "subscribe", "into ")),
        # Article 5(1)(b): exploiting age, disability or a social or economic situation to distort behaviour.
        "exploitation_of_vulnerability": (
            stems(("in debt", "deep in debt", "desperate", "poverty", "low-income", "low income", "addict", "gambling problem", "problem gambler", "dementia", "lonely elderly"))
            and stems(("aggressive", "exploit", "prey", "lure", "free spin", "bonus", "high-interest", "payday", "keep playing", "keep betting", "keep gambling", "keep spending", "upsell"))
            and stems(("casino", "gambl", "betting", "bets", "loan", "lend", "credit", "offer", "sell", "advert", " ads", "spins"))
        )
        or (
            stems(("child", "children", "kids", "toddler", "minors", "teenager"))
            and stems(("dare", "dares", "risky stunt", "dangerous challenge", "dangerous stunt", "hurt themselves", "self-harm", "harm themselves"))
        ),
        # Article 5(1)(c): one score built from unrelated parts of people's lives, used to treat them worse.
        "social_scoring": stems(("score", "rating", "rates", "rated", "ranks", "ranking"))
        and sum(stems(group) for group in (
            ("social media", "online", "posts"), ("parking", "traffic fine", "speeding"), ("library",), ("at their job", "at work", "their employer", "workplace"),
            ("private life", "personal life", "friends", "neighbour", "neighbor"), ("shopping", "purchases"), ("church", "political", "protest"),
        )) >= 2
        and stems(("behav", "conduct", "fines", "posts", "habits", "trust score", "citizen", "resident", "tenant")),
    }
    for code, hit in composite_prohibitions.items():
        if hit and code not in prohibitions:
            prohibitions.append(code)
    if composite_prohibitions["sensitive_biometric_inference"]:
        point_set.add("1(b)")
        points = sorted(point_set)
    provider_language = contains(("we build", "we built", "i built", "we made", "i made", "we develop", "i developed", "we provide", "we offer", "our model is", "our system is built", "my own automation", "my own ai", "i created the tool", "we designed", "we created", "we sell", "our product"))
    deployer_language = contains(("we deploy", "we use", "we are using", "i use", "i am using", "i bought", "we bought", "our bank deploys", "a bank deploys", "a school uses", "the school uses", "a campaign uses", "the authority uses", "an authority uses", "law-enforcement authority uses", "authority uses", "the town hall uses", "town hall uses", "our town hall uses", "the council uses", "our council uses", "the municipality uses", "municipality uses", "the hospital uses", "our hospital uses", "our supermarket", "our store uses", "retail cameras", "the retail store uses", "the police use", "police use", "police deploy"))
    # First-person build or buy verbs in any tense; Spanish and Catalan forms included. Both present: leave it to the question.
    provider_language = provider_language or bool(re.search(PROVIDER_VERB_RE, text)) or stems(PROVIDER_FOREIGN)
    deployer_language = deployer_language or bool(re.search(DEPLOYER_VERB_RE, text)) or stems(DEPLOYER_EXTRA)
    role = "provider" if provider_language and not deployer_language else "deployer" if deployer_language and not provider_language else None
    if role is None and contains(("our municipality uses", "the municipality uses", "our bank uses", "a municipality uses")):
        role = "deployer"
    if role is None and (contains(("chatgpt", "chat gpt", "copilot", "microsoft copilot", "midjourney")) or _words(text, ("claude", "gemini"))):
        role = "deployer"
    human_final_decision = (
        True if contains(("human makes the final decision", "a human makes the final decision", "human decision", "hr makes the final decision", "hr staff make the final decision", "a person makes the final decision"))
        else False if contains(("no human makes the final decision", "no human decision", "without human review", "fully automated decision"))
        else None
    )
    news_context = _words(text, ("news", "newspaper", "newspapers", "newsroom", "public affairs")) or stems(("journalis",))
    ai_writing = contains(("written by ai", "written entirely by ai", "written by an ai", "generated by ai", "ai-generated", "ai generated", "ai-written", "ai writes", "ai writing")) or bool(
        re.search(AI_WRITTEN_RE, text) or re.search(AI_WRITES_RE, text)
    )
    # Article 50(4): text that a person reviews and takes editorial responsibility for is outside the disclosure duty.
    editorial_review = _affirmed(text, ("editor", "editorial review", "reviewed by", "signs off", "sign off", "fact-check", "proofread")) and not re.search(
        rf"\b{_NEGATION}\b(?:\W+\w+){{0,2}}\W+(editor|editorial|review|reviews|check|checks|checking)\b", text)
    # A deepfake: real people shown saying or doing what they never did. The intake's own "public_deepfake" option maps this to
    # public_interest_text, so the Article 50(4) deployer disclosure is reached for deepfakes too.
    deepfake = stems(("deepfake", "deep fake", "deep-fake", "face swap", "faceswap", "swap faces", "never said", "never did", "impersonat")) or bool(
        re.search(CLONE_LIKENESS_RE, text))
    multimodal = sum(_words(text, (word,)) for word in ("text", "images", "image", "code", "audio", "video", "speech")) >= 2
    trains_general_model = (
        (contains(("train", "training", "pretrain", "pre-train")) or (stems(("build", "building", "develop")) and multimodal))
        and (contains(("large language model", "foundation model", "language model", "llm", "general-purpose model", "general purpose model", "multimodal model"))
             or (stems(("model",)) and (multimodal or stems(("many different tasks", "many tasks", "wide range of tasks", "any task")))))
        and contains(("from scratch", "releas", "open-source", "open source", "open weights", "the weights", "publish", "to developers", "through an api", "via an api",
                      "api access", "access to it through", "license it", "licence it", "other companies", "to build their"))
    )
    # Annex I products in everyday words: medical device software, machine and lift safety functions, vehicles and aircraft.
    medical_device = stems(("medical device", "class ii", "class iii", "mdr", "ivdr", "mammogra", "ultrasound", "ecg", "ekg", "electrocardiogram",
                            "pacemaker", "insulin pump", "infusion pump", "ventilator", "defibrillator", "hearing aid", "glucose monitor", "dermatoscop")) or (
        stems(("x-ray", "mri", "ct scan", "radiolog", "medical imaging", "scans of patients", "patient scans"))
    ) or (
        stems(("cancer", "tumour", "tumor", "melanoma", "stroke", "strokes", "arrhythmia", "atrial fibrillation", "sepsis", "diabetic retinopathy", "pneumonia"))
        and _affirmed(text, ("diagnos", "detect", "find", "flag", "spot", "screen", "warn", "tells", "likely", "probability", "chance of", "highlight", "identif", "dose"))
        and not stems(("research", "charity", "fundrais", "insurance", "insurer", "premium"))
    ) or (stems(("dose", "dosing", "dosage")) and stems(("insulin", "chemotherap", "medication", "drug", "radiation")))
    machine_safety = stems(("machine", "machinery", "press brake", "hydraulic press", "power press", "chainsaw", "circular saw", "table saw", "bandsaw", "conveyor", "crane", "forklift", "mower", "robot", "lift", "elevator", "escalator", "blade"))
    machine_safety = machine_safety and bool(re.search(MACHINE_STOP_RE, text)) and stems((
        "hand", "person", "people", "operator", "worker", "child", "children", "pet", "injur", "unsafe", "hurt", "collision", "obstacle", "safety", "too close"))
    vehicle_safety = _words(text, ("car", "cars", "vehicle", "vehicles", "truck", "trucks", "lorry", "bus", "buses", "drone", "drones", "aircraft", "airplane", "plane", "uav", "train", "trains", "tram")) and stems((
        "emergency braking", "lane keeping", "lane-keeping", "autopilot", "self-driving", "autonomous driving", "driver assist", "adas", "collision avoidance",
        "flight control", "automated driving"))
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
        or (contains(("machinery", "industrial robot", "robot arm", "robots")) and contains(("safety", "stops the", "stop the")))
        or medical_device or machine_safety or vehicle_safety,
        "possible_prohibited_practices": prohibitions,
        "direct_human_interaction": contains(("chatbot", "chat bot", "bot on our website", "customer-service bot", "virtual assistant", "talks to users", "conversational", "visitors chat with it", "answers users", "answers customer questions", "answers customers", "customer support chat"))
        or stems(("virtual agent", "voice assistant", "digital assistant", "ai assistant", "ai companion", "ai tutor", "voicebot", "voice bot"))
        or bool(re.search(CHAT_WITH_RE, text)),
        "generates_synthetic_content": contains(("generate text", "generates text", "generated text", "generates replies", "drafts responses", "drafts a news bulletin", "drafts answers", "write marketing emails", "writes marketing emails", "use chatgpt to write", "generative", "synthetic audio", "synthetic video", "synthetic footage", "synthetic image", "synthetic text", "generate image", "generates images", "creates images", "generates video", "creates video", "generates voice", "creates voice", "deepfake", "realistic fake video", "fake video"))
        or stems(("synthetic", "voice clon", "clones a voice", "clones anyone's voice", "clones your voice", "clone voices", "text-to-image", "text-to-video", "text-to-speech",
                  "people who do not exist", "people who don't exist", "fake presenter", "fake person", "ai-generated", "ai generated"))
        or deepfake
        or bool(re.search(GENERATE_MEDIA_RE, text)),
        "emotion_recognition": contains(("emotion recognition", "emotion detection", "detect students' emotions", "detects students' emotions", "student mood", "students' mood", "webcam mood scores", "pupil mood", "webcam detects emotions", "camera estimates feelings", "facial movements to infer feelings", "infers whether pupils feel", "estimates children's feelings")) or (emotion_signal and education_signal) or workplace_emotion,
        "biometric_categorisation": contains(("biometric categorisation", "biometric categorization")),
        "public_interest_text": ((contains(("public interest", "public news", "inform the public")) or (news_context and ai_writing)) and not editorial_review) or deepfake,
        "uses_gpai_model": contains(("gpt", "llama", "foundation model", "general-purpose model", "general purpose model", "general purpose ai model", "chatgpt", "copilot", "midjourney"))
        or _words(text, ("claude", "gemini", "mistral")),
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
    # Every reason names words that literally occur in the user's text, so the wizard can underline them.
    gpai_names = [r"\bgpt[\w.-]*", r"\bchat ?gpt\b", r"\bllama[\w.-]*", r"\bcopilot\b", r"\bmidjourney\b", r"\bclaude\b", r"\bgemini\b", r"\bmistral\b"]
    ai_writing_patterns = [AI_WRITTEN_RE, AI_WRITES_RE] + _sub(("written by ai", "generated by ai", "ai-generated", "ai generated", "ai-written", "ai writing"))
    deepfake_patterns = _stem(("deepfake", "deep fake", "deep-fake", "face swap", "faceswap", "swap faces", "never said", "never did", "impersonat")) + [CLONE_LIKENESS_RE]
    workplace_terms = _sub(("at work", "at the workplace", "employee", "worker", "our hr team", "staff", "workforce tool", "people analytics"))
    if role == "provider":
        role_patterns = _sub(("we build", "we built", "i built", "we made", "i made", "we develop", "i developed", "we provide", "we offer", "our model is",
                              "our system is built", "my own automation", "my own ai", "i created the tool", "we designed", "we created", "we sell", "our product"))
        role_patterns += [PROVIDER_VERB_RE] + _stem(PROVIDER_FOREIGN)
    else:
        role_patterns = [DEPLOYER_VERB_RE] + _stem(DEPLOYER_EXTRA) + _sub(("we deploy", "we use", "i use", "i bought", "we bought", "uses", "use", "deploys", "deploy"))
        role_patterns += gpai_names + _sub(("town hall", "municipality", "municipal", "council", "public authority", "benefits office", "social services department"))
    annex_i_patterns = _sub(("safety component", "medical device", "toy safety", "vehicle type approval", "ce-marked", "ce marked", "ce marking", "notified body", "safety function"))
    if medical_device:
        annex_i_patterns += _stem(("medical device", "class ii", "class iii", "mdr", "ivdr", "mammogra", "ultrasound", "ecg", "ekg", "electrocardiogram", "pacemaker",
                                   "insulin pump", "infusion pump", "ventilator", "defibrillator", "hearing aid", "glucose monitor", "dermatoscop", "x-ray", "mri",
                                   "ct scan", "radiolog", "medical imaging", "cancer", "tumour", "tumor", "melanoma", "stroke", "arrhythmia", "atrial fibrillation",
                                   "sepsis", "diabetic retinopathy", "pneumonia", "insulin", "chemotherap", "dose", "dosing", "dosage"))
    if vehicle_safety:
        annex_i_patterns += _stem(("emergency braking", "lane keeping", "lane-keeping", "autopilot", "self-driving", "autonomous driving", "driver assist", "adas",
                                   "collision avoidance", "flight control", "automated driving"))
    if machine_safety:
        annex_i_patterns += _stem(("machinery", "press brake", "hydraulic press", "power press", "chainsaw", "circular saw", "table saw", "bandsaw", "conveyor",
                                   "crane", "forklift", "mower", "robot", "elevator", "escalator", "lift", "machine", "blade")) + [MACHINE_STOP_RE]
    annex_i_patterns += _sub(("x-ray", "mri", "ct scan", "radiolog", "medical imaging", "machinery", "industrial robot", "robot arm", "robots"))
    reason_patterns: dict[str, list[str]] = {
        "role": role_patterns,
        "direct_human_interaction": _sub(("chatbot", "chat bot", "bot on our website", "customer-service bot", "virtual assistant", "talks to users", "conversational",
                                          "visitors chat with it", "answers users", "answers customer questions", "answers customers", "customer support chat"))
        + _stem(("virtual agent", "voice assistant", "digital assistant", "ai assistant", "ai companion", "ai tutor", "voicebot", "voice bot")) + [CHAT_WITH_RE],
        "generates_synthetic_content": _sub(("deepfake", "generative", "synthetic", "voice clon", "text-to-image", "text-to-video", "text-to-speech",
                                             "people who do not exist", "people who don't exist", "fake presenter", "fake person", "fake video",
                                             "generate text", "generates text", "generated text", "generates replies", "drafts responses", "drafts a news bulletin",
                                             "drafts answers", "write marketing emails", "writes marketing emails", "use chatgpt to write"))
        + deepfake_patterns + [GENERATE_MEDIA_RE] + ai_writing_patterns,
        "emotion_recognition": _sub(("emotion recognition", "emotion detection", "student mood", "students' mood", "webcam mood scores", "pupil mood"))
        + _stem(EMOTION_STEMS),
        "used_at_workplace": workplace_terms,
        "deployer_is_employer": workplace_terms,
        "uses_gpai_model": gpai_names + _sub(("foundation model", "general-purpose model", "general purpose model", "general purpose ai model",
                                              "large language model", "language model", "llm", "multimodal model")) + _stem(("model",)),
        "provides_gpai_model": _sub(("general-purpose model", "general-purpose ai model", "gpai model", "general purpose foundation model", "foundation model",
                                     "large language model", "language model", "llm", "multimodal model", "general purpose model")) + _stem(("model",)),
        "annex_i_product": annex_i_patterns,
        "public_interest_text": (deepfake_patterns if deepfake else []) + _sub(("public interest", "public news", "inform the public")) + ai_writing_patterns,
        "deployer_is_public_body": _sub(("town hall", "municipality", "municipal", "council", "public authority", "benefits office", "social services department",
                                         "government", "ministry", "police")),
        "profiles_natural_persons": _sub(("profiles natural persons", "profiles people", "profiles applicants", "profiling people")),
        "human_final_decision": _sub(("no human makes the final decision", "no human decision", "without human review", "fully automated decision",
                                      "human makes the final decision", "hr makes the final decision", "hr staff make the final decision",
                                      "a person makes the final decision", "human decision")),
    }
    for point in facts["annex_iii_points"]:
        reason_patterns[f"Annex III {point}"] = _sub(POINT_KEYWORDS.get(point, ())) + POINT_TRIGGERS.get(point, [])
    for practice in facts["possible_prohibited_practices"]:
        reason_patterns[f"Article 5: {practice}"] = _sub(PROHIBITION_KEYWORDS.get(practice, ())) + PRACTICE_TRIGGERS.get(practice, [])
    present = {key: facts.get(key) for key in reason_patterns if not key.startswith(("Annex III", "Article 5"))}
    facts["fact_reasons"] = {}
    for key, patterns in reason_patterns.items():
        value = present.get(key, True)
        if value is None or value is False or value == []:
            continue
        found = _first_phrase(text, patterns)
        phrase = _source_phrase(description, found) if found else None
        if phrase:
            facts["fact_reasons"][key] = f"Matched phrase: {phrase}"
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
