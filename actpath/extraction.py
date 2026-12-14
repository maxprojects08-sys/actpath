"""Consent-based extraction helpers; structured form input remains available offline."""

from __future__ import annotations

import json
import os
import re
from contextvars import ContextVar
from typing import Any

from actpath.typos import repair_typos
from actpath.use_rules import rule_points

# Repaired spelling -> the word as typed, for the description being read (so reasons still quote the person's words).
_TYPED_AS: ContextVar[dict[str, str]] = ContextVar("_TYPED_AS", default={})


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
                 "emocion", "emoció", "emocio", "estrés", "aburrid", "avorrit", "happy", "unhappy", "excited", "engaged", "disengaged", "sad ", "anxious", "how they feel", "how people feel", "how students feel",
                 "how employees feel", "how staff feel", "how workers feel")
BIOMETRIC_CHANNEL_STEMS = ("camera", "webcam", "cctv", "video", "face", "faces", "facial", "voice", "voices", "microphone", "biometric",
                           "eye movement", "heart rate", "recording", "cámara", "càmera", "rostro")
INFERENCE_STEMS = ("detect", "infer", "recogni", "analys", "analyz", "estimat", "measur", "track", "monitor", "guess",
                   "tells ", "tells the", "flag", "assess", "scores", "score ", "classif", "reads ", "read ", "reading ", "detecta", "analiza")
WORKPLACE_STEMS = ("employee", "worker", "staff", "workforce", "personnel", "colleague", "team member", "call centre agent",
                   "call center agent", "our agents", "the agents", "agents' voices", "agents voices", "trabajador", "empleado", "treballador",
                   "my team", "our team", "the team's", "the teams", "teams faces", "team's faces", "zoom meeting", "teams meeting", "video meetings", "at the office",
                   "in the office", "coworker", "co-worker", "shift worker")
EDUCATION_STEMS = ("school", "classroom", "class ", "classes", "student", "pupil", "lesson", "education", "teacher", "lecture",
                   "alumn", "estudiant", "escuela", "escola", "aula ", "colegio", "clase", "class.", "class,")
SENSITIVE_TRAIT_STEMS = ("ethnic", "race", "racial", "sexual orientation", "gay", "lesbian", "homosexual", "bisexual", "sexuality",
                         "political opinion", "political view", "political leaning", "political affiliation", "party affiliation", "voting intention", "religio", "trade union", "union member", "philosophical belief")

PROVIDER_VERB_RE = (r"\b(we|i)(?:'ve| have| are|'re| am|'m)?\s+(?:also\s+|just\s+|now\s+)?(build|built|building|develop|developed|developing|design|designed|"
                    r"create|created|creating|train|trained|training|pretrain|pretrained|fine-tuned|finetuned|program|programmed|code|coded|"
                    r"manufacture|manufactured|produce|produced|make|made|making|sell|sold|selling|license|licence)\b(?!\s+sure)")
DEPLOYER_VERB_RE = (r"\b(we|i)(?:'ve| have| are|'re| am|'m)?\s+(?:also\s+|just\s+|now\s+)?(use|used|using|deploy|deployed|deploying|bought|buy|purchased|"
                    r"rent|subscribe|subscribed|license it from|licensed it from|are thinking of buying)\b")
# Plans and third-person organisations: "we will use", "our HR team will use", "our bank builds".
_ORG = r"(?:we|our\s+(?:[\w-]+\s+){0,2}?(?:team|department|company|bank|firm|organisation|organization|business|startup|lab|group|hospital|school|agency|insurer|hr|it|it team))"
_PLAN = r"(?:will|would|plan to|plans to|want to|wants to|are going to|is going to|intend to|intends to)"
DEPLOYER_PLAN_RE = rf"\b{_ORG}\s+(?:{_PLAN}\s+)?(?:use|uses|deploy|deploys|buy|buys|license|licenses|roll out|rolls out|adopt|adopts)\b"
PROVIDER_PLAN_RE = rf"\b{_ORG}\s+(?:{_PLAN}\s+)?(?:build|builds|develop|develops|train|trains|create|creates|sell|sells|design|designs)\b"
PROVIDER_EXTRA = ("in-house model", "in house model", "built in-house", "built in house", "developed in-house", "develop it in-house",
                  "trained by our", "our data team", "our own model", "our ml team", "our machine learning team")
PROVIDER_FOREIGN = ("hemos desarrollado", "desarrollamos", "hemos creado", "lo hemos hecho", "hacemos", "fabricamos", "hem desenvolupat", "desenvolupem")
DEPLOYER_EXTRA = ("from a vendor", "licensed from", "licenced from", "external vendor", "from our vendor", "from the vendor", "third-party vendor",
                  "vendor-supplied", "off-the-shelf", "a vendor built", "bought from", "bought it", "we bought", "vendor tool", "usamos", "utilizamos", "fem servir", "utilitzem", "using claude",
                  "using chatgpt", "using copilot", "using gemini", "wants to buy", "want to buy", "wants to use", "want to use")
CHAT_WITH_RE = (r"\b(chats?|chatting|talks?|talking|speaks?|speaking|converses?|conversing)\s+(?:live\s+|directly\s+)?(?:with|to)\s+(?:the\s+|our\s+|its\s+|their\s+)?(?:[\w-]+\s+)?"
                r"(users?|people|customers?|visitors?|viewers?|children|kids|students?|pupils?|patients?|residents?|clients?|staff|callers?|guests?|members|citizens|the public|them|you)\b")
GENERATE_MEDIA_RE = (r"\b(turn(?:s|ing)?|generat\w*|creat(?:e|es|ing)|mak(?:e|es|ing)|produc(?:e|es|ing)|compos(?:e|es|ing)|render(?:s|ing)?)\b(?:\W+\w+){0,5}?\W+"
                     r"(images?|photos?|pictures?|videos?|audio|voices?|songs?|music|speech|avatars?|presenters?|portraits?)\b")
AI_WRITTEN_RE = r"\b(written|drafted|produced|generated|authored|composed)\b(?:\s+\w+){0,2}\s+by\s+(?:an?\s+|the\s+)?(ai|machine|algorithm|bot|chatgpt|gpt|llm|language model)\b"
AI_WRITES_RE = r"\b(ai|chatgpt|the model|the bot)\s+(writes|drafts|generates|produces|composes)\b"
PEOPLE_CHAT_RE = (r"\b(people|users?|customers?|you|kids|children|students?|visitors?|patients?|fans|players)\s+(?:can\s+)?(chat|talk|speak)\s+(with|to)\b"
                  r"|\b(?:teddy|teddy bear|toy|doll|robot|speaker)\b.{0,30}\b(?:talks?|chats?|speaks?) (?:to|with)\b"
                  r"|\banswers? (?:the )?(?:questions|calls|queries) (?:of|from) (?:the |our )?(?:customers|callers|users|clients|patients|people)\b"
                  r"|\b(bots?|companions?|avatars?|assistants?|characters?)\b.{0,40}\b(to talk to|to chat with|talks? (?:to|with)|chats? with)\b"
                  r"|\b(?:virtual|digital|online)\s+(?:\w+\s+)?(?:assistant|helper|concierge|receptionist|agent)s?\b|\bai\s+(?:assistant|helper|concierge|receptionist)s?\b")
COMPANION_STEMS = ("robot voice", "robotic voice", "automated voice", "computer voice", "ai concierge", "virtual concierge", "ai helper", "ai girlfriend", "ai boyfriend", "ai friend", "companion bot", "companion app", "chat companion", "chat assistant", "chat widget", "chat window",
                   "ai chat", "ai voice", "voice agent", "ai agent that calls", "ai caller", "robocall", "phone bot", "ai receptionist", "talking avatar", "talking doll",
                   "talking teddy", "talking toy", "conversational agent")
SYNTHETIC_MEDIA_STEMS = ("photorealistic", "text prompt", "dubbing", "dubs ", "lip sync", "lip-sync", "in their own voice", "in your own voice", "text to video", "text to image", "text to speech", "image generator", "video generator", "voice generator", "music generator",
                         "from text prompts", "from a text prompt", "news anchor", "ai anchor", "ai presenter", "virtual presenter", "virtual influencer", "ai influencer")
