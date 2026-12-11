"""Deterministic concept normaliser for plain-English intake descriptions.

Maps everyday words and short phrases to canonical concept tokens (``#STUDENT``, ``#CHEAT``,
``#MONITOR`` ...) so that "an AI that watches kids don't copy" and "proctoring software that flags
students cheating in exams" share features. Pure Python, no model download, no network.

Pipeline: lower-case, expand contractions, tokenise, light suffix stemming, typo repair against the
known vocabulary (edit distance 1), then greedy longest-phrase lookup in the concept lexicon.
Negation words are dropped on purpose: "make sure kids don't copy" describes the same system as
"catch kids copying", so matching is negation-insensitive. Legal conclusions are never drawn here.
"""

from __future__ import annotations

import re
from functools import lru_cache

# ---------------------------------------------------------------------------------------------
# Concept lexicon, by domain. Keys are concept names; values are surface forms (words or phrases).
# A surface form may appear under several concepts (e.g. "kids" is both a student and a minor).
# ---------------------------------------------------------------------------------------------
LEXICON: dict[str, tuple[str, ...]] = {
    # --- education ---
    "STUDENT": (
        "student", "pupil", "kid", "child", "children", "teen", "teenager", "schoolkid", "schoolchild",
        "schoolchildren", "learner", "undergrad", "undergraduate", "candidate sitting", "trainee", "apprentice",
        "class", "classroom", "freshman", "sixth former", "school kid", "test taker", "exam taker",
        "kiddo", "youngster", "scholar", "exam candidate", "course participant", "schoolgirl", "schoolboy", "graduate student", "postgrad", "examinee",
    ),
    "SCHOOL": (
        "school", "college", "university", "uni", "academy", "campus", "faculty", "kindergarten", "nursery",
        "secondary school", "primary school", "high school", "grammar school", "vocational", "training centre",
        "training center", "bootcamp", "education", "educational", "tutoring", "course", "curriculum",
        "degree", "programme", "program", "mba", "master", "masters", "phd", "doctorate", "bachelor", "medicine degree", "law degree",
    ),
    "EXAM": (
        "exam", "examination", "test", "quiz", "assessment", "finals", "midterm", "online exam", "remote exam",
        "entrance exam", "certification exam", "driving theory test", "coursework", "assignment", "homework",
        "essay", "thesis", "dissertation",
        "test paper", "exam paper", "oral exam", "practical exam", "sat", "gcse", "a level", "baccalaureate", "bar exam", "entrance test", "placement test",
    ),
    "CHEAT": (
        "cheat", "cheating", "copy", "crib", "plagiarise", "plagiarize", "plagiarism", "dishonest", "collude",
        "collusion", "look at notes", "peek", "copy off", "copy from", "ghostwrite", "ghostwriter", "contract cheat",
        "unauthorised help", "unauthorized help", "misconduct", "phone under the desk", "second screen",
        "cheater", "sneak a look", "crib sheet", "cheat sheet", "copying answers", "whisper answers", "impersonation in exam", "essay mill", "use chatgpt for homework", "glance at",
    ),
    "PROCTOR": ("proctor", "proctoring", "invigilate", "invigilator", "invigilation", "exam supervision"),
    "ADMIT": (
        "admission", "admit", "admissions", "enrol", "enroll", "enrolment", "enrollment", "place at", "school place",
        "intake", "acceptance", "accept", "offer a place", "get a place", "be admitted", "get in", "selection", "shortlist", "waitlist",
    ),
    "GRADE": (
        "grade", "grading", "mark", "marking", "score essay", "evaluate learning", "learning outcome",
        "pass fail", "result", "report card", "gpa", "feedback on answers", "auto mark",
        "correct", "correcting", "marks", "score the test", "points",
    ),
    "STREAM": (
        "stream", "streaming into", "level", "set", "track", "tracking into", "placement", "place student",
        "which class", "which course", "ability group", "gifted programme", "remedial", "which school",
        "group", "advanced", "basic", "fast group", "slow group", "top set", "bottom set", "beginner",
    ),
    # --- employment ---
    "JOB": ("get the job", "job", "vacancy", "position", "role", "opening", "posting", "job ad", "job advert", "gig", "shift", "career", "employment", "work opportunity", "internship", "traineeship"),
    "APPLICANT": (
        "applicant", "candidate", "jobseeker", "job seeker", "application",
        "talent", "recruit", "recruiting", "recruitment", "hiring", "hire", "headhunt",
    ),
    "CV": ("cv", "cvs", "resume", "résumé", "curriculum vitae", "cover letter", "linkedin profile", "work history", "job application"),
    "SCREEN": (
        "screen", "filter out", "shortlist", "sift", "weed out", "reject", "rank", "ranking", "sort", "triage",
        "pre-select", "preselect", "knock out", "auto reject", "rule out", "bin", "toss", "discard", "throw out", "say no", "turn down", "decline",
    ),
    "INTERVIEW": ("interview", "video interview", "one-way interview", "assessment centre", "psychometric"),
    "WORKER": (
        "employee", "worker", "staff", "workforce", "colleague", "team member", "agent", "driver", "courier",
        "rider", "picker", "warehouse", "contractor", "freelancer", "personnel", "crew", "nurse", "cashier",
    ),
    "EMPLOYER": ("employer", "hr", "human resources", "manager", "boss", "supervisor", "line manager", "people team"),
    "FIRE": (
        "fire", "dismiss", "dismissal", "terminate", "termination", "let go", "lay off", "layoff", "redundancy",
        "sack", "kick out", "demote", "demotion",
        "axe", "get rid of", "boot", "cull", "deactivate", "offboard", "cut staff", "downsize", "show the door",
    ),
    "PROMOTE": ("promote", "promotion", "bonus", "raise", "pay rise", "salary", "pay", "reward", "incentive", "career progression", "advancement", "contract renewal", "tenure", "pay grade"),
    "ALLOCATE": (
        "allocate", "allocation", "assign", "assignment of tasks", "schedule", "rota", "roster", "dispatch",
        "distribute work", "hand out tasks", "task allocation",
    ),
    "PRODUCTIVITY": (
        "productivity", "performance", "output", "efficiency", "kpi", "pace", "speed", "how fast", "idle",
        "keystroke", "mouse movement", "time on task", "work rate", "slacking", "slack off", "behaviour at work",
        "behavior at work",
    ),
    # --- monitoring / surveillance ---
    "MONITOR": (
        "monitor", "monitoring", "watch", "watching", "spy", "spying", "surveil", "surveillance", "keep an eye",
        "keep an eye on", "keep tabs", "track", "tracking", "observe", "oversee", "check on", "snoop", "eye on",
        "look over shoulder", "flag", "detect", "spot", "catch", "notice",
        "eyeball", "clock", "surveille", "follow", "log", "record", "listen in", "bug", "keep watch", "stalk",
    ),
    "CAMERA": (
        "camera", "cam", "cctv", "webcam", "video", "footage", "bodycam", "body cam", "dashcam", "drone footage",
        "stage cam", "security camera", "photo", "picture", "image", "selfie",
    ),
    # --- credit / insurance / finance ---
    "CREDIT": (
        "credit", "loan", "lend", "lending", "lender", "mortgage", "borrow", "borrower", "creditworthiness",
        "credit score", "credit scoring", "buy now pay later", "bnpl", "overdraft", "credit card", "financing",
        "instalment", "installment", "microloan", "payday", "credit limit", "affordability",
        "pay back", "repay", "repayment", "default", "creditworthy", "credit history",
        "credit check", "lend money", "get a loan", "credit standing", "credit worthiness", "borrowing", "credit rating", "credit report", "loan application", "financing decision", "pay later", "rent to own",
    ),
    "INSURANCE": (
        "insurance", "insurer", "premium", "policy", "underwrite", "underwriting", "coverage",
        "health insurance", "life insurance", "health cover", "life cover", "actuarial",
        "insure", "insured", "policyholder", "life assurance", "medical cover", "dental plan",
    ),
    "HEALTH_LIFE": ("health", "life", "medical", "illness", "disease", "wearable", "fitness tracker", "lifespan", "mortality"),
    "PRICE": ("price", "pricing", "quote", "tariff", "charge", "rate", "cost"),
    "FRAUD": ("fraud", "fraudulent", "scam", "money laundering", "aml", "chargeback", "suspicious transaction"),
    # --- public benefits / services ---
    "BENEFIT": (
        "benefit", "welfare", "social security", "allowance", "pension", "unemployment", "housing benefit",
        "subsidy", "grant", "child benefit", "disability benefit", "public assistance", "food stamp", "social housing",
        "council housing", "public healthcare", "free healthcare", "entitlement", "entitled", "eligible", "eligibility",
        "public service", "state support", "aid",
        "dole", "handout", "income support", "universal credit", "social assistance", "welfare payment", "child care subsidy", "rent support", "social benefit",
    ),
    "GOVERNMENT": (
        "government", "ministry", "agency", "authority", "public body", "municipality", "council", "state",
        "city hall", "public administration", "department", "civil servant", "caseworker", "official",
    ),
    "REVOKE": ("revoke", "cut", "stop", "withdraw", "reduce", "suspend", "claw back", "cancel", "reclaim", "sanction"),
    # --- emergency ---
    "EMERGENCY": (
        "emergency", "112", "911", "999", "ambulance", "paramedic", "firefighter", "fire brigade", "rescue",
        "dispatch", "first responder", "urgent call", "distress call", "emergency call", "triage",
        "a&e", "emergency room", "er", "casualty",
        "dispatcher", "call taker", "emergency line", "emergency number", "ambulance service", "rescue service", "coast guard", "lifeguard",
    ),
    "PATIENT": ("patient", "casualty", "victim", "caller", "injured"),
    # --- policing / justice ---
    "POLICE": (
        "police", "cop", "officer", "detective", "law enforcement", "investigator", "investigation", "prosecutor",
        "constable", "gendarmerie", "patrol", "precinct", "forensic", "forensics", "crime lab",
        "cops", "feds", "the force", "law men", "police force", "sheriff", "gendarme", "carabinieri", "guardia civil", "mossos",
    ),
    "CRIME": (
        "crime", "criminal", "offend", "offender", "reoffend", "re-offend", "recidivism", "felon", "felony",
        "burglary", "theft", "robbery", "suspect", "perpetrator", "wrongdoer", "break the law", "commit crime",
        "convict", "convicted", "parole", "probation", "inmate", "prisoner", "gang", "terrorist", "terrorism",
        "criminality", "lawbreaker", "lawbreaking", "offence", "offense", "delinquent", "delinquency", "shoplifter",
        "shoplift", "thief", "thieves", "commit a crime", "future crime", "crook",
    ),
    "VICTIM": ("victim", "become a victim", "victimisation", "victimization", "at risk of being targeted"),
    "LIE": (
        "lie", "lying", "liar", "deception", "truthful", "truth", "polygraph", "lie detector", "credible",
        "credibility", "honest", "honesty", "fib",
    ),
    "EVIDENCE": ("evidence", "proof", "exhibit", "reliability of evidence", "case file", "dossier", "fingerprint", "dna"),
    "PREDICT": (
        "predict", "prediction", "forecast", "likely", "likelihood", "chance", "probability", "risk", "risk score",
        "estimate", "anticipate", "foresee", "propensity", "who will", "going to",
        "odds", "risk rating", "risk level", "flag as likely", "prognosis",
    ),
    "PERSONALITY": (
        "personality", "trait", "character", "background", "upbringing", "family history", "postcode", "neighbourhood",
        "neighborhood", "ethnicity", "appearance", "looks like", "temperament", "psychological profile",
    ),
    "PROFILE": ("profile", "profiling", "dossier", "risk profile", "pattern of life"),
    "COURT": (
        "court", "judge", "judicial", "tribunal", "magistrate", "jury", "sentence", "sentencing", "verdict",
        "ruling", "case law", "litigation", "lawsuit", "dispute", "arbitration", "arbitrator", "mediation",
        "mediator", "legal case", "bail", "appeal",
        "courtroom", "legal ruling", "judgment", "judgement", "settlement", "small claims", "case outcome",
    ),
    "LAW": ("law", "legal", "statute", "legislation", "precedent", "apply the law", "interpret the law", "facts of the case"),
    # --- migration / border ---
    "MIGRANT": (
        "migrant", "immigrant", "asylum", "asylum seeker", "refugee", "visa", "residence permit", "work permit",
        "undocumented", "irregular migrant", "foreigner", "traveller", "traveler", "arrival", "newcomer",
        "citizenship", "naturalisation", "naturalization", "deport", "deportation",
        "expat", "foreign national", "third country national", "stateless", "boat people", "border crosser",
    ),
    "BORDER": (
        "border", "frontier", "customs", "immigration", "passport", "entry", "port of entry", "airport", "coast",
        "border guard", "border control", "crossing", "enter the country", "entering the country", "schengen",
        "arriving", "arrive", "arrived", "newly arrived", "landing",
    ),
    "SECURITY_RISK": ("security risk", "threat", "health risk", "irregular", "overstay", "risk assessment", "danger"),
    # --- elections / democracy ---
    "ELECTION": (
        "election", "vote", "voter", "voting", "ballot", "referendum", "poll", "campaign", "political",
        "politics", "candidate", "party", "electorate", "constituency", "swing voter", "turnout",
    ),
    "PERSUADE": (
        "persuade", "persuasive", "sway", "swing", "influence", "nudge", "convince", "micro-target", "microtarget",
        "targeted ad", "tailored message", "push", "change mind", "change their mind",
    ),
    # --- biometrics ---
    "FACE": (
        "face", "facial", "faces", "headshot", "mugshot", "face recognition", "facial recognition", "face match", "selfie", "portrait",
        "face matching", "face scan", "face id",
    ),
    "BIOMETRIC": (
        "biometric", "fingerprint", "iris", "retina", "gait", "voiceprint", "voice print", "palm", "vein",
        "body shape", "walk", "voice",
    ),
    "IDENTIFY": (
        "identify", "identification", "recognise", "recognize", "recognition", "who someone is", "who they are",
        "look up", "match", "matching", "lookup", "re-identify", "reidentify", "tell who", "work out who",
        "figure out who", "put a name to",
    ),
    "VERIFY": ("verify", "verification", "unlock", "login", "log in", "authenticate", "authentication", "check in", "kyc", "onboarding"),
    "WATCHLIST": (
        "watchlist", "watch list", "wanted list", "blacklist", "ban list", "banned", "list of people", "database",
        "photo database", "known troublemaker", "known shoplifter", "persons of interest", "offender database",
    ),
    "CROWD": (
        "crowd", "public space", "street", "square", "stadium", "station", "train station", "festival", "concert",
        "protest", "demonstration", "mall", "shopping centre", "shopping center", "passer-by", "passerby",
        "pedestrian", "public", "city centre", "city center", "metro", "subway",
    ),
    "LIVE": ("live", "real time", "real-time", "realtime", "instant", "instantly", "on the fly", "as they walk", "as it happens"),
    "SCRAPE": (
        "scrape", "scraping", "crawl", "crawler", "harvest", "collect from the internet", "download from",
        "pull from", "trawl", "mass collect", "grab photo", "social media photos", "off the internet",
        "from the web", "from instagram", "from facebook", "from online",
        "scraper", "bulk download", "collect", "download", "grab", "pull", "mass harvest", "copies every", "indiscriminately collect", "every photo", "all photos online",
    ),
    "SENSITIVE": (
        "race", "racial", "ethnic", "ethnicity", "religion", "religious", "faith", "muslim", "jewish", "christian",
        "sexual orientation", "gay", "lesbian", "straight", "queer", "lgbt", "political opinion", "political views",
        "trade union", "union member", "sex life", "skin colour", "skin color", "origin", "caste",
        "politics", "left or right", "beliefs", "belief", "philosophical beliefs", "bisexual", "homosexual", "sexuality",
        "ethnic origin", "racial origin", "hindu", "buddhist", "atheist",
    ),
    "INFER": ("infer", "inference", "guess", "deduce", "classify", "categorise", "categorize", "label", "tell if", "work out", "determine", "reveal"),
    "EMOTION": (
        "emotion", "emotional", "feeling", "mood", "sentiment", "happy", "sad", "angry", "anger", "annoyed",
        "frustrated", "frustration", "stressed", "stress", "bored", "boredom", "engaged", "engagement",
        "attention", "attentive", "anxious", "anxiety", "nervous", "upset", "fear", "joy", "smile", "frown",
        "facial expression", "tone of voice", "enthusiasm", "motivated", "burnout", "morale", "satisfied",
        "satisfaction", "excited", "calm", "tired",
        "thrilled", "interested", "irritated", "irritation", "delight", "reaction", "reactions", "sound upset", "sounds angry",
        "enthusiastic", "unhappy", "depressed", "miserable", "furious", "scared", "stressed out",
        "vibe", "vibes", "feel", "feels", "grumpy", "cheerful", "bored stiff", "fed up", "distracted", "focus", "concentration", "wellbeing",
    ),
    # --- critical infrastructure ---
    "INFRASTRUCTURE": (
        "grid", "power grid", "electricity", "power plant", "substation", "water supply", "water network",
        "water treatment", "gas", "gas network", "pipeline", "heating", "district heating", "traffic",
        "traffic light", "road traffic", "motorway", "railway signalling", "dam", "nuclear", "utility",
        "critical infrastructure", "digital infrastructure", "data centre", "telecom network", "load balancing",
        "valve", "pump", "sewer",
        "power station", "electric grid", "energy network", "water utility", "gas utility", "rail network", "air traffic", "airport runway lights", "tunnel", "bridge control",
    ),
    "CONTROL": (
        "control", "operate", "run", "manage", "switch", "regulate", "safety component", "shut off", "shut down",
        "open and close", "throttle", "balance", "reroute", "automatically adjust",
    ),
    # --- health / devices / product safety ---
    "MEDICAL": (
        "diagnose", "diagnosis", "diagnostic", "cancer", "tumour", "tumor", "melanoma", "mole", "x-ray", "xray",
        "mri", "ct scan", "radiology", "mammogram", "ecg", "ekg", "heart rhythm", "arrhythmia", "insulin",
        "dose", "dosage", "pacemaker", "ventilator", "infusion pump", "sepsis", "stroke", "medical device",
        "clinical", "symptom", "disease", "pathology", "biopsy", "retina scan", "glucose", "seizure",
        "hearing aid", "cochlear", "medical scan", "chest scan", "brain scan", "malignant", "lesion", "radiologist",
    ),
    "MACHINE": (
        "machine", "machinery", "robot", "robot arm", "cobot", "press", "saw", "conveyor", "crane", "forklift",
        "lift", "elevator", "escalator", "mower", "lawnmower", "excavator", "drill", "blade", "industrial",
        "factory floor", "production line",
    ),
    "VEHICLE": (
        "car", "vehicle", "truck", "lorry", "bus", "tram", "train", "drone", "aircraft", "plane", "boat",
        "ship", "tractor", "scooter", "e-bike", "autopilot", "self-driving", "autonomous driving", "braking",
        "emergency braking", "lane keeping", "adas", "cruise control",
        "van", "driverless", "shuttle", "autonomous vehicle", "delivery robot",
    ),
    "TOY": ("toy", "doll", "teddy", "plush", "action figure", "toy robot", "smart toy", "kids gadget"),
    "SAFETY_STOP": (
        "stop", "stops", "halt", "brake", "cut power", "emergency stop", "shut off", "safety function",
        "safety", "collision", "avoid hitting", "obstacle", "hazard", "injury", "injure", "hurt",
    ),
    # --- children / vulnerable people ---
    "MINOR": ("child sexual abuse", "child abuse material", "underage", "under age", "csam", "year old", "schoolchildren", "schoolkid", "kid", "child", "children", "minor", "teen", "teenager", "toddler", "baby", "young people", "youngster", "boy", "girl"),
    "VULNERABLE": (
        "elderly", "granny", "grandma", "grandpa", "nan", "old folk", "old people", "older people", "pensioner", "senior", "grandparent", "dementia", "disabled",
        "disability", "lonely", "loneliness", "vulnerable", "poor", "poverty", "debt", "in debt", "broke",
        "low income", "desperate", "addict", "addiction", "gambler", "gambling", "problem gambler", "depressed",
        "depression", "grieving", "isolated", "struggling", "financial hardship", "mental health", "cognitive decline",
        "kids with adhd", "autistic", "refugee children", "care home residents", "homeless", "unemployed", "single mothers", "widow",
    ),
    "EXPLOIT": (
        "exploit", "take advantage", "prey on", "target", "pressure", "push into", "trick", "lure", "upsell",
        "dare", "encourage", "egg on", "talk into", "hook", "keep them hooked", "keep playing", "spend more",
        "buy more", "make them pay", "dangerous", "risky", "stunt", "harm", "self-harm", "push", "free spin", "free spins", "bonus", "keep gambling", "keep betting",
    ),
    # --- manipulation / deception ---
    "MANIPULATE": (
        "manipulate", "manipulation", "manipulative", "subliminal", "dark pattern", "hidden message", "brainwash",
        "deceive", "deceptive", "mislead", "misleading", "trick", "exploit bias", "psychological trick",
        "below conscious", "without realising", "without realizing", "without noticing", "covert", "sneaky",
        "hypnotic", "flash", "imperceptible", "nudge", "fake urgency", "false scarcity", "guilt trip",
        "countdown", "countdown timer", "fake scarcity", "only left", "low stock warning", "pressure into buying", "rush", "false deadline",
    ),
    "HARM": (
        "harm", "harmful", "damage", "against their interest", "against their own interest", "lose money",
        "significant harm", "ruin", "hurt", "bad decision", "decision they would not", "decision they wouldn't",
    ),
    # --- social scoring ---
    "SCORE_PEOPLE": (
        "social score", "social scoring", "citizen score", "trust score", "behaviour score", "behavior score",
        "good citizen", "reputation score", "points for behaviour", "points for behavior", "rate citizens",
        "rate residents", "rate neighbours", "rate people", "rank citizens", "blacklist citizens",
        "trustworthiness", "social credit", "civic score", "loyalty to the state",
        "bad citizen", "good or bad citizen", "score citizens", "score residents", "score every citizen", "score tenants",
        "rate tenants", "lifestyle score", "behaviour points", "behavior points", "rank residents",
    ),
    "BEHAVIOUR": (
        "behaviour", "behavior", "conduct", "social media posts", "online activity", "lifestyle", "habits",
        "unrelated", "jaywalk", "jaywalking", "littering", "late payments", "who they hang out with", "friends",
        "social life", "personal life", "private life",
    ),
    "PENALISE": (
        "penalise", "penalize", "punish", "restrict", "deny", "refuse", "exclude", "ban", "lower priority",
        "worse treatment", "detrimental", "unfavourable", "unfavorable", "lose access", "block", "disadvantage",
    ),
    # --- intimate imagery ---
    "NUDE": (
        "nude", "nudes", "naked", "undress", "undressing", "nudify", "nudifier", "strip", "clothes off",
        "explicit", "porn", "pornographic", "sexual", "intimate", "sexually explicit", "lingerie", "topless",
        "onlyfans", "x-rated", "nsfw", "erotic",
        "nudity", "without clothes", "bare", "sexualised", "sexualized", "deepnude",
        "remove clothes", "removes clothing", "remove clothing", "without clothing", "csam", "child abuse material", "child sexual abuse", "abuse material", "abuse imagery", "indecent images",
    ),
    "NONCONSENT": (
        "without consent", "without their consent", "without permission", "without asking", "anyone",
        "any person", "classmate", "ex", "ex-girlfriend", "ex-boyfriend", "coworker", "celebrity", "real person",
        "someone else", "other people", "revenge",
    ),
    # --- transparency / generative ---
    "CHATBOT": (
        "chatbot", "chat bot", "bot", "virtual assistant", "assistant", "voice assistant", "voicebot",
        "chat", "chatting", "talk to", "talks to", "conversational", "companion", "ai friend", "live chat",
        "customer service", "customer support", "helpdesk", "help desk", "answer questions", "answers questions",
        "phone agent", "virtual agent", "avatar", "receptionist",
        "talks with", "chats with", "talk with", "replies to", "responds to customers", "ai agent", "agentic assistant", "ai concierge", "ai helpline",
    ),
    "GENERATE": (
        "generate", "generated", "generator", "generative", "create", "make", "produce", "synthesize",
        "synthesise", "synthetic", "render", "ai-generated", "ai generated", "text-to-image", "text to image",
        "text-to-video", "text to video", "text-to-speech", "text to speech", "image generator", "art generator",
        "dream up", "invent",
        "auto generate", "auto-generate", "spits out", "churns out", "whips up", "comes up with",
    ),
    "MEDIA": (
        "image", "picture", "photo", "video", "clip", "audio", "voice", "music", "song", "art", "artwork",
        "illustration", "avatar", "graphic", "podcast", "footage", "animation", "visual",
    ),
    "FAKE": (
        "deepfake", "deep fake", "fake", "face swap", "faceswap", "swap face", "lip sync", "lipsync",
        "voice clone", "voice cloning", "clone voice", "clone", "impersonate", "impersonation", "lookalike",
        "realistic", "photorealistic", "look real", "pretend to be", "puts words in", "never said",
        "doctored", "manipulated video", "fabricated",
        "doppelganger", "digital double", "digital twin", "synthetic likeness", "ai double", "voice double",
    ),
    "REAL_PERSON": (
        "politician", "president", "prime minister", "celebrity", "real person", "real people", "famous",
        "public figure", "ceo", "actor", "singer", "influencer", "someone", "person",
    ),
    "WRITE_TEXT": (
        "write", "writes", "written", "draft", "drafts", "article", "news", "news article", "blog", "blog post",
        "post", "press release", "newsletter", "story", "report", "copywriting", "content", "headline",
        "bulletin", "column", "editorial",
        "articles", "stories", "op-ed", "op ed", "obituary", "weather report", "match report", "news piece",
    ),
    "PUBLISH": (
        "publish", "publishes", "published", "public", "readers", "audience", "website", "news site",
        "newspaper", "media outlet", "broadcast", "public interest", "inform the public", "without review",
        "without anyone checking", "no human editor", "no editor", "auto-post", "auto post", "goes live",
    ),
    # --- general-purpose AI ---
    "MODEL_PROVIDER": (
        "foundation model", "general purpose model", "general-purpose model", "general purpose ai",
        "general-purpose ai", "gpai", "large language model", "llm", "base model", "pretrain", "pre-train",
        "pretraining", "train a model", "training a model", "open weights", "open-weight", "model weights",
        "release model", "api for developers", "other developers build", "others build", "downstream",
        "fine-tune", "finetune", "multimodal model", "frontier model", "parameters", "flops", "compute",
        "license our model", "licence our model", "developers license", "build on it", "build on top", "gpt style", "gpt-style", "model provider", "api access",
        "pre-trained", "pretrained", "weights", "checkpoint", "model card", "model hub", "inference api", "developer platform",
    ),
    "LLM_BRAND": ("gpt", "chatgpt", "openai", "llama", "mistral", "claude", "gemini", "copilot", "midjourney", "anthropic", "deepseek", "qwen"),
    # --- decisions about people (who is affected, what the system decides) ---
    "DECISION_ABOUT_PERSON": (
        "decide", "decides", "decision", "decided", "approve", "approval", "reject", "rejection", "accept or reject",
        "pick", "pick who", "choose who", "select who", "who gets", "who get", "whether i get", "whether they get",
        "eligible", "eligibility", "qualify", "qualifies", "allowed to", "entitled to", "pass or fail", "yes or no",
        "green light", "sign off", "rubber stamp", "verdict", "rule on", "final say", "computer said", "computer says",
        "the system said", "algorithm decided", "computer decided", "app decided", "machine decided", "auto decide",
        "automatic decision", "automated decision", "automatically decide", "decides on", "decide on", "determine whether",
        "gatekeep", "gatekeeper", "approve or deny", "approve or reject", "accept or decline",
    ),
    "ACCESS_TO_SERVICE": (
        "access to", "get help", "get support", "get a place", "get a flat", "get housing", "get the money",
        "get treatment", "get care", "get a loan", "get the job", "get in", "get into", "receive", "apply for",
        "application for", "waiting list", "waitlist", "queue for", "priority for", "be seen", "be treated",
        "be admitted",
    ),
    "DENIAL": (
        "deny", "denied", "denial", "refuse", "refused", "refusal", "turned down", "rejected", "say no", "said no",
        "knocked back", "cut off", "cut me off", "stopped my", "taken away", "lost my", "not eligible", "ineligible",
        "disqualify", "disqualified", "blocked", "excluded", "kicked out", "flagged me", "marked me", "black mark",
    ),
    # --- everyday / minimal-risk domains ---
    "DEMOGRAPHIC": (
        "gender", "sex", "man or woman", "male", "female", "men", "women", "age", "age group", "age bracket",
        "age band", "how old", "demographic", "demographics", "young", "older", "hair colour", "hair color",
    ),
    "CUSTOMER": ("customer", "shopper", "client", "visitor", "guest", "viewer", "consumer", "user", "passenger", "buyer"),
    "SELF_REPORTED": (
        "they enter themselves", "enter themselves", "self reported", "self-reported", "own feelings", "log their own",
        "their own availability", "availability", "preference", "preferences", "pick their own", "opt in", "opt-in",
    ),
    "ANONYMOUS": ("anonymous", "anonymously", "without identifying", "without recognising", "without recognizing", "blur", "blurs", "privacy", "pixelate"),
    "WRITING_HELP": ("cover letter", "motivation letter", "proofread", "proofreading", "spell check", "spell checker", "grammar", "wording", "rephrase", "polish", "handwriting", "neatly"),
    "SPAM": ("spam", "junk mail", "phishing", "inbox", "email filter", "junk", "robocall", "scam call filter"),
    "RECOMMEND": ("recommend", "recommendation", "suggest", "suggestion", "personalised feed", "for you", "playlist", "you might like"),
    "SHOP": ("product", "shop", "store", "inventory", "stock", "restock", "sales", "ecommerce", "e-commerce", "catalogue", "catalog", "basket", "cart", "order"),
    "TRANSLATE": ("translate", "translation", "translator", "subtitle", "subtitles", "caption", "transcribe", "transcription", "dictation"),
    "GAME": ("game", "gaming", "chess", "npc", "player", "level design", "puzzle", "video game", "board game", "videogame", "esports", "gamer", "quest", "rpg", "mmo", "card game", "poker", "detective game", "mystery game"),
    "CODE": ("code", "coding", "programming", "developer", "bug", "unit test", "refactor", "autocomplete", "ide", "pull request"),
    "WEATHER_ENERGY": ("weather", "rain", "solar", "wind", "demand forecast", "energy use", "thermostat", "temperature"),
    "ANIMAL": ("dog", "cat", "pet", "vet", "veterinary", "animal", "cattle", "cow", "horse", "livestock", "bird", "fish", "crop", "plant", "farm", "vine", "vineyard", "grape", "leaf", "leaves", "orchard", "greenhouse", "tree", "forest", "garden", "wildlife"),
    "FICTION": ("novel", "fiction", "screenplay", "script", "short story", "plot", "character arc", "poem", "poetry", "fan fiction", "murder mystery", "thriller", "story", "stories", "comic", "novella", "roleplay", "role play", "dungeons and dragons", "dnd"),
    "CALC": ("calculator", "spreadsheet", "budget", "planner", "timetable", "calendar", "reminder", "to-do", "todo", "formatter", "template", "converter", "tracker", "organiser", "organizer", "checklist", "schedule maker", "study planner", "notebook"),
    "PHOTO_EDIT": ("filter", "retouch", "crop", "background removal", "remove background", "photo editor", "sticker", "funny hat", "beautify", "upscale"),
    "MAINTENANCE": ("predictive maintenance", "maintenance", "wear", "vibration", "defect", "quality control", "sensor data", "breakdown"),
    "LOGISTICS": ("route", "routing", "delivery route", "logistics", "parcel", "warehouse layout", "shipping", "fleet", "supply chain"),
}

