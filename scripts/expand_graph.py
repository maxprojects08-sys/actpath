"""Expand compact Annex III and Article 5 legal definitions into the graph source."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "ai_act.json"
LAW = "Regulation (EU) 2024/1689, consolidated text dated 27 July 2026. https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng"
LAW_ORIGINAL = "Regulation (EU) 2024/1689, original Article 113(3)(c), Official Journal of the European Union, 12 July 2024. https://eur-lex.europa.eu/eli/reg/2024/1689/oj/eng"
OMNIBUS = "Regulation (EU) 2026/1744, Article 1(40)(b), amending Article 113(3)(c)(i)-(ii) of Regulation (EU) 2024/1689; Official Journal, 24 July 2026. https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng"
OMNIBUS_ART5 = "Regulation (EU) 2026/1744, Article 1(7), inserting Article 5(1)(ba), (bb), (1a) and (1b) into Regulation (EU) 2024/1689; Official Journal, 24 July 2026. https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng"
OMNIBUS_ART5_DATE = "Regulation (EU) 2026/1744, Article 1(7) and Article 1(40)(a), amending Articles 5 and 113 of Regulation (EU) 2024/1689; Official Journal, 24 July 2026. https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng"
OMNIBUS_ART4 = "Regulation (EU) 2026/1744, Article 1(5) (replacement of Article 4) and Article 4 (entry into force); Official Journal, 24 July 2026. https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng"
OMNIBUS_TRANSITION = "Regulation (EU) 2026/1744, Article 1(39)(b), inserting Article 111(4) into Regulation (EU) 2024/1689; Official Journal, 24 July 2026. https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng"

AREAS = [
    ("biometrics", "Biometrics", "1(a)|Remote biometric identification systems, excluding systems used solely to verify that a person is who they claim to be|1(b)|Biometric categorisation systems that infer sensitive or protected attributes or characteristics from biometric data|1(c)|Emotion-recognition systems; this area applies only insofar as the use is permitted by relevant Union or national law"),
    ("critical_infrastructure", "Critical infrastructure", "2|Safety components in the management and operation of critical digital infrastructure, road traffic, or the supply of water, gas, heating or electricity"),
    ("education", "Education and vocational training", "3(a)|Determine access or admission or assign natural persons to education and vocational-training institutions at all levels|3(b)|Evaluate learning outcomes, including outcomes used to steer a person's learning process at an education or vocational-training institution|3(c)|Assess the appropriate level of education an individual will receive or can access in an education or vocational-training institution|3(d)|Monitor and detect prohibited student behaviour during tests in an education or vocational-training institution"),
    ("employment", "Employment, workers management and access to self-employment", "4(a)|Recruit or select natural persons, including targeted job advertisements, analysing or filtering applications, and evaluating candidates|4(b)|Make decisions affecting work-related terms, promotion or termination; allocate tasks based on individual behaviour or personal traits; or monitor and evaluate people's performance and behaviour in work relationships"),
    ("essential_services", "Access to and enjoyment of essential private and public services and benefits", "5(a)|Used by or on behalf of public authorities to assess eligibility for essential public assistance benefits and services, including healthcare, and to grant, reduce, revoke or reclaim them|5(b)|Evaluate a natural person's creditworthiness or establish a credit score, except systems used for financial-fraud detection|5(c)|Assess risk and set prices for natural persons for life or health insurance|5(d)|Evaluate and classify emergency calls, dispatch or prioritise emergency first-response services, or triage emergency healthcare patients"),
    ("law_enforcement", "Law enforcement", "6(a)|Used by or on behalf of law-enforcement authorities to assess a natural person's risk of becoming a crime victim|6(b)|Used by or on behalf of law-enforcement authorities as a polygraph or similar tool|6(c)|Used by or on behalf of law-enforcement authorities to evaluate evidence reliability during investigation or prosecution|6(d)|Assess offending or re-offending risk not solely from profiling, or assess personality traits, characteristics or past criminal behaviour of people or groups|6(e)|Profile natural persons under Directive (EU) 2016/680 Article 3(4) during criminal-offence detection, investigation or prosecution; this area applies only insofar as use is legally permitted"),
    ("migration", "Migration, asylum and border control management", "7(a)|Used by or on behalf of competent public authorities as a polygraph or similar tool|7(b)|Assess a security, irregular-migration or health risk posed by a person intending to enter or present in a Member State|7(c)|Assist competent authorities examining asylum, visa or residence applications and related complaints, including eligibility and evidence reliability|7(d)|Detect, recognise or identify natural persons in migration, asylum or border control, except to verify travel documents; this area applies only insofar as use is legally permitted"),
    ("justice", "Administration of justice and democratic processes", "8(a)|Assist a judicial authority in researching and interpreting facts or law and applying law to concrete facts, or assist in a similar way in alternative dispute resolution|8(b)|Influence election or referendum outcomes or natural persons' voting behaviour; excludes systems whose output people are not directly exposed to, such as administrative or logistical campaign tools"),
]

POINT_SEARCH_TEXT = {
    "1(a)": "facial recognition; face matching; remote biometric ID; watchlist matching; identity search from a photo or live camera; verify a claimed identity is excluded",
    "1(b)": "biometric categorisation; infer sensitive traits from face, voice or other biometrics; ethnicity, religion, political opinion, union membership, sex life or sexual orientation inference",
    "1(c)": "emotion recognition; emotion detection; affect recognition; infer a person's feelings from face, voice or behaviour",
    "2": "critical infrastructure control; electricity grid; energy supply; water utility; gas or heating network; road traffic management; safety component",
    "3(a)": "school admissions; student admission; university entry; access to education; allocate a learner to a training institution",
    "3(b)": "exam scoring; grade prediction; evaluate student learning outcomes; assess tests; steer a learner's education process",
    "3(c)": "educational placement; choose school level; assess a student's education level; route students to a course or training programme",
    "3(d)": "exam proctoring; remote invigilation; monitor tests; detect cheating or prohibited student behaviour during exams",
    "4(a)": "recruitment; hiring; CV screening; resume filtering; job applicant ranking; candidate selection; targeted job advert; shortlist candidates; applicant tracking system",
    "4(b)": "worker management; employee performance monitoring; promotion or dismissal decisions; termination; allocate work tasks; monitor workplace behaviour; schedule employees",
    "5(a)": "welfare eligibility; public benefits; social assistance; healthcare benefit access; grant, reduce, revoke or recover a public service or benefit",
    "5(b)": "credit scoring; creditworthiness; loan eligibility; lending decision; mortgage risk score; financial fraud detection is excluded",
    "5(c)": "insurance underwriting; life insurance premium; health insurance pricing; assess individual insurance risk",
    "5(d)": "emergency call triage; dispatch ambulance or fire services; prioritise first responders; emergency healthcare patient triage",
    "6(a)": "crime victim risk; predict whether someone may become a victim; victimisation assessment for law enforcement",
    "6(b)": "polygraph; lie detector; truthfulness test used by police or law enforcement",
    "6(c)": "evidence reliability; assess evidence in criminal investigation; evaluate witness or case evidence for prosecution",
    "6(d)": "recidivism prediction; reoffending risk; offending risk assessment; assess personality or past criminal behaviour; not based solely on profiling",
    "6(e)": "law enforcement profiling; criminal offence investigation; profile a natural person under police data processing rules",
    "7(a)": "border polygraph; migration lie detector; truthfulness test for visa or asylum authority",
    "7(b)": "visa security risk; irregular migration risk; border health risk; assess a person seeking entry to a country",
    "7(c)": "asylum application assessment; visa decision; residence permit eligibility; review immigration evidence or appeal",
    "7(d)": "border facial recognition; biometric identification at border; identify migrants; travel document verification is excluded",
    "8(a)": "judicial decision support; legal research for a judge; interpret facts or law; apply law to a case; alternative dispute resolution",
    "8(b)": "electoral microtargeting; influence voters; election or referendum recommendation; voting behaviour prediction; campaign tool directly shown to people",
}

PRACTICES = [
    ("a", "Manipulative or deceptive techniques", "Placing on the market, putting into service or using an AI system deploying subliminal, purposefully manipulative or deceptive techniques that appreciably impair informed choice and materially distort behaviour, causing a person or group to make a decision they otherwise would not make and causing or likely causing significant harm."),
    ("b", "Exploitation of vulnerabilities", "Placing on the market, putting into service or using an AI system exploiting vulnerabilities due to age, disability or a specific social or economic situation, with the objective or effect of materially distorting behaviour and causing or being reasonably likely to cause significant harm."),
    ("c", "Social scoring", "Evaluating or classifying natural persons or groups over time based on social behaviour or known, inferred or predicted personal characteristics, where the resulting score leads to detrimental treatment in unrelated contexts or treatment unjustified or disproportionate to the behaviour."),
    ("d", "Individual criminal-offence risk prediction", "Assessing or predicting the risk that a natural person will commit a criminal offence based solely on profiling or personality traits and characteristics, subject to the statutory exception for support of a human assessment based on objective and verifiable facts directly linked to criminal activity."),
    ("e", "Untargeted facial-image scraping", "Creating or expanding facial recognition databases through untargeted scraping of facial images from the internet or CCTV footage."),
    ("f", "Emotion inference in workplace or education", "Inferring emotions of a natural person in workplace or education institutions, except for medical or safety reasons."),
    ("g", "Sensitive-trait biometric categorisation", "Biometric categorisation to deduce or infer race, political opinions, trade-union membership, religious or philosophical beliefs, sex life or sexual orientation, subject to the statutory labelling or filtering of lawfully acquired biometric data and law-enforcement use exception."),
    ("h", "Real-time remote biometric identification for law enforcement", "Use in publicly accessible spaces for law-enforcement purposes is prohibited except to the extent strictly necessary for a specified search for victims or missing persons, prevention of a specific serious and imminent threat or terrorist threat, or locating a suspect in a qualifying serious offence; prior authorisation and statutory safeguards apply."),
    ("ba", "Non-consensual intimate material", "Generating or manipulating realistic material depicting an identifiable natural person's intimate parts or sexually explicit activity without that person's freely given, specific, informed, unambiguous and explicit consent. For providers, the prohibition covers intended generation or reasonably foreseeable, reproducible generation without adequate safeguards; a deployer is prohibited when using the system for that purpose."),
    ("bb", "Child sexual abuse material", "Generating or manipulating material or a performance within Article 2(c) or (e) of Directive 2011/93/EU, except where a without-right defence applies under national law. For providers, the prohibition covers intended generation or reasonably foreseeable, reproducible generation without adequate safeguards; a deployer is prohibited when using the system for that purpose."),
]

def node(id: str, label: str, title: str, summary: str, source: str = LAW, article: str = "", **extra):
    return {"id": id, "label": label, "title": title, "summary": summary, "source": source, "article": article, "needs_review": False, **extra}

def main() -> None:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    existing = {n["id"]: n for n in data["nodes"]}
    for item in existing.values():
        item["source"] = item.get("source", "").replace("/2026-07-27/oj/eng", "/2026-07-27/eng")
    edges = {(e["from"], e["type"], e["to"]) for e in data["edges"]}
    def add(n):
        existing[n["id"]] = n
    def edge(a, rel, b):
        edges.add((a, rel, b))

    # Exact Annex III point texts, attached to their eight statutory areas.
    for code, title, packed in AREAS:
        area_id = f"annex_iii_area_{code}"
        legal_scope = " This area applies only insofar as its use is permitted by relevant Union or national law." if code in {"biometrics", "law_enforcement", "migration"} else ""
        add(node(area_id, "AnnexIIIArea", title, f"Annex III area {code}: {title}.{legal_scope}", article="Annex III"))
        edge("ai_act", "DEFINES", area_id)
        parts = packed.split("|")
        for point, summary in zip(parts[::2], parts[1::2]):
            point_id = "annex_iii_" + point.lower().replace("(", "").replace(")", "")
            add(node(point_id, "AnnexIIIPoint", f"Annex III point {point}", summary, article=f"Annex III, point {point}", point_code=point, area_code=code, search_text=POINT_SEARCH_TEXT[point]))
            edge(point_id, "PART_OF", area_id)
            edge(area_id, "CLASSIFIED_AS", "high_risk_annex_iii")
            edge(point_id, "APPLIES_FROM", "date_annex_iii")

    # Article 5 points, with the amended points' later application date.
    existing["provider_obligations"]["label"] = "Obligation"
    # Replace the former umbrella duty with separate, role-specific legal duties.
    existing.pop("deployer_obligations", None)
    old_ids = {"ba": "prohibited_nonconsensual_intimate_material", "bb": "prohibited_child_sexual_abuse_material"}
    for code, title, summary in PRACTICES:
        pid = old_ids.get(code, f"prohibited_article5_{code}")
        date = "date_article5_new" if code in {"ba", "bb"} else "date_article5_general"
        source = OMNIBUS_ART5 if code in {"ba", "bb"} else LAW
        article = f"Article 5(1)({code})" + ({"ba": ", (1a)", "bb": ", (1b)"}.get(code, ""))
        add(node(pid, "ProhibitedPractice", f"Article 5(1)({code}): {title}", summary, source, article, practice_code=code, effective_date="2026-12-02" if code in {"ba", "bb"} else "2025-02-02"))
        edge("prohibited_practices", "INCLUDES", pid)
        edge(pid, "APPLIES_FROM", date)
    # Reclassify the generic umbrella to avoid treating it as an actual point.
    existing["prohibited_practices"]["label"] = "RiskCategory"

    # Explicit, reusable Article, Role and ApplicationDate nodes.
    articles = ["4", "5", "6", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "26", "27", "43", "47", "48", "49", "50", "51", "52", "53", "54", "55", "72", "73", "86", "95", "111", "113", "Annex III"]
    for art in articles:
        aid = "article_" + art.lower().replace(" ", "_")
        add(node(aid, "Article", f"Article {art}" if art != "Annex III" else "Annex III", f"Legal provisions in {art} of the EU AI Act.", article=f"Article {art}" if art != "Annex III" else "Annex III"))
        edge("ai_act", "HAS_PROVISION", aid)
    for role, name in [("provider", "Provider"), ("deployer", "Deployer")]:
        add(node("role_" + role, "Role", name, f"An actor with the role of {name.lower()} under the AI Act.", article="Article 3(3)"))
    dates = [
        ("date_article4", "2025-02-02", "Application of Article 4 AI literacy measures"),
        ("date_article4_amended", "2026-07-27", "Digital Omnibus amendment to Article 4 enters into force"),
        ("date_article5_general", "2025-02-02", "Application of Article 5(1)(a)-(h)"),
        ("date_article5_new", "2026-12-02", "Application of Article 5(1)(ba) and (bb)"),
        ("date_article50", "2026-08-02", "Application of Article 50"),
        ("date_annex_iii_original", "2026-08-02", "Original Article 113 date for Annex III high-risk obligations"),
        ("date_annex_i_original", "2027-08-02", "Original Article 6(1) date for Annex I high-risk obligations"),
        ("date_annex_iii", "2027-12-02", "Application of Annex III high-risk obligations"),
        ("date_annex_i", "2028-08-02", "Application of Annex I product high-risk rules"),
        ("date_gpai_application", "2025-08-02", "Application of GPAI model provider obligations"),
        ("date_gpai_transition", "2027-08-02", "Compliance deadline for pre-existing GPAI models"),
        ("date_art50_transition", "2026-12-02", "Compliance deadline for pre-existing Article 50(2) systems"),
    ]
    for did, date, title in dates:
        add(node(did, "ApplicationDate", title, title + ".", article="Article 113 and relevant provision", effective_date=date, date=date))
    for date_id in ("date_annex_iii", "date_annex_i"):
        existing[date_id]["source"] = OMNIBUS
    existing["date_article5_new"]["source"] = OMNIBUS_ART5_DATE
    existing["date_art50_transition"]["source"] = OMNIBUS_TRANSITION
    existing["date_article4_amended"]["source"] = OMNIBUS_ART4
    for date_id in ("date_annex_iii_original", "date_annex_i_original"):
        existing[date_id]["source"] = LAW_ORIGINAL
    date_articles = {
        "date_annex_iii": "Article 113, third paragraph, point (c)(i), as amended by Regulation (EU) 2026/1744",
        "date_annex_i": "Article 113, third paragraph, point (c)(ii), as amended by Regulation (EU) 2026/1744",
        "date_annex_iii_original": "Original Article 113(3)(c): Chapter III, Sections 1-3 applied from 2 August 2026",
        "date_annex_i_original": "Original Article 113(3)(c): Article 6(1) and corresponding obligations applied from 2 August 2027",
        "date_article5_new": "Article 113, third paragraph, point (a), as amended by Regulation (EU) 2026/1744",
        "date_art50_transition": "Article 111(4), as amended by Regulation (EU) 2026/1744",
        "date_article4_amended": "Article 1(5) and Article 4, Regulation (EU) 2026/1744",
    }
    for date_id, citation in date_articles.items():
        existing[date_id]["article"] = citation
    edge("date_annex_iii_original", "SUPERSEDED_BY", "date_annex_iii")
    edge("date_annex_i_original", "SUPERSEDED_BY", "date_annex_i")

    add(node("minimal_risk_baseline", "RiskCategory", "Minimum-risk screening baseline", "No selected high-risk, prohibited or Article 50 trigger. This baseline does not exempt an AI system from the Act's scope or other applicable law.", article="Articles 4 and 95"))
    add(node("ai_literacy", "Obligation", "Support AI literacy (Article 4)", "Providers and deployers must take measures supporting the AI literacy development of staff and other people operating or using AI on their behalf. Consider knowledge, experience, education, training, use context and affected people. No specific literacy level must be guaranteed for any individual.", article="Article 4(1)", effective_date="2025-02-02"))
    add(node("voluntary_ai_codes", "VoluntaryCode", "Voluntary AI codes of conduct (Article 95)", "Voluntary codes may cover selected high-risk system requirements for non-high-risk systems and voluntary objectives for all AI systems, including trustworthy-AI ethics, environmental sustainability, AI literacy, inclusive and diverse design and participation, and preventing harm to vulnerable people, accessibility and gender equality. This is not a mandatory operator duty.", article="Article 95(1)-(3)", voluntary=True))
    edge("minimal_risk_baseline", "REQUIRES", "ai_literacy")
    edge("minimal_risk_baseline", "OFFERS_OPTIONAL_CODE", "voluntary_ai_codes")
    edge("ai_literacy", "DEFINED_IN", "article_4")
    edge("ai_literacy", "APPLIES_FROM", "date_article4")
    edge("ai_literacy", "AMENDED_FROM", "date_article4_amended")
    edge("voluntary_ai_codes", "DEFINED_IN", "article_95")

    # High-risk system requirements are provider duties (Article 16), never deployer duties.
    existing["provider_obligations"].update({
        "title": "Provider responsibility to ensure high-risk system compliance",
        "summary": "The provider must ensure that the high-risk AI system complies with the requirements in Chapter III, Section 2, and must meet the provider obligations listed in Article 16.",
        "article": "Article 16",
        "source": LAW,
        "effective_date": "2027-12-02",
    })
    edge("provider_obligations", "APPLIES_FROM", "date_annex_i")
    existing["ai_act"]["effective_date"] = "2024-08-01"
    existing["ai_act"]["article"] = "Article 113"
    existing["prohibited_practices"].pop("effective_date", None)
    existing["high_risk_annex_i"].update({
        "summary": "High-risk classification under Article 6(1) requires a product or safety component covered by Annex I and a required third-party conformity assessment. Article 6(1a)-(1c) exclude certain solely non-safety uses unless system failure would endanger health or safety, and exclude conformity assessment required solely for risks unrelated to health or safety.",
        "article": "Article 6(1), (1a)-(1c), (113); Annex I",
        "source": LAW,
    })
    provider_duties = [
        ("risk_management", "Article 9", "Establish, implement, document and maintain a risk management system throughout the AI system lifecycle."),
        ("data_governance", "Article 10", "Apply the required data and data-governance practices to training, validation and testing data."),
        ("technical_documentation", "Article 11", "Draw up and keep the technical documentation required for the high-risk AI system."),
        ("record_keeping", "Article 12", "Design the system to enable automatic event logging and retain logs under the provider's control."),
        ("transparency_instructions", "Article 13", "Provide deployers with the information and instructions needed to interpret and use the system."),
        ("human_oversight", "Article 14", "Human oversight: design the system and its human-machine interface so that natural persons can effectively oversee its operation."),
        ("accuracy_robustness_cybersecurity", "Article 15", "Meet applicable accuracy, robustness and cybersecurity requirements throughout the lifecycle."),
        ("provider_quality_management", "Article 17", "Put a documented quality management system in place."),
        ("provider_documentation_retention", "Article 18", "Keep the technical documentation, conformity assessment records and EU declaration available for the required period."),
        ("provider_logs_retention", "Article 19", "Keep automatically generated logs under the provider's control for the required period."),
        ("provider_corrective_action", "Article 20", "Take corrective action and provide required information and cooperation when the system is non-compliant or presents a risk."),
        ("provider_authority_cooperation", "Article 21", "Upon a reasoned request, provide the competent authority with the information and documentation needed to demonstrate compliance, in an accessible form, and cooperate with the authority's action."),
        ("provider_conformity_assessment", "Article 43", "Carry out the applicable conformity assessment procedure before placing the system on the market or putting it into service."),
        ("provider_eu_declaration", "Article 47", "Draw up a written EU declaration of conformity for each high-risk AI system."),
        ("provider_ce_marking", "Article 48", "Affix the CE marking visibly, legibly and indelibly, subject to applicable rules."),
        ("provider_registration", "Article 49", "Register the provider and high-risk AI system in the EU database where required."),
        ("provider_post_market_monitoring", "Article 72", "Establish and document a post-market monitoring system proportionate to the technology and risks."),
        ("provider_serious_incidents", "Article 73", "Report serious incidents to the relevant market surveillance authorities under applicable timelines."),
    ]
    display_titles = {
        "risk_management": "Risk management system",
        "data_governance": "Data and data governance",
        "technical_documentation": "Technical documentation",
        "record_keeping": "Automatic logging",
        "transparency_instructions": "Information for deployers",
        "human_oversight": "Human oversight (Article 14)",
        "accuracy_robustness_cybersecurity": "Accuracy, robustness and cybersecurity",
    }
    for duty_id, article, summary in provider_duties:
        article_no = article.split()[-1]
        current = existing.get(duty_id, node(duty_id, "Obligation", f"Provider - {article}", summary, article=article))
        current.update({"label": "Obligation", "title": display_titles.get(duty_id, f"Provider - {article}"), "summary": summary,
                        "article": article, "source": LAW, "effective_date": "2027-12-02"})
        add(current)
        edge(duty_id, "BINDS", "role_provider")
        edge(duty_id, "DEFINED_IN", "article_" + article_no)
        edge("high_risk_annex_iii", "REQUIRES", duty_id)
        edge("high_risk_annex_i", "REQUIRES", duty_id)
        edge(duty_id, "APPLIES_FROM", "date_annex_i")
        if 9 <= int(article_no) <= 15:
            edge(duty_id, "ENSURED_BY", "provider_obligations")

    # Deployer duties are separated by paragraph so every conclusion can cite its own rule.
    deployer_duties = [
        ("deployer_use_as_instructed", "Article 26(1)", "Use the high-risk AI system in accordance with its instructions for use."),
        ("deployer_human_oversight", "Article 26(2)", "Assign human oversight to natural persons with the necessary competence, training, authority and support."),
        ("deployer_input_data", "Article 26(4)", "Ensure input data is relevant and sufficiently representative for the intended purpose, to the extent the deployer controls the data."),
        ("deployer_monitoring_and_notice", "Article 26(5)", "Monitor operation in line with instructions and notify relevant parties when use may present a risk or a serious incident occurs."),
        ("deployer_log_retention", "Article 26(6)", "Keep automatically generated logs under the deployer's control for an appropriate period of at least six months, unless other Union or national law provides otherwise."),
        ("deployer_worker_notice", "Article 26(7)", "Inform workers and their representatives before putting a high-risk AI system to use in the workplace."),
        ("deployer_affected_person_notice", "Article 26(11)", "Inform natural persons that they are subject to the use of a high-risk AI system where the provision applies."),
        ("deployer_fundamental_rights_assessment", "Article 27(1)", "Before deployment, assess fundamental-rights impacts when the deployer is a public body, a private entity providing public services, or deploys an Annex III point 5(b) or 5(c) system; the Article 27(1) exclusion for point 2 applies."),
        ("deployer_explanation_right", "Article 86(1)", "Provide an affected person with a clear and meaningful explanation when an Annex III high-risk system output supports an adverse decision with legal or similarly significant effects, subject to the statutory scope and exceptions."),
    ]
    for duty_id, article, summary in deployer_duties:
        article_no = article.split("(")[0].split()[-1]
        add(node(duty_id, "Obligation", f"Deployer - {article}", summary, article=article, effective_date="2027-12-02"))
        edge(duty_id, "BINDS", "role_deployer")
        edge(duty_id, "DEFINED_IN", "article_" + article_no)
        edge("high_risk_annex_iii", "REQUIRES", duty_id)
        if duty_id not in {"deployer_fundamental_rights_assessment", "deployer_explanation_right"}:
            edge("high_risk_annex_i", "REQUIRES", duty_id)
            edge(duty_id, "APPLIES_FROM", "date_annex_i")
    for point_code in ("5(b)", "5(c)"):
        point_id = "annex_iii_" + point_code.lower().replace("(", "").replace(")", "")
        edge("deployer_fundamental_rights_assessment", "ONLY_WHEN", point_id)

    # Article 6(3) exception: all safety conditions and at least one task condition.
    edges.discard(("article_6_3_exception", "REQUIRES_ALL", "exception_no_material_influence"))
    add(node("article_6_3_exception", "Exception", "Article 6(3) Annex III exception", "An Annex III system may qualify as not high-risk only where it poses no significant risk of harm to health, safety or fundamental rights, including because it does not materially influence decision-making, and performs at least one qualifying limited task.", article="Article 6(3)"))
    exception_follow_up = [
        ("article_6_4_assessment_record", "Article 6(4)", "Document the provider's Article 6(3) assessment before placing the system on the market or putting it into service."),
        ("article_49_2_exception_registration", "Article 49(2)", "Before placing on the market or putting into service, register the provider and an Annex III system the provider has classified as not high-risk under Article 6(3)."),
    ]
    for duty_id, article, summary in exception_follow_up:
        article_no = article.split("(")[0].split()[-1]
        add(node(duty_id, "Obligation", f"Provider - {article}", summary, article=article, effective_date="2027-12-02"))
        edge("article_6_3_exception", "REQUIRES", duty_id)
        edge(duty_id, "BINDS", "role_provider")
        edge(duty_id, "DEFINED_IN", "article_" + article_no)
        edge(duty_id, "APPLIES_FROM", "date_annex_iii")
    add(node("exception_no_significant_risk", "ExceptionCondition", "No significant risk of harm", "The system poses no significant risk of harm to health, safety or fundamental rights, including because it does not materially influence the outcome of decision-making.", article="Article 6(3)"))
    add(node("exception_no_material_influence", "ExceptionCondition", "No material influence on decisions", "The system does not materially influence the outcome of decision-making.", article="Article 6(3)"))
    tasks = [
        ("exception_narrow_procedural", "Narrow procedural task", "Perform a narrow procedural task."),
        ("exception_improve_human_work", "Improve the result of a completed human activity", "Improve the result of a previously completed human activity."),
        ("exception_pattern_detection", "Detect patterns or deviations", "Detect decision-making patterns or deviations from prior patterns and is not intended to replace or influence the previously completed human assessment without proper human review."),
        ("exception_preparatory", "Preparatory task", "Perform a preparatory task to an assessment relevant for Annex III use cases."),
    ]
    for tid, title, summary in tasks:
        add(node(tid, "ExceptionTask", title, summary, article="Article 6(3)(a)-(d)"))
        edge("article_6_3_exception", "REQUIRES_ANY", tid)
    edge("article_6_3_exception", "REQUIRES_ALL", "exception_no_significant_risk")
    edge("article_6_3_exception", "CONSIDERED_WITH", "exception_no_material_influence")
    for aid in [n["id"] for n in existing.values() if n["label"] == "AnnexIIIPoint"]:
        edge("article_6_3_exception", "MAY_EXEMPT", aid)
    add(node("profiling_natural_persons", "Profiling", "Profiling of natural persons", "An AI system that performs profiling of natural persons within the meaning of Article 4(4) GDPR is always considered high-risk under Article 6(3), regardless of the exception conditions.", article="Article 6(3); GDPR Article 4(4)"))
    edge("profiling_natural_persons", "OVERRIDES", "article_6_3_exception")
    edge("article_6_3_exception", "DEFINED_IN", "article_6")

    # Rebuild role bindings from the audited duty definitions; discard legacy umbrella links.
    edges = {item for item in edges if item[1] != "BINDS"}
    # Make the duties bind explicit actor roles and provisions.
    for duty_id in [n["id"] for n in existing.values() if n["label"] == "Obligation"]:
        duty = existing[duty_id]
        article_text = duty.get("article", "")
        if duty_id.startswith("deployer") or duty_id == "emotion_biometric_notice" or ("Article 26" in article_text) or ("Article 50(3)" in article_text) or ("Article 50(4)" in article_text):
            edge(duty_id, "BINDS", "role_deployer")
        elif duty_id == "ai_literacy":
            edge(duty_id, "BINDS", "role_provider")
            edge(duty_id, "BINDS", "role_deployer")
        else:
            edge(duty_id, "BINDS", "role_provider")
        for token in [p.split(";")[0].strip() for p in article_text.split(" and ")]:
            import re
            match = re.search(r"(?:Article\s+|Articles\s+)(\d+)", token)
            if match:
                aid = "article_" + match.group(1)
                if aid in existing:
                    edge(duty_id, "DEFINED_IN", aid)
        if duty.get("effective_date"):
            wanted = {"2027-12-02": "date_annex_iii", "2028-08-02": "date_annex_i", "2026-08-02": "date_article50", "2025-08-02": "date_gpai_application"}.get(duty["effective_date"])
            if wanted:
                edge(duty_id, "APPLIES_FROM", wanted)
        if duty_id == "gpai_systemic_risk":
            edge(duty_id, "DEFINED_IN", "article_55")

    for rid, cat, date_id in [("high_risk_annex_iii", "RiskCategory", "date_annex_iii"), ("high_risk_annex_i", "RiskCategory", "date_annex_i"), ("limited_risk_transparency", "RiskCategory", "date_article50")]:
        edge(rid, "APPLIES_FROM", date_id)
    edges = {e for e in edges if not (e[0] == "high_risk_annex_i" and e[1] == "REQUIRES" and e[2] == "provider_registration")}
    for source_id, date_id in [("gpai_model", "date_gpai_transition"), ("limited_risk_transparency", "date_art50_transition")]:
        edge(source_id, "HAS_TRANSITION_DATE", date_id)
    # Article 53 applies to providers of GPAI models. A downstream AI-system
    # provider integrating a third-party model is the recipient of information,
    # not the operator on whom Article 53 places the model-provider duties.
    add(node("third_party_gpai_model", "ModelCategory", "Third-party GPAI model used in an AI system",
             "A downstream AI-system provider integrates a general-purpose AI model supplied by another provider.",
             article="Article 53(1)(b)"))
    add(node("gpai_downstream_information_right", "LegalNote", "Information from the GPAI model provider",
             "The GPAI model provider must draw up, keep up to date and make available information and documentation to AI-system providers intending to integrate the model.",
             article="Article 53(1)(b)", source=LAW))
    existing["gpai_downstream_information_right"]["article"] = "Article 53(1)(b)"
    add(node("gpai_documentation", "Obligation", "GPAI model-provider obligations",
             "The provider of a general-purpose AI model must meet the applicable Article 53(1) duties. For models placed on the market before 2 August 2025, the necessary compliance steps are due by 2 August 2027.",
             article="Article 53(1); Article 111(3)", source=LAW, effective_date="2025-08-02",
             transition_date="2027-08-02"))
    edges = {e for e in edges if e[0] not in {"gpai_model", "gpai_documentation", "gpai_systemic_risk", "third_party_gpai_model"}}
    edge("gpai_model", "REQUIRES", "gpai_documentation")
    edge("gpai_documentation", "BINDS", "role_provider")
    edge("gpai_documentation", "DEFINED_IN", "article_53")
    edge("gpai_documentation", "APPLIES_FROM", "date_gpai_application")
    edge("gpai_documentation", "HAS_TRANSITION_DATE", "date_gpai_transition")
    edge("gpai_model", "MAY_REQUIRE", "gpai_systemic_risk")
    existing["gpai_systemic_risk"].update({
        "title": "Additional obligations for GPAI models with systemic risk",
        "summary": "Providers of GPAI models classified as presenting systemic risk must meet the additional model-level obligations in Article 55, including model evaluation, risk assessment and mitigation, serious incident reporting, and cybersecurity.",
        "article": "Article 55",
        "source": LAW,
        "effective_date": "2025-08-02",
    })
    edge("gpai_systemic_risk", "BINDS", "role_provider")
    edge("gpai_systemic_risk", "DEFINED_IN", "article_55")
    edge("gpai_systemic_risk", "APPLIES_FROM", "date_gpai_application")
    edge("third_party_gpai_model", "PROVIDES_INFORMATION_FOR", "gpai_downstream_information_right")
    edge("gpai_downstream_information_right", "DEFINED_IN", "article_53")
    edge("gpai_downstream_information_right", "APPLIES_FROM", "date_gpai_application")
    for a, rel, b in edges:
        pass
    edges = {e for e in edges if e[0] in existing and e[2] in existing}
    data["version"] = "2026-12-08-gpai-provider-scope-v11"
    data["sources"]["ai_act"] = LAW
    data["sources"]["omnibus"] = "Regulation (EU) 2026/1744 (Digital Omnibus on AI): https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng"
    data["nodes"] = sorted(existing.values(), key=lambda n: n["id"])
    data["edges"] = [{"from": a, "type": rel, "to": b} for a, rel, b in sorted(edges)]
    SOURCE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Expanded graph source to {len(data['nodes'])} nodes and {len(data['edges'])} relationships.")

if __name__ == "__main__":
    main()