PUT_FACE_ON_RE = r"\bput\w*\s+(?:[\w']+\s+){0,3}face\s+on\b"
CLONE_LIKENESS_RE = r"\bclon(?:e|es|ed|ing)\s+(?:[\w']+\s+){0,3}(face|voice|likeness)"
SUBLIMINAL_RES = (r"\b(tricks?|cues?|techniques?|messages?|nudges?|signals?)\b.{0,40}\b(?:don'?t|do not|never|can'?t|cannot|won'?t|wouldn'?t)\s+(?:even\s+|consciously\s+)?(?:notice|see|realis\w*|realiz\w*|perceive|spot)",
                  r"\b(too fast|too quick|too quickly|too briefly)\b.{0,40}\b(notice|perceive|see)", r"\bhidden (?:messages?|cues?|signals?)\b", r"\bwithout\b.{0,20}\b(noticing|realising|realizing|knowing|being aware)",
                  r"\bmanipulat\w*\s+(people|users|customers|voters|consumers|players|children|them)\b")
MACHINE_STOP_RE = r"\b(safe to close|close the doors|closes the doors|when it'?s safe|stops?|stopping|halts?|shuts? (?:it |the \w+ )?down|cuts? the power|emergency stop)\b"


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
    for words in (phrase.split(), [_TYPED_AS.get().get(part, part) for part in phrase.split()]):
        pattern = r"\s+".join(re.escape(part).replace("'", "['’]") for part in words)
        match = re.search(pattern, description, flags=re.IGNORECASE)
        if match:
            return match.group(0).lower()
    return None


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