# Words dropped before matching: function words, negations (negation-insensitive matching) and
# generic system nouns that every description shares.
STOP_WORDS: frozenset[str] = frozenset("""
a an the and or but if so of to in on at by for from with without into onto over under about as than then
is are was were be been being am do does did done doing have has had having will would shall should can could
may might must not no nor never don doesn didn isn aren wasn weren won wouldn shouldn couldn cannot cant t s
i me my mine we us our ours you your yours he him his she her hers it its they them their theirs this that
these those there here who whom whose which what when where why how all any each every some such own same
just also too very really quite bit lot lots kind sort basically like want wants wanted need needs needed
get gets got make sure let lets please thing things stuff etc ok okay yeah hey hi
ai artificial intelligence system systems tool tools app apps software platform solution service product
model algorithm thingy one ones based using use uses used via within whether against
""".split())

# Phone typing, SMS shorthand and common misspellings, expanded before stemming (token -> words).
ABBREVIATIONS: dict[str, str] = {
    "govt": "government", "gov": "government", "gvt": "government", "goverment": "government", "gouvernment": "government",
    "dept": "department", "depts": "departments", "min": "ministry", "admin": "administration",
    "ur": "your", "u": "you", "r": "are", "y": "why", "pls": "please", "plz": "please", "pl": "please", "thx": "thanks",
    "bc": "because", "cuz": "because", "coz": "because", "b4": "before", "w": "with", "wo": "without", "w/o": "without",
    "ppl": "people", "ppls": "people", "peeps": "people", "ppl's": "people", "sb": "somebody", "smb": "somebody",
    "sth": "something", "smth": "something", "abt": "about", "info": "information", "msg": "message", "msgs": "messages",
    "pic": "picture", "pics": "pictures", "vid": "video", "vids": "videos", "cam": "camera", "cams": "cameras",
    "emp": "employee", "emps": "employees", "empl": "employee", "mgr": "manager", "mgmt": "management",
    "hr's": "hr", "cv's": "cvs", "uni": "university", "dr": "doctor", "drs": "doctors", "doc": "doctor", "docs": "doctors",
    "hosp": "hospital", "pt": "patient", "pts": "patients", "meds": "medication", "med": "medical", "appt": "appointment",
    "kid's": "kid", "kidz": "kids", "skool": "school", "teachr": "teacher", "studs": "students", "stud": "student",
    "exm": "exam", "exms": "exams", "tst": "test", "cred": "credit", "ins": "insurance", "insur": "insurance",
    "acct": "account", "acc": "account", "bank's": "bank", "cop": "police", "cops": "police", "polis": "police",
    "imm": "immigration", "immig": "immigration", "visa's": "visas", "approx": "approximately", "asap": "soon",
    "tbh": "", "imo": "", "idk": "", "lol": "", "btw": "", "fyi": "", "omg": "", "pls.": "please",
    "dunno": "do not know", "gonna": "going to", "wanna": "want to", "gotta": "have to", "kinda": "kind of",
    "aplication": "application", "aplicant": "applicant", "aplicants": "applicants", "recruting": "recruiting",
    "goverments": "governments", "benifit": "benefit", "benifits": "benefits", "welfair": "welfare",
    "polise": "police", "poilce": "police", "survelance": "surveillance", "surveilance": "surveillance",
    "biometic": "biometric", "facial-recog": "facial recognition", "face-rec": "face recognition", "facerec": "face recognition",
    "fr": "face recognition", "lpr": "number plate recognition", "anpr": "number plate recognition",
}

