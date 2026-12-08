"""Expand compact Annex III and Article 5 legal definitions into the graph source."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "ai_act.json"
LAW = "Regulation (EU) 2024/1689, consolidated text dated 27 July 2026. https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng"
OMNIBUS = "Regulation (EU) 2024/1689, Article 5(1), points (ba) and (bb), as amended by Regulation (EU) 2026/1744; consolidated text dated 27 July 2026. https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/oj/eng"

AREAS = [
    ("biometrics", "Biometrics", "1(a)|Remote biometric identification systems|1(b)|Remote biometric identification systems intended for post-remote biometric identification|1(c)|Biometric categorisation systems based on sensitive or protected characteristics or inferred characteristics"),
    ("critical_infrastructure", "Critical infrastructure", "2|Safety components in the management and operation of critical digital infrastructure, road traffic, or the supply of water, gas, heating or electricity"),
    ("education", "Education and vocational training", "3(a)|Determine access or admission or assign persons to education and vocational training institutions|3(b)|Evaluate learning outcomes, including outcomes used to steer learning|3(c)|Assess the appropriate level of education for an individual or materially influence access to education|3(d)|Monitor and detect prohibited student behaviour during tests"),
    ("employment", "Employment, workers management and access to self-employment", "4(a)|Recruitment or selection, including targeted job advertisements, filtering applications and evaluating candidates|4(b)|Make decisions affecting terms of work-related relationships, promotion or termination; allocate tasks based on individual behaviour or personal traits; or monitor and evaluate performance"),
    ("essential_services", "Access to and enjoyment of essential private and public services and benefits", "5(a)|Evaluate eligibility for essential public assistance benefits and services, including decisions to grant, reduce, revoke or reclaim them|5(b)|Evaluate creditworthiness or establish a credit score, except systems used for detecting financial fraud|5(c)|Evaluate risk and pricing for natural persons in life and health insurance|5(d)|Evaluate and classify emergency calls, dispatch or prioritise emergency response, including police, fire, medical aid and patient triage"),
    ("law_enforcement", "Law enforcement", "6(a)|Assess a natural person's risk of becoming a victim of criminal offences|6(b)|Polygraphs or similar tools|6(c)|Evaluate the reliability of evidence during investigation or prosecution of criminal offences|6(d)|Assess the risk of a natural person offending or re-offending, including profiling, subject to statutory limits|6(e)|Profile natural persons in the detection, investigation or prosecution of criminal offences"),
    ("migration", "Migration, asylum and border control management", "7(a)|Polygraphs or similar tools|7(b)|Assess risks posed by a person entering or present in a Member State, including security, irregular migration or health risks|7(c)|Assist examination of asylum, visa or residence applications and related complaints, including assessing evidence reliability|7(d)|Detect, recognise or identify natural persons in migration, asylum or border control, except verification of travel documents"),
    ("justice", "Administration of justice and democratic processes", "8(a)|Assist a judicial authority in researching and interpreting facts or law and applying the law to a concrete set of facts|8(b)|Influence the outcome of an election or referendum or people's voting behaviour, excluding outputs to which people are not directly exposed"),
]

PRACTICES = [
    ("a", "Manipulative or deceptive techniques", "Placing on the market, putting into service or using an AI system deploying subliminal, purposefully manipulative or deceptive techniques with the objective or effect of materially distorting behaviour and causing or being reasonably likely to cause significant harm."),
    ("b", "Exploitation of vulnerabilities", "Placing on the market, putting into service or using an AI system exploiting vulnerabilities due to age, disability or a specific social or economic situation, with the objective or effect of materially distorting behaviour and causing or being reasonably likely to cause significant harm."),
    ("c", "Social scoring", "Evaluating or classifying natural persons or groups over time based on social behaviour or known, inferred or predicted personal characteristics, where the resulting score leads to detrimental treatment in unrelated contexts or treatment unjustified or disproportionate to the behaviour."),
    ("d", "Individual criminal-offence risk prediction", "Assessing or predicting the risk that a natural person will commit a criminal offence based solely on profiling or personality traits and characteristics, subject to the statutory exception for support of a human assessment based on objective and verifiable facts directly linked to criminal activity."),
    ("e", "Untargeted facial-image scraping", "Creating or expanding facial recognition databases through untargeted scraping of facial images from the internet or CCTV footage."),
    ("f", "Emotion inference in workplace or education", "Inferring emotions of a natural person in workplace or education institutions, except for medical or safety reasons."),
    ("g", "Sensitive-trait biometric categorisation", "Biometric categorisation to deduce or infer race, political opinions, trade-union membership, religious or philosophical beliefs, sex life or sexual orientation, subject to the statutory labelling or filtering of lawfully acquired biometric data and law-enforcement use exception."),
    ("h", "Real-time remote biometric identification for law enforcement", "Using real-time remote biometric identification in publicly accessible spaces for law-enforcement purposes, unless and only to the extent strictly necessary for the listed targeted purposes and subject to authorisation and safeguards."),
    ("ba", "Non-consensual intimate material", "Placing on the market, putting into service or using an AI system that generates or manipulates image, audio or video content constituting pornographic or intimate material depicting an identifiable real person without that person's consent."),
    ("bb", "Child sexual abuse material", "Placing on the market, putting into service or using an AI system that generates or manipulates image, audio or video content constituting child sexual abuse material within the cited Directive, subject to the statutory defence and safeguards."),
]

def node(id: str, label: str, title: str, summary: str, source: str = LAW, article: str = "", **extra):
    return {"id": id, "label": label, "title": title, "summary": summary, "source": source, "article": article, "needs_review": False, **extra}

def main() -> None:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    existing = {n["id"]: n for n in data["nodes"]}
    edges = {(e["from"], e["type"], e["to"]) for e in data["edges"]}
    def add(n):
        existing[n["id"]] = n
    def edge(a, rel, b):
        edges.add((a, rel, b))

    # Exact Annex III point texts, attached to their eight statutory areas.
    for code, title, packed in AREAS:
        area_id = f"annex_iii_area_{code}"
        add(node(area_id, "AnnexIIIArea", title, f"Annex III area {code}: {title}.", article="Annex III"))
        edge("ai_act", "DEFINES", area_id)
        parts = packed.split("|")
        for point, summary in zip(parts[::2], parts[1::2]):
            point_id = "annex_iii_" + point.lower().replace("(", "").replace(")", "")
            add(node(point_id, "AnnexIIIPoint", f"Annex III point {point}", summary, article=f"Annex III, point {point}", point_code=point, area_code=code))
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
        source = OMNIBUS if code in {"ba", "bb"} else LAW
        article = f"Article 5(1)({code})" + ({"ba": ", (1a)", "bb": ", (1b)"}.get(code, ""))
        add(node(pid, "ProhibitedPractice", f"Article 5(1)({code}) — {title}", summary, source, article, practice_code=code, effective_date="2026-12-02" if code in {"ba", "bb"} else "2025-02-02"))
        edge("prohibited_practices", "INCLUDES", pid)
        edge(pid, "APPLIES_FROM", date)
    # Reclassify the generic umbrella to avoid treating it as an actual point.
    existing["prohibited_practices"]["label"] = "RiskCategory"

    # Explicit, reusable Article, Role and ApplicationDate nodes.
    articles = ["4", "5", "6", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "26", "27", "43", "47", "48", "49", "50", "51", "52", "53", "54", "55", "72", "73", "86", "95", "111", "113", "Annex III"]
    for art in articles:
        aid = "article_" + art.lower().replace(" ", "_")
        add(node(aid, "Article", f"Article {art}" if art != "Annex III" else "Annex III", f"Legal provisions in {art} of the EU AI Act.", article=f"Article {art}" if art != "Annex III" else "Annex III"))
        edge("ai_act", "HAS_PROVISION", aid)
    for role, name in [("provider", "Provider"), ("deployer", "Deployer")]:
        add(node("role_" + role, "Role", name, f"An actor with the role of {name.lower()} under the AI Act.", article="Article 3(3)"))
    dates = [
        ("date_article4", "2025-02-02", "Application of Article 4 AI literacy measures"),
        ("date_article5_general", "2025-02-02", "Application of Article 5(1)(a)-(h)"),
        ("date_article5_new", "2026-12-02", "Application of Article 5(1)(ba) and (bb)"),
        ("date_article50", "2026-08-02", "Application of Article 50"),
        ("date_annex_iii", "2027-12-02", "Application of Annex III high-risk obligations"),
        ("date_annex_i", "2028-08-02", "Application of Annex I product high-risk rules"),
        ("date_gpai_application", "2025-08-02", "Application of GPAI model provider obligations"),
        ("date_gpai_transition", "2027-08-02", "Compliance deadline for pre-existing GPAI models"),
        ("date_art50_transition", "2026-12-02", "Compliance deadline for pre-existing Article 50(2) systems"),
    ]
    for did, date, title in dates:
        add(node(did, "ApplicationDate", title, title + ".", article="Article 113 and relevant provision", effective_date=date, date=date))

    add(node("minimal_risk_baseline", "RiskCategory", "Minimum-risk screening baseline", "No selected high-risk, prohibited or Article 50 trigger. This baseline does not exempt an AI system from the Act's scope or other applicable law.", article="Articles 4 and 95"))
    add(node("ai_literacy", "Obligation", "Support AI literacy (Article 4)", "Providers and deployers must take measures supporting the AI literacy development of staff and other people operating or using AI on their behalf. Consider knowledge, experience, education, training, use context and affected people. No specific literacy level must be guaranteed for any individual.", article="Article 4(1)", effective_date="2025-02-02"))
    add(node("voluntary_ai_codes", "VoluntaryCode", "Voluntary AI codes of conduct (Article 95)", "Voluntary codes may cover selected high-risk system requirements for non-high-risk systems and voluntary objectives for all AI systems, including trustworthy-AI ethics, environmental sustainability, AI literacy, inclusive and diverse design and participation, and preventing harm to vulnerable people, accessibility and gender equality. This is not a mandatory operator duty.", article="Article 95(1)-(3)", voluntary=True))
    edge("minimal_risk_baseline", "REQUIRES", "ai_literacy")
    edge("minimal_risk_baseline", "OFFERS_OPTIONAL_CODE", "voluntary_ai_codes")
    edge("ai_literacy", "DEFINED_IN", "article_4")
    edge("ai_literacy", "APPLIES_FROM", "date_article4")
    edge("voluntary_ai_codes", "DEFINED_IN", "article_95")

    # High-risk system requirements are provider duties (Article 16), never deployer duties.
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
        current = existing.get(duty_id, node(duty_id, "Obligation", f"Provider — {article}", summary, article=article))
        current.update({"label": "Obligation", "title": display_titles.get(duty_id, f"Provider - {article}"), "summary": summary,
                        "article": article, "source": LAW, "effective_date": "2027-12-02"})
        add(current)
        edge(duty_id, "BINDS", "role_provider")
        edge(duty_id, "DEFINED_IN", "article_" + article_no)
        edge("high_risk_annex_iii", "REQUIRES", duty_id)
        edge("high_risk_annex_i", "REQUIRES", duty_id)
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
        add(node(duty_id, "Obligation", f"Deployer — {article}", summary, article=article, effective_date="2027-12-02"))
        edge(duty_id, "BINDS", "role_deployer")
        edge(duty_id, "DEFINED_IN", "article_" + article_no)
        edge("high_risk_annex_iii", "REQUIRES", duty_id)
        edge("high_risk_annex_i", "REQUIRES", duty_id)
    for point_code in ("5(b)", "5(c)"):
        point_id = "annex_iii_" + point_code.lower().replace("(", "").replace(")", "")
        edge("deployer_fundamental_rights_assessment", "ONLY_WHEN", point_id)

    # Article 6(3) exception: all safety conditions and at least one task condition.
    add(node("article_6_3_exception", "Exception", "Article 6(3) Annex III exception", "An Annex III system is not high-risk only where it poses no significant risk of harm to health, safety or fundamental rights, including because it does not materially influence decision-making, and performs at least one qualifying limited task. A system profiling natural persons is always high-risk.", article="Article 6(3)"))
    exception_follow_up = [
        ("article_6_4_assessment_record", "Article 6(4)", "Document the provider's Article 6(3) assessment before placing the system on the market or putting it into service."),
        ("article_49_2_exception_registration", "Article 49(2)", "Before placing on the market or putting into service, register the provider and an Annex III system the provider has classified as not high-risk under Article 6(3)."),
    ]
    for duty_id, article, summary in exception_follow_up:
        article_no = article.split("(")[0].split()[-1]
        add(node(duty_id, "Obligation", f"Provider — {article}", summary, article=article, effective_date="2027-12-02"))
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
    edge("article_6_3_exception", "REQUIRES_ALL", "exception_no_material_influence")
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
            for article_number in ["51", "52", "53", "54", "55"]:
                edge(duty_id, "DEFINED_IN", "article_" + article_number)

    for rid, cat, date_id in [("high_risk_annex_iii", "RiskCategory", "date_annex_iii"), ("high_risk_annex_i", "RiskCategory", "date_annex_i"), ("limited_risk_transparency", "RiskCategory", "date_article50")]:
        edge(rid, "APPLIES_FROM", date_id)
    for source_id, date_id in [("gpai_model", "date_gpai_transition"), ("limited_risk_transparency", "date_art50_transition")]:
        edge(source_id, "HAS_TRANSITION_DATE", date_id)
    for a, rel, b in edges:
        pass
    edges = {e for e in edges if e[0] in existing and e[2] in existing}
    data["version"] = "2026-12-08-phase9-graph-v3"
    data["nodes"] = sorted(existing.values(), key=lambda n: n["id"])
    data["edges"] = [{"from": a, "type": rel, "to": b} for a, rel, b in sorted(edges)]
    SOURCE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Expanded graph source to {len(data['nodes'])} nodes and {len(data['edges'])} relationships.")

if __name__ == "__main__":
    main()