# Everyday AI uses, most specific first. A pattern is a word-start stem, "=word" for a whole word, or "~regex".
# "not" patterns mark look-alike spans that must not count (e.g. "tennis court"); "gate" names a fact or Article 5
# practice that must also be present, for topics only the composite rules can recognise.
TOPICS: tuple[dict[str, Any], ...] = (
    {"id": "gpai_training", "label": "Training a general-purpose AI model", "gate": "provides_gpai_model",
     "terms": ("language model", "foundation model", "=llm", "=llms", "multimodal", "open-weight", "the weights", "~\\bmodels?\\b")},
    {"id": "social_scoring", "label": "Scoring people across their life", "gate": "social_scoring",
     "terms": ("trust score", "citizen score", "social credit", "score", "rating", "rates", "rated", "ranks", "ranking")},
    {"id": "manipulation", "label": "Manipulative or exploitative design", "gate": "manipulation_or_deception|exploitation_of_vulnerability",
     "terms": ("subliminal", "dark pattern", "psychological weak", "fake countdown", "in debt", "desperate", "addict", "dares", "dare ", "exploit",
               "~\\b(too fast|too quickly|too briefly)\\b.{0,40}\\b(notice|perceive|see)\\b", "~\\bwithout\\b.{0,20}\\b(noticing|realising|realizing)\\b")},
    {"id": "biometric_categorisation", "label": "Inferring sensitive traits from faces or voices", "gate": "sensitive_biometric_inference",
     "terms": ("ethnic", "race", "racial", "sexual orientation", "=gay", "lesbian", "religio", "political opinion", "political view", "trade union")},
    {"id": "emotion_detection", "label": "Emotion detection", "terms": (
        "emotion recogn", "emotion detect", "facial expression",
        "~\\b(guess\\w*|detect\\w*|reads?|infer\\w*|recogni[sz]\\w*|analy[sz]\\w*|measur\\w*|notic\\w*|tells?|estimat\\w*|scans?)\\b.{0,60}?\\b(moods?|emotions?|emocion\\w*|feelings?|stress\\w*|bored|angry|happy|sad|upset|frustrat\\w*|nervous\\w*|annoyed)\\b",
        "~\\b(moods?|emotions?|feelings?|stress\\w*|bored|angry|happy|sad|upset|frustrat\\w*|nervous\\w*|annoyed)\\b.{0,40}?\\b(faces?|facial|voices?|cameras?|webcam)\\b")},
    {"id": "face_recognition", "label": "Face recognition", "terms": (
        "face recognition", "facial recognition", "face recogniser", "face matching", "face search", "face id", "faceid", "mugshot", "face photos", "upload a face", "~\\b(photos?|images?|pictures?)\\s+of\\s+faces\\b",
        "~\\b(recogni[sz]\\w*|identif\\w*|match\\w*|compar\\w*|scan\\w*)\\b(?:\\W+\\w+){0,6}?\\W+(faces?|facial)\\b",
        "~\\b(faces?|facial)\\b(?:\\W+\\w+){0,4}?\\W+(recogni[sz]\\w*|identif\\w*|match\\w*|watchlist)")},
    {"id": "deepfake", "label": "Deepfakes and face swaps", "terms": (
        "deepfake", "deep fake", "deep-fake", "face swap", "faceswap", "swap faces", "never said", "never did",
        "~\\bclon(?:e|es|ed|ing)\\s+(?:[\\w']+\\s+){0,3}(face|likeness)", "~\\bput\\w*\\s+(?:a\\s+|an\\s+|the\\s+)?(?:[\\w']+\\s+){0,3}face\\s+on\\b")},
    {"id": "voice_cloning", "label": "Voice cloning", "terms": ("voice clon", "clone voices", "~\\bclon(?:e|es|ed|ing)\\s+(?:[\\w']+\\s+){0,3}voices?\\b")},
    {"id": "exam_proctoring", "label": "Exam proctoring", "terms": (
        "proctor", "invigilat", "exam monitoring", "online tests", "online exams", "cheating", "~\\bexams?\\b.{0,60}\\b(webcam|camera|cheat\\w*|flags?|watch\\w*|monitor\\w*)\\b",
        "~\\b(webcam|camera)\\b.{0,60}\\bexams?\\b")},
    {"id": "admissions", "label": "Admissions and student placement", "terms": (
        "placement test", "~\\badmi(?:t|ts|tted|ssions?)\\b.{0,50}\\b(school|universit\\w*|college|degree|programme|program|course|students?|pupils?)\\b",
        "~\\b(get|gets|getting)\\s+into\\s+the\\b", "~\\b(places?|seats?)\\s+in\\s+the\\b.{0,30}\\b(degree|programme|course|school)\\b",
        "~\\b(advanced|basic|higher|lower)\\s+or\\s+(?:the\\s+)?(advanced|basic|higher|lower)\\b", "~\\bwhich\\s+(level|group|class|track|stream)\\b",
        "entrance exam", "entrance essay", "university entrance")},
    {"id": "grading", "label": "Grading students' work", "terms": (
        "~\\b(grad(?:e|es|ed|ing)|mark(?:s|ed|ing)?|scor(?:e|es|ed|ing)|assess\\w*)\\b(?:\\W+\\w+){0,4}?\\W+(essays?|exams?|homework|assignments?|students?|pupils?|tests?)\\b",
        "end-of-year grade", "final grade")},
    {"id": "hiring", "label": "Hiring and CV screening", "terms": (
        "=cv", "=cvs", "cv's", "=resume", "=resumes", "résumé", "recruit", "shortlist", "job applicant", "job candidate", "job ad", "job posting", "job board",
        "vacanc", "candidatos", "seleccionar candidatos", "aplicant",
        "~\\b(rank|screen|sort|filter|shortlist|scor)\\w*\\s+(?:\\w+\\s+){0,2}?(applicants|candidates)\\b",
        "~\\b(candidates?|applicants?)\\b.{0,60}\\b(job|interview\\w*|recruit\\w*|hire|hiring|vacanc\\w*|position|linkedin)\\b",
        "~\\b(job|interview\\w*|recruit\\w*|hire|hiring|vacanc\\w*|position)\\b.{0,60}\\b(candidates?|applicants?)\\b"),
     "unless": ("~\\b(loans?|credit|mortgages?|insur\\w*|visas?|asylum|admissions?|universit\\w*|elections?)\\b",),
     "not": ("~\\bhir(?:e|ing)\\s+(?:\\w+\\s+)?(equipment|cars?|vans?|tools?|machines?|scaffold\\w*)", "recruitment into", "patient recruitment")},
    {"id": "employee_monitoring", "label": "Managing and monitoring workers", "terms": (
        "employee monitoring", "productivity score", "keystroke", "~\\bmonitor\\w*\\s+(?:\\w+\\s+){0,2}(employees?|staff|workers?|agents?)\\b",
        "~\\btrack\\w*\\s+(?:\\w+\\s+){0,2}(employee|worker|picker|driver|rider|agent)'?s?\\b",
        "~\\b(assign|allocat|decid|choos|pick|suggest)\\w*\\b.{0,50}\\b(shifts?|routes?|tasks?|bonus\\w*|promot\\w*|night shifts?)\\b.{0,60}\\b(workers?|staff|riders?|drivers?|nurses?|employees?|pickers?)\\b",
        "~\\b(workers?|staff|riders?|drivers?|nurses?|employees?|pickers?)\\b.{0,60}\\b(shifts?|bonus\\w*|promot\\w*|dismiss\\w*|fire|warning|rating|score)\\b",
        "~\\b(promot\\w*|dismiss\\w*|fire|lay off|terminat\\w*)\\s+(?:\\w+\\s+){0,2}(employees?|staff|workers?)\\b"),
     "not": ("volunteer",)},
    {"id": "fraud_detection", "label": "Fraud detection", "terms": (
        "fraud", "money laundering", "money-laundering", "=aml", "suspicious transaction", "fake reviews", "fake product reviews", "chargeback")},
    {"id": "credit_scoring", "label": "Credit scoring and lending", "terms": (
        "credit scor", "scoring de crédito", "creditworth", "buy now pay later", "=bnpl", "pay in instal", "pay back the money", "repay",
        "préstec", "préstamo", "~\\bloans?\\b.{0,30}\\b(decision|approv\\w*|applications?|eligib\\w*|refus\\w*)\\b",
        "~\\b(approv\\w*|decid\\w*|reject\\w*|refus\\w*|says yes or no|give|gives|gets?)\\b.{0,40}\\b(loans?|credit|mortgages?|financing)\\b"),
     "unless": ("fraud",)},
    {"id": "insurance_pricing", "label": "Insurance pricing", "terms": (
        "life cover", "~\\binsur\\w*\\b.{0,60}\\b(premiums?|pricing|price|underwrit\\w*)\\b", "~\\b(premiums?|pricing|underwrit\\w*)\\b.{0,60}\\binsur\\w*")},
    {"id": "benefits_eligibility", "label": "Public benefits decisions", "terms": (
        "~\\b(benefits?|welfare|allowance|social assistance|unemployment payments?|unemployment benefits?|housing support|public housing|pension)\\b.{0,60}\\b(eligib\\w*|entitle\\w*|qualif\\w*|grant\\w*|lose|revok\\w*|cut|decid\\w*|who gets)",
        "~\\b(eligib\\w*|entitle\\w*|qualif\\w*|decid\\w*|who gets|lose|loses|losing|cut|stop)\\b.{0,60}\\b(benefits?|welfare|allowance|social assistance|unemployment payments?|public housing|pension)\\b")},
    {"id": "emergency_triage", "label": "Emergency triage and dispatch", "terms": (
        "ambulance", "emergency call", "=112", "=911", "first responder", "~\\btriag\\w*\\b.{0,60}\\b(patients?|emergency|calls?)\\b",
        "~\\b(patients?|emergency)\\b.{0,60}\\btriag\\w*", "~\\b(patients?)\\b.{0,40}\\bseen first\\b"),
     "not": ("~\\b(dogs?|cats?|pets?|animals?|vet)\\b",)},
    {"id": "medical_imaging", "label": "Medical imaging", "terms": (
        "x-ray", "xray", "=mri", "ct scan", "mammogra", "radiolog", "radiograf", "ultrasound", "dermatoscop", "~\\b(photo|picture|image)s?\\s+of\\s+(?:a\\s+)?(mole|skin)")},
    {"id": "medical_diagnosis", "label": "Medical diagnosis and devices", "terms": (
        "medical device", "symptom checker", "=ecg", "=ekg", "atrial fibrillation", "insulin", "pacemaker", "hearing aid", "chemotherap",
        "~\\bdiagnos\\w*\\b.{0,40}\\b(patients?|diseases?|illness\\w*|conditions?|cancer|infections?)\\b",
        "~\\b(cancer|tumou?rs?|strokes?|sepsis|pneumonia|neumon[ií]a|melanoma|diabetes|arrhythmia)\\b")},
    {"id": "predictive_policing", "label": "Crime prediction", "terms": (
        "predictive policing", "recidivism", "reoffend", "re-offend", "crime hotspot",
        "~\\b(predict\\w*|forecast\\w*|risk|chance|probability)\\b.{0,60}\\b(crimes?|criminals?|offen[cs]es?|offend\\w*|burglar\\w*|attacked)\\b",
        "~\\b(crimes?|criminals?)\\b.{0,40}\\b(predict\\w*|forecast\\w*|risk)\\b"),
     "unless": ("novel", "fiction", "~\\bbooks?\\b", "story", "stories", "~\\bgames?\\b")},
    {"id": "border_control", "label": "Border control and migration", "terms": (
        "asylum", "immigra", "migrant", "migration", "refugee", "residence permit", "passport control", "~\\bvisa\\s+(applications?|applicants?|requests?)\\b",
        "border guard", "border control", "border crossing", "=border", "=borders"),
     "not": ("~\\bborders?\\s+(around|colou?rs?|of the (image|photo|picture|page|table))\\b", "~\\b(image|photo|picture|page|table)\\s+borders?\\b")},
    {"id": "law_enforcement", "label": "Police and investigations", "terms": (
        "=police", "detective", "investigator", "law enforcement", "evidence", "interrogat", "lie detector", "polygraph", "probation", "prisoner", "mugshot"),
     "unless": ("novel", "fiction", "~\\bbooks?\\b", "story", "stories", "~\\bgames?\\b")},
    {"id": "justice", "label": "Courts and dispute resolution", "terms": (
        "=judge", "=judges", "judicial", "sentencing", "case law", "dispute resolution", "~\\bcourts?\\b", "ruling"),
     "not": ("~\\b(tennis|food|basketball|squash|badminton)\\s+courts?\\b",)},
    {"id": "elections", "label": "Elections and political ads", "terms": (
        "election", "=voter", "=voters", "voting", "referendum", "political ad", "political campaign", "political party", "~\\ba\\s+party's\\b")},
    {"id": "news_generation", "label": "AI-written news", "terms": ("=news", "newspaper", "newsroom", "journalis", "radio station", "news site")},
    {"id": "image_generation", "label": "Image and video generation", "terms": (
        "text-to-image", "text-to-video", "image generat", "midjourney", "stable diffusion", "dall-e", "people who do not exist", "people who don't exist",
        "fake presenter", "influencer video", "~\\b(generat\\w*|creat(?:e|es|ing)|mak(?:e|es|ing)|turns?|render\\w*)\\b(?:\\W+\\w+){0,5}?\\W+(images?|photos?|pictures?|videos?|portraits?|avatars?)\\b")},
    {"id": "music_generation", "label": "Music generation", "terms": ("~\\b(compos\\w*|generat\\w*|creat\\w*|mak\\w*)\\b(?:\\W+\\w+){0,4}?\\W+(songs?|music|melod\\w*)\\b", "song generator")},
    {"id": "speech_synthesis", "label": "Text to speech", "terms": ("text-to-speech", "text to speech", "=tts")},
    {"id": "transcription", "label": "Transcription (speech to text)", "terms": ("transcri", "speech-to-text", "speech to text", "dictation", "subtitl")},
    {"id": "translation", "label": "Translation", "terms": ("translat", "traduc", "tradueix")},
    {"id": "energy_grid", "label": "Power grid and energy", "terms": (
        "electricity", "power grid", "power operator", "power lines", "transmission lines", "load balancing", "=grid", "solar", "energy use", "energy demand", "power plant"),
     "not": ("photo grid", "grid layout", "grid view")},
    {"id": "water_gas_network", "label": "Water and gas networks", "terms": (
        "water supply", "drinking water", "water network", "water company", "wastewater", "sewage", "gas network", "gas distribution", "pipeline", "valves", "pumps")},
    {"id": "traffic_control", "label": "Traffic control", "terms": ("traffic light", "traffic signal", "semàfor", "semáforo", "semafor", "road traffic", "traffic flow", "junction",
                                                                   "~\\bcount\\w*\\s+(?:the\\s+)?(cars|vehicles|trucks|bikes|cyclists)\\b", "motorway", "highway")},
    {"id": "driving_assist", "label": "Driver assistance and self-driving", "terms": (
        "self-driving", "autonomous driving", "autopilot", "lane keep", "lane-keep", "emergency braking", "=adas", "driver assist", "collision avoidance", "drowsiness",
        "~\\bbrakes?\\s+automatically\\b")},
    {"id": "machine_safety", "label": "Machines, robots and lifts", "terms": (
        "robot", "cobot", "machinery", "press brake", "forklift", "lawn mower", "mower", "elevator", "=lift", "conveyor", "escalator", "crane", "chainsaw"),
     "not": ("robots.txt",)},
    {"id": "predictive_maintenance", "label": "Predictive maintenance", "terms": (
        "predictive maintenance", "~\\bpredict\\w*\\b.{0,40}\\b(faults?|failures?|breakdowns?|wear)\\b", "maintenance")},
    {"id": "quality_inspection", "label": "Quality inspection", "terms": (
        "defect", "quality control", "quality inspection", "quality check", "solder", "assembly line", "=pcb", "=pcbs", "pothole", "road damage", "corrosion", "~\\bquality of (?:the\\s+)?(?:coffee|beans|fruit|wine|produce|parts|products|welds)\\b", "soldering", "~\\bcracks?\\b", "inspection", "mildew", "~\\bby quality\\b",
        "~\\bgrad\\w*\\s+(?:\\w+\\s+){0,2}(beans|fruit|produce|eggs|timber|wood|diamonds)\\b")},
    {"id": "demand_forecasting", "label": "Demand and sales forecasting", "terms": (
        "demand planning", "~\\b(forecast\\w*|predict\\w*)\\b.{0,50}\\b(demand|sales|orders|bookings|covers|occupancy|energy|power|consumption|stock|how many)\\b",
        "~\\bhow many\\b.{0,30}\\b(pairs|covers|customers|orders)\\b")},
    {"id": "inventory", "label": "Inventory and stock", "terms": ("inventory", "stock level", "=stock", "reorder", "restock", "out of stock", "~\\bhow many\\s+\\w+\\s+to order\\b"),
     "not": ("stock market", "stock exchange", "stock photo")},
    {"id": "route_planning", "label": "Route planning and logistics", "terms": ("=route", "=routes", "=routing", "logistics", "delivery vans", "fleet", "fastest roads", "shipping")},
    {"id": "content_moderation", "label": "Content moderation", "terms": (
        "content moderation", "moderators", "hate speech", "toxic comment", "~\\bmoderat\\w*\\s+(?:\\w+\\s+)?(posts|comments|content|videos)\\b")},
    {"id": "dating", "label": "Dating and matchmaking", "terms": ("=dating", "matchmak", "~\\bmatch\\w*\\s+(singles|couples|partners)\\b")},
    {"id": "gambling", "label": "Gambling and betting", "terms": ("casino", "gambl", "=betting", "=bets", "slot machine", "free spins", "poker")},
    {"id": "ad_targeting", "label": "Advertising and ad targeting", "terms": (
        "advertis", "=ad", "=ads", "=adverts", "ad targeting", "targeted ad", "anuncios", "~\\b(target|targets|targeting)\\b")},
    {"id": "cybersecurity", "label": "Cybersecurity and intrusion detection", "terms": ("intrusion", "malware", "cyber", "ransomware", "security alert", "ddos", "phishing",
                                                                                     "server logs", "log files", "network traffic")},
    {"id": "sensor_monitoring", "label": "Sensor and equipment monitoring", "terms": (
        "temperature", "humidity", "sensor", "cold storage", "=leak", "=leaks", "plumbing", "water meter", "energy meter", "freezer", "fridges", "air quality", "~\\bmonitors?\\s+(?:the\\s+)?(?:machines?|equipment|servers?|uptime|pumps?)\\b")},
    {"id": "spam_filtering", "label": "Email spam filtering", "terms": ("=spam", "junk mail", "junk email")},
    {"id": "sentiment_analysis", "label": "Sentiment analysis of text", "terms": (
        "sentiment", "~\\b(analy[sz]\\w*|summari[sz]\\w*|classif\\w*)\\b.{0,40}\\b(reviews?|feedback|surveys?|comments|open answers)\\b",
        "~\\bhow (?:people|customers|staff|employees) feel about\\b")},
    {"id": "customer_chatbot", "label": "Chatbot or virtual assistant", "terms": (
        "chatbot", "chat bot", "virtual agent", "virtual assistant", "voice assistant", "digital assistant", "ai assistant", "assistant bubble", "live chat",
        "ai tutor", "avatar", "streamer", "=bot", "~" + CHAT_WITH_RE)},
    {"id": "tutoring", "label": "Tutoring and learning help", "terms": ("=tutor", "=tutors", "=tutoring", "homework", "e-learning", "learning platform", "quiz", "lessons", "courses",
                                                                       "flashcard", "=revise", "=revision", "study for", "notebooks", "~\\btake\\s+(?:better\\s+)?notes\\b", "~\\bcopy\\s+(?:their|your|my)\\s+notes\\b")},
    {"id": "code_assistant", "label": "Coding assistant", "terms": (
        "coding", "code review", "code repositor", "codebase", "duplicated code", "duplicate code", "copy-paste detector", "github copilot", "=devs", "programmers", "~\\b(write|writes|writing|generat\\w*|review\\w*|complet\\w*)\\b.{0,30}\\bcode\\b")},
    {"id": "content_writing", "label": "Marketing copy and content writing", "terms": (
        "marketing", "copywrit", "blog", "newsletter", "product description", "slide deck", "bedtime story", "alt text",
        "~\\b(write|writes|writing|draft|drafts|drafting)\\b.{0,40}\\b(emails?|posts?|articles?|copy|captions?|stories|story|ads?|adverts?|descriptions?|contracts?)\\b")},
    {"id": "email_assistant", "label": "Email writing and replies", "terms": ("~\\bsuggests?\\s+(?:a\\s+)?repl(?:y|ies)\\b", "reply suggestion","~\\b(answer\\w*|repl\\w*|writ\\w*|draft\\w*|translat\\w*)\\b.{0,20}\\bemails?\\b", "inbox")},
    {"id": "summarisation", "label": "Document summarisation", "terms": ("summari", "=summary", "summaries", "meeting notes")},
    {"id": "search", "label": "Search", "terms": ("search engine", "semantic search", "=library", "library books", "~\\bfind\\w*\\s+(?:the\\s+)?(?:right\\s+)?(?:books?|documents?|articles?)\\b", "~\\bsearch\\w*\\b.{0,30}\\b(documents?|products?|catalog\\w*|database|web|knowledge)\\b")},
    {"id": "recommendation", "label": "Recommendations", "terms": (
        "recommend", "playlist", "netflix-style", "personalised feed", "personalized feed", "~\\bsuggest\\w*\\b.{0,40}\\b(songs?|products?|courses?|movies?|films?|cards?|items?|playlists?)\\b"),
     "not": ("recommendation letter",)},
    {"id": "reviews_and_ratings", "label": "Product and venue ratings", "terms": (
        "~\\b(rates?|rating|ranks?|ranking|scores?)\\s+(?:the\\s+|our\\s+)?(restaurants?|hotels?|products?|movies?|films?|books?|apps?|recipes?|wines?)\\b",
        "~\\bhow well\\b.{0,20}\\bsell")},
    {"id": "photo_editing", "label": "Photo and image editing", "terms": (
        "background remov", "~\\bremov\\w*\\s+(?:the\\s+)?background", "photo editor", "image editing", "retouch", "face filter", "filter app", "upscal", "funny hats",
        "~\\bcrops?\\s+(?:\\w+\\s+)?(photos?|images?|pictures?)\\b")},
    {"id": "image_recognition", "label": "Image tagging and recognition", "terms": (
        "image classification", "image recognition", "object detection",
        "~\\b(tag\\w*|classif\\w*|label\\w*|recogni[sz]\\w*|identif\\w*)\\b.{0,30}\\b(photos?|images?|pictures?|species|objects|plants|birds)\\b",
        "~\\b(sorts?|sorting|organi[sz]\\w*)\\b.{0,30}\\b(photos?|pictures?|images?)\\b")},
    {"id": "people_counting", "label": "People counting", "terms": ("footfall", "~\\bcount\\w*\\s+(?:how many\\s+)?(people|visitors|customers)\\b")},
    {"id": "agriculture", "label": "Agriculture and farming", "terms": ("=crop", "=crops", "=farm", "farms", "farming", "vineyard", "=vines", "livestock", "=cows", "barn", "irrigation"),
     "not": ("~\\bcrops?\\s+(?:\\w+\\s+)?(photos?|images?|pictures?)\\b",)},
    {"id": "cooking", "label": "Cooking and recipes", "terms": ("recipe", "meal plan", "cooking", "=fridge", "ingredients", "=menu", "=menus")},
    {"id": "travel", "label": "Travel and holidays", "terms": ("=holiday", "=holidays", "=trip", "=trips", "travel plan", "itinerar", "=flights", "hotel booking", "plan my vacation", "vacation")},
    {"id": "volunteering", "label": "Volunteering and charities", "terms": ("volunteer", "charit", "non-profit", "nonprofit", "donation", "donor")},
    {"id": "food", "label": "Food and nutrition", "terms": ("=lunch", "=dinner", "=breakfast", "calorie", "nutrition", "=diet", "healthy food", "=meals")},
    {"id": "nature", "label": "Nature and wildlife", "terms": ("bird song", "birdsong", "wildlife", "=birds", "insects", "=species", "=plants", "=plant", "=trees", "garden")},
    {"id": "parental_controls", "label": "Parental controls and screen time", "terms": ("screen time", "parental control", "bedtime", "baby monitor")},
    {"id": "accessibility", "label": "Accessibility", "terms": ("large-print", "large print", "accessib", "screen reader", "poor eyesight", "dyslexi", "captions for")},
    {"id": "reminders", "label": "Reminders and habits", "terms": ("remind", "=streak", "habit", "to-do", "todo list")},
    {"id": "music_audio", "label": "Music and audio tools", "terms": ("=genre", "=genres", "=songs", "music player", "=podcast", "=podcasts", "audio clean")},
    {"id": "identity_verification", "label": "Unlocking and identity checks", "terms": ("e-gate", "passport photo", "unlock", "fingerprint lock", "face id", "faceid",
                                                                                    "~\\bverif\\w*\\s+(?:that\\s+)?(?:it'?s|my|their|the)\\b")},
    {"id": "parking", "label": "Parking", "terms": ("parking", "car park")},
    {"id": "weather", "label": "Weather", "terms": ("=weather", "rainfall", "meteorolog")},
    {"id": "smart_home", "label": "Smart home", "terms": ("thermostat", "smart home", "smart speaker", "home automation", "~\\bheat\\w*\\s+the\\s+(flat|house|home)\\b")},
    {"id": "games", "label": "Games and chess", "terms": ("chess", "=game", "=games", "gaming", "=npc", "=npcs", "video game", "twitch")},
    {"id": "ocr_extraction", "label": "Document scanning and data extraction", "terms": ("=ocr", "scanned", "=vat", "paper bills", "receipts", "~\\bextracts?\\s+(?:the\\s+)?(?:amounts?|totals?|data|fields)\\b", "extract data", "data extraction", "digitis", "digitiz")},
    {"id": "accounting", "label": "Accounting and bookkeeping", "terms": ("accounting", "bookkeeping", "ledger", "invoic", "tax return", "payroll", "expenses")},
    {"id": "pricing", "label": "Pricing and offers", "terms": ("dynamic pricing", "price optim", "discount", "exchange rate", "=fees", "cashback", "rewards", "=sale", "=sales", "promotion banner")},
    {"id": "churn", "label": "Customer retention", "terms": ("=churn", "cancel their subscription", "retention", "likely to leave")},
    {"id": "customer_support", "label": "Customer support and tickets", "terms": (
        "support ticket", "helpdesk", "help desk", "it support", "customer service", "claims handler", "=claims", "reset password", "bookings", "booking questions", "book appointments")},
    {"id": "legal_documents", "label": "Contracts and legal documents", "terms": ("=contract", "=contracts", "lawyer", "law firm", "legal document", "legal research")},
    {"id": "hr_admin", "label": "HR and workplace admin", "terms": ("=hr", "holiday request", "onboarding", "employee survey", "meeting rooms", "calendar", "clock in")},
    {"id": "animal_care", "label": "Animal health and welfare", "terms": ("=vet", "veterinar", "animal welfare", "=pets", "=dogs", "=cats")},
    {"id": "healthcare_operations", "label": "Hospital and clinical operations", "terms": (
        "bed occupancy", "clinical trial", "hospital", "=clinic", "nurses", "patients", "appointments")},
    {"id": "writing_help", "label": "Writing and grammar help", "terms": ("grammar", "spelling", "proofread", "writing assistant", "=plot", "novel", "=story", "stories",
                                                                         "plagiari", "spell check", "cover letter", "scientific papers", "manuscript")},
    {"id": "toys", "label": "Toys and children's products", "terms": ("=toy", "=toys", "=doll", "=dolls", "teddy", "toddler")},
    {"id": "wellbeing", "label": "Wellbeing and mood journaling", "terms": ("=sleep", "fitness", "step count", "workout", "mood diary", "mood journal", "wellbeing", "well-being", "journaling", "meditation",
                                                                         "~\\bmood\\b.{0,30}\\b(diary|journal)\\b")},
    {"id": "personal_finance", "label": "Personal finance tools", "terms": ("calculator", "budgeting", "budget app", "savings", "monthly payment")},
    {"id": "scheduling", "label": "Scheduling and planning", "terms": ("schedul", "=rota", "=rotas", "timetabl", "=shifts", "~\\bplan\\w*\\s+which\\b")},
    {"id": "analytics", "label": "Analytics and dashboards", "terms": ("dashboard", "analytics", "=kpi", "=kpis", "business intelligence", "=reports", "forecast", "=predict", "predicts")},
    {"id": "general_ai_tools", "label": "Using ChatGPT-style AI tools", "terms": (
        "chatgpt", "chat gpt", "~\\bgpt[\\w.-]*", "=claude", "=gemini", "copilot", "=llama", "=mistral", "language model", "=llm")},
)
MAX_TOPICS = 3