# Marketing buzzwords that carry no domain meaning: rewritten to a neutral word before matching
# ("leverage next-gen vision AI to surface VIPs" -> "use vision to find VIPs").
BUZZWORDS: dict[str, str] = {
    "leverage": "use", "leverages": "use", "leveraging": "use", "harness": "use", "harnesses": "use", "harnessing": "use",
    "utilise": "use", "utilize": "use", "utilising": "use", "utilizing": "use", "deploy": "use", "deploys": "use",
    "empower": "", "empowers": "", "empowering": "", "enable": "", "enables": "", "enabling": "",
    "unlock": "", "unlocks": "", "supercharge": "", "supercharges": "", "streamline": "",
    "streamlines": "", "optimise": "improve", "optimize": "improve", "optimises": "improve", "optimizes": "improve",
    "surface": "find", "surfaces": "find", "surfacing": "find", "uncover": "find", "uncovers": "find",
    "next-gen": "", "nextgen": "", "cutting-edge": "", "state-of-the-art": "", "best-in-class": "", "world-class": "",
    "revolutionary": "", "disruptive": "", "innovative": "", "seamless": "", "seamlessly": "", "frictionless": "",
    "holistic": "", "synergy": "", "synergies": "", "game-changing": "", "groundbreaking": "", "smart": "",
    "intelligent": "", "ai-powered": "", "ai-driven": "", "ai-based": "", "ai-enabled": "", "data-driven": "",
    "end-to-end": "", "turnkey": "", "scalable": "", "robust": "", "proprietary": "", "advanced": "", "powerful": "",
    "magic": "", "magical": "", "insights": "information", "insight": "information", "actionable": "",
    "solutions": "", "ecosystem": "", "journey": "", "stakeholders": "people", "stakeholder": "people", "next-generation": "",
    "deep-learning": "", "machine-learning": "", "ml": "", "neural": "", "genai-powered": "", "360": "", "real-world": "",
}