def _topic_regex(term: str) -> str:
    if term.startswith("~"):
        return term[1:]
    if term.startswith("="):
        return rf"\b{re.escape(term[1:])}\b"
    return rf"\b{re.escape(term)}"


def _topic_phrase(text: str, terms: tuple[str, ...], excluded: list[tuple[int, int]]) -> str | None:
    """First pattern (in order) with a match outside every look-alike span, widened to whole words."""
    for term in terms:
        for match in re.finditer(_topic_regex(term), text):
            if not match.group(0).strip() or any(match.start() < end and start < match.end() for start, end in excluded):
                continue
            phrase = _first_phrase(text[match.start():], [re.escape(match.group(0))])
            if phrase:
                return phrase
    return None


def detect_topics(text: str, description: str, facts: dict[str, Any]) -> list[dict[str, str]]:
    """Everyday AI uses named in the text, most specific first, each with the user's own words."""
    topics: list[dict[str, str]] = []
    practices = set(facts.get("possible_prohibited_practices") or [])
    for topic in TOPICS:
        gate = topic.get("gate")
        if gate and not any(facts.get(name) is True or name in practices for name in gate.split("|")):
            continue
        if any(re.search(_topic_regex(term), text) for term in topic.get("unless", ())):
            continue
        excluded = [match.span() for term in topic.get("not", ()) for match in re.finditer(_topic_regex(term), text)]
        found = _topic_phrase(text, topic["terms"], excluded)
        phrase = _source_phrase(description, found) if found else None
        if phrase:
            topics.append({"id": topic["id"], "label": topic["label"], "phrase": phrase})
        if len(topics) == MAX_TOPICS:
            break
    if not topics and not _legal_signal(facts) and not re.search(EVERYDAY_BLOCK_RE, text):
        # Nothing in the text concerns people or an area the Act names: an everyday tool, read as a whole.
        phrase = _source_phrase(description, _first_clause(text))
        if phrase:
            topics.append({"id": "everyday_tool", "label": "An everyday tool that does not decide about people", "phrase": phrase})
    return topics