_CONTRACTIONS = (
    (re.compile(r"\b(\w+)n['’]t\b"), r"\1 not"),
    (re.compile(r"['’](s|re|ve|ll|d|m)\b"), " "),
)
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[&-][a-z0-9]+)*")


def stem(word: str) -> str:
    """Light, deterministic suffix stripping shared by the lexicon and the input text."""
    w = word
    if len(w) <= 3:
        return w
    if w.endswith("ies") and len(w) > 4:
        w = w[:-3] + "y"
    elif w.endswith("sses"):
        w = w[:-2]
    elif w.endswith("s") and not w.endswith(("ss", "us", "is")):
        w = w[:-1]
    if w.endswith("ing") and len(w) > 5:
        w = w[:-3]
        if len(w) > 2 and w[-1] == w[-2] and w[-1] not in "lsz":
            w = w[:-1]
    elif w.endswith("ied") and len(w) > 4:
        w = w[:-3] + "y"
    elif w.endswith("ed") and len(w) > 4:
        w = w[:-2]
        if len(w) > 2 and w[-1] == w[-2] and w[-1] not in "lsz":
            w = w[:-1]
    if w.endswith("e") and len(w) > 3:
        w = w[:-1]
    return w


def raw_tokens(text: str) -> list[str]:
    lowered = text.casefold().replace("’", "'")
    for pattern, repl in _CONTRACTIONS:
        lowered = pattern.sub(repl, lowered)
    out: list[str] = []
    for tok in _TOKEN_RE.findall(lowered):
        expansion = ABBREVIATIONS.get(tok)
        if expansion is None:
            expansion = BUZZWORDS.get(tok)
        if expansion is None:
            out.append(tok)
        elif expansion:
            out.extend(expansion.split())
    return out


def _phrase_key(surface: str) -> tuple[str, ...]:
    """Stemmed tokens of a surface form, stop words included (phrases match the full token stream).

    A single-word surface that is itself a stop word ("make") is skipped: it would fire everywhere.
    """
    tokens = raw_tokens(surface)
    if len(tokens) == 1 and tokens[0] in STOP_WORDS:
        return ()
    return tuple(stem(t) for t in tokens)


@lru_cache(maxsize=1)
def phrase_index() -> tuple[dict[tuple[str, ...], tuple[str, ...]], int]:
    """Stemmed phrase -> sorted concept names, plus the longest phrase length."""
    index: dict[tuple[str, ...], set[str]] = {}
    for concept, surfaces in LEXICON.items():
        for surface in surfaces:
            key = _phrase_key(surface)
            if key:
                index.setdefault(key, set()).add(concept)
    longest = max(len(k) for k in index)
    return {k: tuple(sorted(v)) for k, v in index.items()}, longest


def mapping_count() -> int:
    return sum(len(v) for v in LEXICON.values())


def _deletes(word: str) -> set[str]:
    return {word[:i] + word[i + 1:] for i in range(len(word))}


class Vocabulary:
    """Known stems, with an edit-distance-1 typo repair index (SymSpell-style deletes)."""

    def __init__(self, words: set[str]) -> None:
        self.words = frozenset(words)
        self._index: dict[str, list[str]] = {}
        for w in sorted(words):
            if len(w) < 4:
                continue
            for key in _deletes(w) | {w}:
                self._index.setdefault(key, []).append(w)

    def repair(self, word: str) -> str:
        if word in self.words or len(word) < 5 or word.isdigit():
            return word
        candidates: set[str] = set(self._index.get(word, ()))
        for key in _deletes(word):
            candidates.update(self._index.get(key, ()))
        candidates = {c for c in candidates if _edit1(word, c)}
        if not candidates:
            return word
        return min(candidates, key=lambda c: (abs(len(c) - len(word)), c))