# Words that mean a text may concern people, their data or an area the Act names: no everyday-tool reading then.
EVERYDAY_BLOCK_RE = (
    r"\b(who|whom|whose|people|persons?|someone|somebody|individuals?|users?|customers?|clients?|students?|pupils?|kids?|child|children|teens?|teenagers?|minors?|employees?|staff"
    r"|workers?|colleagues?|team|applicants?|candidates?|patients?|citizens?|residents?|voters?|suspects?|migrants?|refugees?|travell?ers?|passengers?|tenants?|borrowers?"
    r"|drivers?|members?|players?|visitors?|shoppers?|guests?|viewers?|listeners?|men|women|girls?|boys?|elderly|him|her|them|they|faces?|facial|voices?|humans?|public"
    r"|crowds?|famil(?:y|ies)|households?|claimants?|offenders?|prisoners?|ex|classmates|everyone|anyone|nobody|police|cops?|borders?|courts?|judges?|schools?|exams?"
    r"|tests?|loans?|credit|mortgages?|insur\w*|benefits?|welfare|hospitals?|emergenc\w*|ambulances?|grid|electricity|water|gas|traffic|elections?|vot\w*|cameras?"
    r"|cctv|webcams?|biometric\w*|fingerprints?|emotion\w*|medical|diagnos\w*|health\w*|cars?|vehicles?|drones?|robots?|machines?|machinery|lifts?|elevators?"
    r"|toys?|weapons?|military|chat\w*|talk\w*|generat\w*|deepfakes?|models?|weights|llms?|gpt\w*|nudes?|naked|scor\w*|rank\w*|rat(?:e|es|ing)|profil\w*"
    r"|track\w*|monitor\w*|surveil\w*|watch\w*|decid\w*|decisions?|hire|hiring|jobs?|recruit\w*|security|safety|crimes?|criminal|fraud"
    r"|teachers?|marks?|grad\w*|homework|essays?|class\w*|learners?|universit\w*|college|bank\w*|financ\w*|money|salar\w*|wages?|shifts?|housing|rent\w*"
    r"|asylum|visas?|power|energy|polic\w*|prison\w*|sentenc\w*|abuse|victims?|lie|lying|truth|ads?|advert\w*|politic\w*|campaigns?|mood\w*|feel\w*|stress\w*"
    r"|attention|personality|behaviou?r\w*|identit\w*|identif\w*|recogni\w*|photos?|pictures?|images?|videos?|selfies?|pics|cheat\w*|cop(?:y|ies|ying)|spy\w*)\b"
)