def _edit1(a: str, b: str) -> bool:
    """True when a and b differ by one insertion, deletion, substitution or adjacent swap."""
    if a == b:
        return False
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        diff = [i for i in range(la) if a[i] != b[i]]
        if len(diff) == 1:
            return True
        return len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]]
    if la > lb:
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


@lru_cache(maxsize=1)
def lexicon_vocabulary() -> Vocabulary:
    words: set[str] = set()
    for key in phrase_index()[0]:
        words.update(key)
    return Vocabulary(words)


def normalise(text: str, vocabulary: Vocabulary | None = None, *, keep_words: bool = False) -> list[str]:
    """Return concept tokens (``#CONCEPT``) and leftover word stems, in text order.

    A word or phrase that maps to several concepts emits all of them at the same position. With
    ``keep_words`` the content-word stems of a matched phrase are emitted after its concepts.
    """
    vocab = vocabulary or lexicon_vocabulary()
    index, longest = phrase_index()
    words = raw_tokens(text)
    # Phrases are matched on the full stemmed stream (stop words included, so "build on it" never
    # collapses to "build"); unmatched stop words are then dropped.
    seq: list[str] = []
    stop: list[bool] = []
    for w in words:
        is_stop = w in STOP_WORDS
        seq.append(stem(w) if is_stop else vocab.repair(stem(w)))
        stop.append(is_stop)
    out: list[str] = []
    i = 0
    while i < len(seq):
        matched = False
        for n in range(min(longest, len(seq) - i), 0, -1):
            concepts = index.get(tuple(seq[i:i + n]))
            if concepts:
                out.extend("#" + c for c in concepts)
                if keep_words:
                    out.extend(seq[k] for k in range(i, i + n) if not stop[k] and len(seq[k]) > 1)
                i += n
                matched = True
                break
        if not matched:
            if not stop[i] and len(seq[i]) > 1:
                out.append(seq[i])
            i += 1
    return out


def concepts_in(text: str, vocabulary: Vocabulary | None = None) -> list[str]:
    """Distinct concept names found in the text, sorted."""
    return sorted({t[1:] for t in normalise(text, vocabulary) if t.startswith("#")})