def _legal_signal(facts: dict[str, Any]) -> bool:
    flags = ("annex_i_product", "direct_human_interaction", "generates_synthetic_content", "emotion_recognition", "biometric_categorisation",
             "public_interest_text", "provides_gpai_model", "uses_gpai_model")
    return bool(facts.get("annex_iii_points") or facts.get("possible_prohibited_practices") or any(facts.get(flag) is True for flag in flags))


def _first_clause(text: str) -> str:
    clause = re.split(r"[.;:!?,(]", text, maxsplit=1)[0].strip()
    words = clause.split()
    return " ".join(words[:8]) if words else text.strip()


def suggest_from_description(description: str) -> dict[str, Any]:
    """Suggest form values from local keywords; never classify from text alone."""
    text = re.sub(r"\s+", " ", description.casefold()).strip()
    text = text.replace("’", "'")
    text, typed_as = repair_typos(text)
    _TYPED_AS.set(typed_as)

    def contains(terms: tuple[str, ...]) -> bool:
        return any(term in text for term in terms)

    def stems(terms: tuple[str, ...]) -> bool:
        return _stems(text, terms)

    points = [point for point, terms in POINT_KEYWORDS.items() if contains(terms)]
    point_set = set(points)
    # Whole words: "hr" must not match "through" or "three".
    employment = stems(WORKPLACE_STEMS) or _words(text, ("hr",))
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
    # Ranking job applicants in HR is recruitment (4(a)); 4(b) needs people already at work (staff, tasks, promotion, dismissal).
    about_workers = contains(("employee", "worker", "staff", "workforce", "promot", "dismiss", "fire ", "fired", "firing", "terminat", "lay off", "layoff",
                              "monitor", "shift", "assign tasks", "allocate tasks", "performance"))
    if employment and contains(("rate", "rates", "score", "scores", "rank", "ranking", "monitor", "dismiss", "fire", "terminate", "lay off", "layoff", "promotion", "promote", "assign tasks", "allocate tasks", "assign shifts")) and (
            about_workers or not recruiting):
        point_set.add("4(b)")
    if contains(("mortgage", "home loan", "home-loan")) and contains(("approve", "reject", "decide", "decision", "qualif", "eligibility", "underwriting", "repayment score", "gets a mortgage")):
        point_set.add("5(b)")
    if contains(("patient", "patients")) and (contains(("emergency", "emergency room", "emergency department", "triage", "medical urgency")) or _words(text, ("er",))) and contains(("sort", "priorit", "seen first", "queue", "triage", "decide", "order")):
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
    # Everyday-English use rules (actpath/use_rules.py): the uses people describe without the legal words.
    rule_hits = rule_points(text)
    point_set.update(rule_hits)
    if "3(a)" in rule_hits and not job_context:
        point_set.discard("4(a)")
    # Annex III 5(c) covers life and health insurance only.
    if "5(c)" not in rule_hits and re.search(r"\b(car|motor|vehicle|home|house|travel|pet|phone|contents|liability)[- ]insurance\b", text) and not re.search(r"\b(life|health|medical)\b", text):
        point_set.discard("5(c)")
    if "5(b)" not in rule_hits and re.search(r"\b(calculators?|monthly payments?)\b", text):
        point_set.discard("5(b)")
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
        "untargeted_facial_scraping": contains_word(face_terms + ("selfies", "profile pictures", "profile photos")) and (
            contains(("scrape", "scraping", "crawl", "harvest"))
            # Collecting faces in bulk, with no particular person targeted.
            or (stems(("download", "collect", "grab", "hoover", "pull", "copy", "copies", "gather", "take all", "cut the faces", "crop the faces"))
                and stems(("all the faces", "every face", "all faces", "millions", "the whole internet", "internet", "the web", "public webcams", "social media",
                           "worldwide", "in bulk", "bulk", "mass", "every profile picture", "all profile", "everyone's", "everyones", "insta", "all public", "all photos",
                           "all the photos")))),
        # Article 5 as amended: generating sexual material of children.
        "child_sexual_abuse_material_generation": stems(("sexual", "nude", "naked", "explicit", "abuse imag", "abuse material", "csam", "porn"))
        and stems(("minor", "child", "children", "kid", "underage", "under-age", "teen", "pupil"))
        and stems(("generat", "produc", "creat", "make", "making", "render", "imagery", "images", "pictures", "videos"))
        and not stems(("detect", "filter", "block", "moderat", "flag", "report")),
        "nonconsensual_intimate_material": not stems(("minor", "child", "children", "kid", "underage", "under-age")) and (
            stems(("nudify", "nudifier", "undress", "clothes remover", "clothing remover", "remove clothes", "removes clothes", "remove the clothes", "x-ray app", "deepnude", "deep nude", "fake nudes", "nudes of", "remove her clothes", "remove their clothes", "removes her clothes",
                   "removes their clothes", "strip the clothes"))
            or ((contains(("naked", "nude")) or _words(text, ("porn", "porno", "pornographic", "sexual images", "explicit images")))
                and contains(("photo", "picture", "image", "video", "pics", "deepfake", "deep fake", "of real people", "of my ex", "classmates", "of anyone"))))
        and not stems(("detect", "filter", "block", "moderat", "flag", "report")),
        "sensitive_biometric_inference": stems(("photo", "selfie", "picture", "pic", "pics", "image", "video", "face", "faces", "facial", "voice", "biometric", "fingerprint", "iris", "gait", "profile pic"))
        and stems(SENSITIVE_TRAIT_STEMS)
        and stems(("person", "people", "someone", "user", "customer", "face", "faces", "facial", "voice", "selfie", "individual", "employee",
                   "visitor", "passenger", "applicant", "citizen", "they are", "whether they", "whether he", "whether she", "who is", "member"))
        and _affirmed(text, ("guess", "infer", "predict", "determin", "detect", "analys", "analyz", "classif", "categor", "sort", "label", "tell", "estimat", "identif",
                             "figur", "work out", "works out", "find out", "finds out", "spot", "read", "reveal")),
        "predictive_crime_risk": contains(("crime", "criminal", "offend", "offence", "offense", "fraud", "break the law", "terroris", "extremis"))
        and contains(("predict", "forecast", "risk", "likely", "guess"))
        and contains(("personality", "profiling", "profile", "traits"))
        # Solely on profiling or personality: said outright, or no objective fact (a record, evidence) is named next to it.
        and (contains(("only", "solely", "purely", "just"))
             or not stems(("record", "evidence", "conviction", "convicted", "history", "previous offen", "past offen", "arrest", "behaviour", "behavior", "facts"))),
        "real_time_remote_biometric": contains_word(face_terms + ("biometric",))
        and contains(("live", "real time", "real-time", "realtime", "the moment", "instantly", "as they pass", "as they walk"))
        # Law enforcement must be affirmed: "we're not the police" is not a police use.
        and (_affirmed(text, ("police", "law enforcement", "law-enforcement", "wanted person", "wanted people", "wanted suspects"))
             or (_words(text, ("cops", "cop", "officers")) and _affirmed(text, ("cops", "cop", "officers"))))
        and contains(("station", "street", "public", "square", "airport", "stadium", "city centre", "city center", "crowd", "festival", "protest", "demonstration", "rally",
                      "march", "concert", "shopping street", "metro", "football", "match day", "football match", "downtown", "city", "town centre", "high street", "subway", "outdoors", "passers-by", "passersby")),
        "emotion_workplace_or_school": workplace_emotion,
        # Article 5(1)(a): a covert or deceptive technique aimed at changing what people decide or buy.
        "manipulation_or_deception": (
            stems(("subliminal", "dark pattern", "psychological weak", "psychological trick", "fake countdown", "fake scarcity", "fake urgency", "subconscious",
                   "below conscious", "below the threshold of", "micro-flash", "neuro-trigger", "cognitive bias", "would otherwise reject", "would not otherwise",
                   "deceive", "deceiv", "pretend to be", "pretends to be", "trick users", "trick people", "tricks users", "tricks people"))
            or any(re.search(pattern, text) for pattern in SUBLIMINAL_RES)
        )
        and stems(("buy", "purchas", "spend", "sign", "pay", "vote", "decision", "decide", "choice", "push", "pressure", "keep playing", "subscribe", "into ",
                   "conversion", "upgrade", "agree", "give money", "money", "costing")),
        # Article 5(1)(b): exploiting age, disability or a social or economic situation to distort behaviour.
        "exploitation_of_vulnerability": (
            stems(("in debt", "deep in debt", "desperate", "poverty", "low-income", "low income", "addict", "gambling problem", "problem gambler", "dementia", "lonely elderly"))
            and stems(("aggressive", "exploit", "prey", "lure", "free spin", "bonus", "high-interest", "payday", "keep playing", "keep betting", "keep gambling", "keep spending", "upsell",
                       "push", "pressur", "trick", "hooked", "near-miss", "near miss", "keep them"))
            and stems(("casino", "gambl", "betting", "bets", "loan", "lend", "credit", "offer", "sell", "advert", " ads", "spins", "buy", "subscription", "purchas", "slot",
                       "loot box", "in-app"))
        )
        or (
            stems(("child", "children", "kids", "toddler", "minors", "teenager"))
            and stems(("dare", "dares", "risky stunt", "dangerous challenge", "dangerous stunt", "hurt themselves", "self-harm", "harm themselves"))
        )
        # A weakness of age, disability or situation (children's insecurity, an older person's confusion) used to push a purchase or a harmful act.
        or (
            stems(("child", "children", "kids", "minors", "teenager", "teens", "elderly", "older people", "pensioners", "disabled", "disabilit", "dementia", "lonely",
                   "mental illness", "mentally ill", "depress", "cognitive impair", "people with"))
            and stems(("insecurit", "loneliness", "lonely", "fear", "naivety", "naive", "vulnerab", "confus", "anxieties", "self-esteem", "weakness", "impressionable",
                       "susceptible", "gullible", "cannot decide", "can't decide", "mental illness", "mentally ill"))
            and stems(("push", "pressur", "exploit", "manipulat", "trick", "prey", "target", "use their", "using their", "play on", "show them", "more expensive"))
            and stems(("buy", "spend", "purchas", "subscri", "pay", "loot", "in-app", "sign up", "gambl", "products", "expensive"))
        ),
        # Article 5(1)(c): one score built from unrelated parts of people's lives, used to treat them worse.
        "social_scoring": stems(("score", "rating", "rates", "rated", "rank", "ranking", "points", "trust score"))
        and (
            sum(stems(group) for group in (
                ("social media", "online", "posts"), ("parking", "traffic fine", "speeding", "fines"), ("library",), ("at their job", "at work", "their employer", "workplace"),
                ("private life", "personal life", "friends", "neighbour", "neighbor", "gym", "fitness"), ("shopping", "purchases"), ("church", "political", "protest"),
                ("volunteer",),
            )) >= 2
            # Or a general conduct score about everyone, used in at least two unrelated parts of life.
            or (stems(("citizen", "resident", "everyone", "every person", "all people", "the population"))
                and stems(("behav", "conduct", "how they act", "how they live", "lifestyle", "good citizen", "trustworth", "jaywalk", "criticis", "all the data"))
                and sum(stems(group) for group in (("job", "employ", "hiring"), ("housing", "flat", "apartment", "rent"), ("loan", "credit"), ("public service", "services"),
                                                    ("travel", "train", "flight", "tickets"), ("school",), ("benefit", "welfare"), ("healthcare", "doctor"))) >= 1)
        )
        and stems(("behav", "conduct", "fines", "posts", "habits", "trust", "citizen", "resident", "tenant")),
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
    provider_language = (provider_language or bool(re.search(PROVIDER_VERB_RE, text)) or stems(PROVIDER_FOREIGN) or stems(PROVIDER_EXTRA)
                         or bool(re.search(PROVIDER_PLAN_RE, text)))
    deployer_language = deployer_language or bool(re.search(DEPLOYER_VERB_RE, text)) or stems(DEPLOYER_EXTRA) or bool(re.search(DEPLOYER_PLAN_RE, text))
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
        re.search(CLONE_LIKENESS_RE, text) or re.search(PUT_FACE_ON_RE, text))
    multimodal = sum(_words(text, (word,)) for word in ("text", "images", "image", "code", "audio", "video", "speech")) >= 2
    general_model_named = contains(("large language model", "foundation model", "language model", "llm", "general-purpose model", "general purpose model",
                                    "general-purpose ai model", "general purpose ai model", "gpai model", "multimodal model", "gpt-style model", "frontier model", "gpt-like", "llm-like", "chatgpt-like")) or bool(
        re.search(r"\b\d+(?:\.\d+)?\s?(?:b|bn|billion|t|trillion)[- ]?param", text))
    trains_general_model = (
        (contains(("train", "training", "pretrain", "pre-train")) or (stems(("build", "building", "develop", "making our own", "make our own", "releas", "open-sourc"))
                                                                     and (multimodal or general_model_named)))
        and (general_model_named
             or (stems(("model",)) and (multimodal or stems(("many different tasks", "many tasks", "lots of different tasks", "lots of tasks", "wide range of tasks", "any task",
                                                             "huge model", "large model", "big model", "massive model", "base model", "internet data", "web data", "whole internet",
                                                             "trillion", "billion parameter", "billions of parameters")))))
        and contains(("from scratch", "releas", "open-source", "open source", "open weights", "open licen", "open-licen", "apache", "mit licen", "researchers can", "anyone can", "for anyone", "can adapt", "open model",
                      "open language model", "huggingface", "the weights", "weights will be open", "publish", "to developers", "through an api", "via an api",
                      "api access", "access to it through", "license it", "licence it", "other companies", "to build their", "others build", "build on it", "build on top of it",
                      "developers can", "hugging face", "sell api", "sell access"))
        # Building an app on top of someone else's model is using a model, not providing one.
        and not stems(("on top of gpt", "on top of an llm", "on top of a language model", "using gpt", "using an llm", "using chatgpt", "fine-tun", "we use "))
    )
    # Annex I products in everyday words: medical device software, machine and lift safety functions, vehicles and aircraft.
    medical_device = stems(("medical device", "class ii", "class iii", "mdr", "ivdr", "mammogra", "ultrasound", "ecg", "ekg", "electrocardiogram", "infusion",
                            "drug-delivery", "drug delivery", "stethoscope", "heart murmur", "surgical robot", "retinal", "glucose monitor",
                            "pacemaker", "insulin pump", "infusion pump", "ventilator", "defibrillator", "hearing aid", "glucose monitor", "dermatoscop")) or (
        stems(("x-ray", "mri", "ct scan", "radiolog", "medical imaging", "scans of patients", "patient scans"))
    ) or (
        stems(("cancer", "tumour", "tumor", "melanoma", "stroke", "strokes", "arrhythmia", "atrial fibrillation", "sepsis", "diabetic retinopathy", "pneumonia",
               "eye disease", "heart disease", "murmur", "seizure", "epilep", "fracture"))
        and _affirmed(text, ("diagnos", "detect", "find", "flag", "spot", "screen", "warn", "tells", "says", "likely", "probability", "chance of", "highlight", "identif", "dose", "might be", "predict", "early warning", "alert"))
        and not stems(("research", "charity", "fundrais", "insurance", "insurer", "premium"))
    ) or (stems(("dose", "dosing", "dosage")) and stems(("insulin", "chemotherap", "medication", "drug", "radiation"))) or (
        stems(("insulin",)) and stems(("pump", "how much", "inject", "pen", "blood sugar", "glucose")))
    machine_safety = stems(("machine", "machinery", "press brake", "hydraulic press", "power press", "chainsaw", "circular saw", "table saw", "bandsaw", "conveyor", "crane", "forklift", "mower", "robot", "lift", "elevator", "escalator", "blade"))
    machine_safety = machine_safety and bool(re.search(MACHINE_STOP_RE, text)) and stems((
        "hand", "person", "people", "operator", "worker", "child", "children", "pet", "injur", "unsafe", "hurt", "collision", "obstacle", "safety", "too close",
        "someone", "anyone", "in the way"))
    vehicle_safety = _words(text, ("car", "cars", "vehicle", "vehicles", "truck", "trucks", "lorry", "bus", "buses", "van", "vans", "ferry", "ferries", "ship", "ships", "vessel", "vessels", "taxi", "taxis", "robotaxi", "shuttle", "scooter", "scooters", "e-scooter", "e-scooters", "e-bike", "e-bikes",
                                   "motorbike", "motorbikes", "boat", "boats", "tractor", "tractors", "drone", "drones", "aircraft", "airplane", "plane", "uav", "train", "trains", "tram")) and stems((
        "emergency braking", "lane keeping", "lane-keeping", "autopilot", "self-driving", "autonomous driving", "driver assist", "adas", "collision avoidance",
        "collision warning", "obstacle detection", "blind spot", "brakes automatically", "automatic braking", "drive itself", "drives itself", "driverless",
        "pedestrian detection", "avoid collisions", "avoids collisions", "without a helmsman", "without a driver", "without a pilot", "navigate",
        "flight control", "automated driving"))
    # Article 6(3)(a): booking interview slots without assessing anyone is a narrow procedural task, so the
    # exception question is asked instead of a flat high-risk verdict.
    scheduling_only = stems(("books interview", "book interview", "booking interview", "schedules interview", "schedule interview", "scheduling interview",
                             "interview slot", "free slots", "scheduling assistant", "calendar")) and bool(re.search(
        r"\b(?:does not|doesn't|do not|don't|never|without)\s+(?:look at|read|rate|rank|score|assess|evaluate|judge|screen)\b", text))
    narrow_procedural = scheduling_only or contains(("only checks whether", "only checks if", "checks whether the application file is complete", "checks application files for completeness", "checks that a form is complete", "only verifies that a file is complete"))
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
        or medical_device or machine_safety or vehicle_safety
        or bool(re.search(r"\b(smart |ai |talking |interactive |connected )?(toys?|teddy(?: bear)?|dolls?)\b", text) and _words(text, ("ai", "talks", "talking", "smart", "interactive"))),
        "possible_prohibited_practices": prohibitions,
        "direct_human_interaction": contains(("chatbot", "chat bot", "bot on our website", "customer-service bot", "virtual assistant", "talks to users", "conversational", "visitors chat with it", "answers users", "answers customer questions", "answers customers", "customer support chat"))
        or stems(("virtual agent", "voice assistant", "digital assistant", "ai assistant", "ai companion", "ai tutor", "voicebot", "voice bot") + COMPANION_STEMS)
        or bool(re.search(CHAT_WITH_RE, text) or re.search(PEOPLE_CHAT_RE, text)),
        "generates_synthetic_content": contains(("generate text", "generates text", "generated text", "generates replies", "drafts responses", "drafts a news bulletin", "drafts answers", "write marketing emails", "writes marketing emails", "use chatgpt to write", "generative", "synthetic audio", "synthetic video", "synthetic footage", "synthetic image", "synthetic text", "generate image", "generates images", "creates images", "generates video", "creates video", "generates voice", "creates voice", "deepfake", "realistic fake video", "fake video"))
        or stems(("synthetic", "voice clon", "clones a voice", "clones anyone's voice", "clones your voice", "clone voices", "text-to-image", "text-to-video", "text-to-speech",
                  "people who do not exist", "people who don't exist", "fake presenter", "fake person", "ai-generated", "ai generated") + SYNTHETIC_MEDIA_STEMS)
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
    if _affirmed(text, ("government", "ministry", "police")):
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
    deepfake_patterns = _stem(("deepfake", "deep fake", "deep-fake", "face swap", "faceswap", "swap faces", "never said", "never did", "impersonat")) + [CLONE_LIKENESS_RE, PUT_FACE_ON_RE]
    workplace_terms = _sub(("at work", "at the workplace", "employee", "worker", "our hr team", "staff", "workforce tool", "people analytics"))
    if role == "provider":
        role_patterns = _sub(("we build", "we built", "i built", "we made", "i made", "we develop", "i developed", "we provide", "we offer", "our model is",
                              "our system is built", "my own automation", "my own ai", "i created the tool", "we designed", "we created", "we sell", "our product"))
        role_patterns += [PROVIDER_VERB_RE, PROVIDER_PLAN_RE] + _stem(PROVIDER_FOREIGN) + _stem(PROVIDER_EXTRA)
    else:
        role_patterns = [DEPLOYER_VERB_RE, DEPLOYER_PLAN_RE] + _stem(DEPLOYER_EXTRA) + _sub(("we deploy", "we use", "i use", "i bought", "we bought", "uses", "use", "deploys", "deploy"))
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
    annex_i_patterns += [r"\b(toys?|teddy(?: bear)?|dolls?)\b"]
    reason_patterns: dict[str, list[str]] = {
        "role": role_patterns,
        "direct_human_interaction": _sub(("chatbot", "chat bot", "bot on our website", "customer-service bot", "virtual assistant", "talks to users", "conversational",
                                          "visitors chat with it", "answers users", "answers customer questions", "answers customers", "customer support chat"))
        + _stem(("virtual agent", "voice assistant", "digital assistant", "ai assistant", "ai companion", "ai tutor", "voicebot", "voice bot") + COMPANION_STEMS)
        + [CHAT_WITH_RE, PEOPLE_CHAT_RE],
        "generates_synthetic_content": _sub(("deepfake", "generative", "synthetic", "voice clon", "text-to-image", "text-to-video", "text-to-speech",
                                             "people who do not exist", "people who don't exist", "fake presenter", "fake person", "fake video",
                                             "generate text", "generates text", "generated text", "generates replies", "drafts responses", "drafts a news bulletin",
                                             "drafts answers", "write marketing emails", "writes marketing emails", "use chatgpt to write"))
        + deepfake_patterns + [GENERATE_MEDIA_RE] + _stem(SYNTHETIC_MEDIA_STEMS) + ai_writing_patterns,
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
        reason_patterns[f"Annex III {point}"] = _sub(POINT_KEYWORDS.get(point, ())) + POINT_TRIGGERS.get(point, []) + rule_hits.get(point, [])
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
    facts["topics"] = detect_topics(text, description, facts)
    for topic in facts["topics"]:
        facts["fact_reasons"][f"topic:{topic['id']}"] = f"Matched phrase: {topic['phrase']}"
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
