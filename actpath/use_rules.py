"""Everyday-English rules for the Annex III uses, for descriptions that never use the legal words.

Each use is recognised when every concept of one of its alternatives occurs in the text (and no veto does): who
the AI is about (pupils, job applicants, borrowers), what it decides or does to them (grades, filters, approves),
and, where the Act needs it, the setting (police, border, public authority). A concept is one regular expression
over the lower-cased text, written for plain, vague or slangy English ("watches kids don't copy", "who to let go").

The rules only suggest a use for the person to confirm in the wizard; they never decide the legal outcome.
"""

from __future__ import annotations

import re

# --- concepts --------------------------------------------------------------------------------------------------
_PUPILS = r"\b(students?|pupils?|kids?|children|learners?|class(?:mates|room)?|schoolchildren|teens?|candidates sitting)\b"
_EXAM = r"\b(exams?|tests?|quiz(?:zes)?|finals?|assessments?|exam hall|homework)\b"
_EDU_PLACE = r"\b(schools?|universit\w*|college|degree|programmes?|programs?|course|mba|academy|kindergarten|nursery|faculty)\b"

CONCEPTS: dict[str, str] = {
    # 1 biometrics
    "face_or_biometric": r"\b(faces?|facial|face scans?|biometric\w*|fingerprints?|iris|gait)\b",
    "camera": r"\b(cameras?|cams?|cctv|webcams?|footage|video feeds?|stage cams)\b",
    "identify_person": r"\b(who (?:it|they|he|she) (?:might|may|could) be|find (?:the|a|that) person|identif\w*|recogni[sz]\w*|match\w*|look\w* (?:them|him|her|people) up|who (?:someone|somebody|they|he|she|people|\w+ people) (?:is|are)"
                       r"|who \w+ (?:is|are)|watchlists?|ban(?:ned)? list|banned|blacklist\w*|against (?:a|the|our) (?:list|database|watchlist))\b",
    "known_person": r"\b(known|repeat|past|banned|wanted)\s+(?:\w+\s+)?(thie(?:f|ves)|shoplifters?|troublemakers?|offenders?|criminals?|people|persons|suspects?)\b",
    "arrives": r"\b(walks? in|comes? in|enters? (?:the )?(?:shop|store|mall|premises|building)|at the (?:door|entrance))\b",
    "verification_only": r"\b(unlock\w*|log(?:s|ging)? ?in|sign(?:s|ing)? in|own phone|verify (?:that )?(?:it'?s|the) (?:owner|user|account holder)|face id)\b",
    "protected_trait": r"\b(gender|sex|how old|age (?:groups?|brackets?|ranges?)|their age|man or (?:a )?woman|male or female|disabilit\w*)\b",
    "categorise": r"\b(categori[sz]\w*|sorts?|sorting|classif\w*|guess\w*|estimat\w*|groups?|brackets?|works? out|tells?|picks?)\b",
    "emotion": r"\b(emotions?|emotional|moods?|feelings?|angry|anger|annoyed|frustrat\w*|happy|sad|excited|bored|stressed|nervous|upset|engaged)\b",
    "sense": r"\b(detect\w*|reads?|reading|measur\w*|analy[sz]\w*|tells?|flags?|guess\w*|estimat\w*|recogni[sz]\w*|infer\w*|track\w*|monitor\w*|see (?:if|whether|how)|listens?|watch\w*|scor\w*|works? out)\b",
    "biometric_channel": r"\b(cameras?|webcams?|cctv|faces?|facial|voices?|microphones?|listens?|listening|tone of voice|expressions?)\b",
    # 2 critical infrastructure
    "infrastructure": r"\b(water (?:supply|network|mains|pipes|treatment)|drinking[- ]water|valves|gas (?:pipelines?|network|supply|pressure|grid)|oil pipelines?"
                      r"|electricity|power grid|power operator|transmission lines|the grid|electricity grid|grid (?:load|operator|balancing)|substations?|traffic lights?|traffic signals?|junctions|district heating|power plant)\b",
    "operate": r"\b(controls?|controlling|decides?|open\w*|clos\w*|shut\w*|sheds?|shedding|balanc\w*|switch\w*|regulat\w*|automatically|runs?|steers?|sets? the timing)\b",
    # 3 education
    "pupils": _PUPILS,
    "exam": _EXAM,
    "edu_place": _EDU_PLACE,
    "admit": r"\b(admi(?:t|ts|tted|ssions?)|gets? (?:a place|into)|get (?:a place|into)|places? (?:at|in)|enrol\w*|who gets in|accept\w*|reject\w*|applicants?|applications?)\b",
    "decide": r"\b(decid\w*|picks?|choos\w*|selects?|ranks?|ranking|auto-rejects?|rejects?|approv\w*|filters?|says? who|who gets)\b",
    # A grading verb with the pupils or their work right after it ("marks the kids homework"), or what they learned.
    "grade": r"\b(?:marks?|marking|grades?|grading|scor\w*|correct(?:s|ing)?|evaluat\w*|assess\w*)\b(?!\W+(?:for|to|of|on)\b)(?:\W+[\w']+){0,4}?\W+(?:homework|essays?|exams?|tests?|coursework|assignments?"
             r"|students?|pupils?|kids?|children|learners?|papers|work)\b|\b(?:decides? if they pass|pass or fail|what (?:the )?(?:students?|pupils?|kids|they) (?:have )?learn\w*)",
    "student_work": r"\b(homework|essays?|exams?|tests?|coursework|assignments?|students?|pupils?|kids)\b",
    "level": r"\b(placement|which level|what level|(?:advanced|basic|higher|lower|top|bottom) or (?:the )?(?:advanced|basic|higher|lower|top|bottom)"
             r"|academic or (?:the )?vocational|vocational track|which (?:group|class|track|stream|set)|puts? (?:children|kids|students|pupils) into|level of \w+ class)\b",
    "cheating": r"\b(cheat\w*|crib\w*|cop(?:y|ying|ies) (?:off|from|each other|answers)|copying|look\w* away|someone else (?:is )?in the room|proctor\w*|invigilat\w*)\b",
    "watch_for": r"\b(watch\w*|monitor\w*|catch\w*|checks?|spots?|detects?|flags?|make sure|ensure|see if|know if|keeps? an eye)\b(?:\W+\w+){0,4}?\W+(?:don'?t |do not |doesn'?t |not |aren'?t |are not )?(cop(?:y|ies|ying)|cheat\w*)\b",
    "game": r"\b(games?|cards|poker|board game|chess|play (?:a|as))\b",
    # 4 employment
    "job": r"\b(cvs?|resumes?|résumés?|job (?:postings?|ads?|openings?|offers?|applications?)|open (?:positions|roles|jobs)|vacanc\w*|job ?seekers?"
           r"|linkedin profiles|hir(?:e|es|ing)(?!\s+(?:\w+\s+)?(?:equipment|cars?|vans?|tools?|machines?|machinery|scaffold\w*|venues?|rooms?))|recruit\w*(?!\s+into)|for (?:the|a|an|our|every|each) (?:job|role|position))\b",
    "applicant": r"\b(candidates?|applicants?)\b",
    "other_applicant": r"\b(loans?|credit|mortgages?|insur\w*|visas?|asylum|admissions?|universit\w*|college|schools?|degree|programmes?|programs?|mba|benefits?|elections?|voters?|permits?)\b",
    "job_pick": r"\b(picks?|choos\w*|selects?|filters?|screens?|ranks?|scor\w*|sorts?|sorting|shortlist\w*|tells? us who|who to (?:call|interview|hire|invite)|best (?:ppl|people|candidates|ones)"
                r"|good ones|fit score|decid\w*|moves? on|rejects?)\b",
    "workers": r"\b(employees?|staff|workers?|drivers?|couriers?|riders?|pickers?|agents|nurses?|team members|workforce|my people|warehouse)\b",
    "work_decision": r"\b(let (?:\w+ )?go|who to (?:fire|promote|dismiss|lay off)|fire[ds]?|firing|promot\w*|bonus\w*|assigns? shifts|shifts? automatically|lowers? \w+'?s? priority"
                     r"|productivity scores?|performance (?:scores?|reviews?|ratings?)|(?:tracks?|watch\w*|monitor\w*|measur\w*) how (?:fast|quickly|much|long)|(?:moved|put|assigned) (?:on)?to (?:\w+ )?shifts?|decides? which (?:drivers|couriers|riders|staff|workers|employees) get"
                     r"|keeps? an eye on what|deserve a promotion|dismiss\w*|lay(?:s|ing)? off|warnings?)\b",
    "self_declared": r"\b(availability they enter|they enter themselves|their own availability|self-reported)\b",
    # 5 essential services
    "public_benefit": r"\b(allowances?|welfare|unemployment (?:payments?|benefits?)|social security|childcare support|public (?:support|assistance|aid|housing)|free healthcare"
                      r"|healthcare treatment|state pension|benefits? office|social assistance|housing (?:allowance|benefit|support))\b",
    "entitle": r"\b(decid\w*|who gets|who is entitled|entitle\w*|qualif\w*|eligib\w*|lose|approv\w*|den(?:y|ies|ied)|grants?|cuts?|stops?)\b",
    "credit": r"\b(loans?|credit(?! card payments)|mortgages?|bnpl|buy now pay later|pay (?:it )?back|repay\w*|lend\w*|financing)\b",
    "credit_decide": r"\b(decid\w*|approv\w*|rejects?|den(?:y|ies|ied)|who gets|can get|how much|credit limits?|scor\w*|eligib\w*|works? out if|says? yes or no"
                     r"|(?:whether|if) (?:the |a )?(?:person|customer|client|borrower|applicant|they|someone|people) (?:can|will|would|could) (?:pay|repay))\b",
    "calculator": r"\b(calculators?|monthly payment|fraud\w*)\b",
    "life_health_insurance": r"\b(life insurance|health insurance|health cover|life cover|health insurer|medical insurance)\b|\binsur\w*\b.{0,60}\b(medical|health|life)\b",
    "premium": r"\b(price|pricing|premiums?|pays? per month|how much (?:each|every|a) (?:person|customer) pays|underwrit\w*|risk)\b",
    "emergency": r"\b(ambulances?|emergency calls?|112|911|999|er|a&e|emergency (?:room|department|services)|firefighters|paramedics)\b",
    "prioritise": r"\b(first|ranks?|priorit\w*|urgen\w*|in order|triage|seen first|who gets seen)\b",
    # 6 law enforcement
    "police": r"\b(police|cops?|detectives?|investigators?|law enforcement|prosecutors?|officers|investigations?|criminal (?:case|investigation)s?|probation)\b",
    "victim": r"\b(victims?|harmed again|attacked again|reported abuse|domestic violence)\b",
    "risk_estimate": r"\b(risk|likely|likelihood|chance|predict\w*|estimat\w*|assess\w*)\b",
    "lie": r"\b(lying|lies|liars?|telling the truth|truthful\w*|deception|deceptive|polygraph|lie detector)\b",
    "questioning": r"\b(questioning|interrogat\w*|interviews?|suspects?|statements?)\b",
    "evidence": r"\b(evidence|witness\w*)\b",
    "reliability": r"\b(reliab\w*|trustworth\w*|credib\w*|weigh\w*|how strong)\b",
    "reoffend": r"\b(reoffend\w*|re-offend\w*|commit another (?:crime|offen[cs]e)|break the law again|offend again|got out of prison|released prisoners?|convicted)\b",
    "profile": r"\b(profil\w*)\b",
    "suspects": r"\b(suspects?|persons of interest|crime case|organi[sz]ed crime|investigations?|detectives?|police|law enforcement)\b",
    # 7 migration
    "border": r"\b(borders?|immigration|migrants?|migration|travell?ers|arriving|entering the country|asylum seekers?|refugees|undocumented|crossing)\b",
    "migration_risk": r"\b(security risk|health risk|irregular migration)\b",
    "risk_word": r"\b(risk\w*)\b",
    "border_strong": r"\b(borders?|immigration|migrants?|migration|entering the country|border agency|asylum seekers?)\b",
    "asylum_visa": r"\b(asylum|visas?|residence permits?|refugee status|who can stay|permission to (?:stay|remain))\b",
    "examine": r"\b(picks?|rejections?|fast-track\w*|decid\w*|eligib\w*|approv\w*|rejects?|reviews?|assess\w*|examin\w*|checks?|recommend\w*|says who)\b",
    "identify_who": r"\b(identif\w*|who (?:they|\w+ people) (?:are|is)|who \w+ (?:are|is)|recogni[sz]\w*|match\w*|works? out who)\b",
    # 8 justice and democracy
    "court": r"\b(judges?|courts?|arbitrat\w*|tribunals?|dispute resolution)\b",
    "judicial_task": r"\b(research\w*|apply (?:it|the law)|sentences?|rulings?|verdicts?|decid\w*|propos\w*|suggests?|case law|precedents?)\b",
    "court_lookalike": r"\b(tennis|food|basketball|squash|badminton) courts?\b",
    "voters": r"\b(voters?|electorate|election|referendum|ballot)\b",
    "persuade": r"\b(personali[sz]ed|tailored|targets?|targeting|microtarget\w*|persuas\w*|persuad\w*|swing|sway|change how they vote|change their vote|undecided)\b",
}

# point -> alternatives (all concepts of one alternative must occur) and vetoes (none may occur).
USE_RULES: dict[str, dict[str, list]] = {
    "1(a)": {"any": [["face_or_biometric", "identify_person"], ["camera", "known_person"], ["known_person", "arrives"], ["camera", "identify_person", "police"]], "veto": ["verification_only"]},
    "1(b)": {"any": [["face_or_biometric", "protected_trait", "categorise"], ["camera", "protected_trait", "categorise"]], "veto": []},
    "1(c)": {"any": [["emotion", "biometric_channel", "sense"]], "veto": []},
    "2": {"any": [["infrastructure", "operate"]], "veto": []},
    "3(a)": {"any": [["edu_place", "admit", "decide"]], "veto": []},
    "3(b)": {"any": [["grade", "student_work", "pupils"], ["grade", "student_work", "edu_place"]], "veto": ["game"]},
    "3(c)": {"any": [["level", "pupils"], ["level", "edu_place"]], "veto": []},
    "3(d)": {"any": [["cheating", "pupils"], ["cheating", "exam"], ["watch_for", "pupils"], ["watch_for", "exam"]], "veto": ["game"]},
    "4(a)": {"any": [["job", "job_pick"], ["applicant", "job_pick", "!other_applicant"]], "veto": []},
    "4(b)": {"any": [["workers", "work_decision"]], "veto": ["self_declared"]},
    "5(a)": {"any": [["public_benefit", "entitle"]], "veto": []},
    "5(b)": {"any": [["credit", "credit_decide"]], "veto": ["calculator"]},
    "5(c)": {"any": [["life_health_insurance", "premium"]], "veto": []},
    "5(d)": {"any": [["emergency", "prioritise"]], "veto": []},
    "6(a)": {"any": [["victim", "risk_estimate", "police"]], "veto": []},
    "6(b)": {"any": [["lie", "questioning", "police"]], "veto": ["border"]},
    "6(c)": {"any": [["evidence", "reliability", "police"]], "veto": []},
    "6(d)": {"any": [["reoffend", "risk_estimate"]], "veto": []},
    "6(e)": {"any": [["profile", "suspects"]], "veto": []},
    "7(b)": {"any": [["migration_risk", "border"], ["risk_word", "border_strong"]], "veto": []},
    "7(c)": {"any": [["asylum_visa", "examine"]], "veto": []},
    "7(d)": {"any": [["border", "face_or_biometric", "identify_who"]], "veto": []},
    "8(a)": {"any": [["court", "judicial_task"]], "veto": ["court_lookalike"]},
    "8(b)": {"any": [["voters", "persuade"]], "veto": []},
}

_COMPILED = {name: re.compile(pattern) for name, pattern in CONCEPTS.items()}
# What the AI does to people: "it does not grade anything" must not count as grading.
_NEGATABLE = {"grade", "decide", "job_pick", "work_decision", "entitle", "credit_decide", "examine", "operate", "identify_person", "categorise", "sense", "judicial_task",
              "persuade", "level", "cheating", "profile"}
_NEGATION = re.compile(r"\b(?:no|not|never|without|nothing|doesn't|does not|don't|do not|isn't|is not|won't|cannot|can't|nor)\b(?:\W+\w+){0,2}\W*$")


def _affirmed(regex: re.Pattern[str], text: str) -> bool:
    """At least one match with no negation in the three words before it."""
    return any(not _NEGATION.search(text[max(0, match.start() - 40):match.start()]) for match in regex.finditer(text))


def rule_points(text: str) -> dict[str, list[str]]:
    """Annex III points whose everyday-English rule matches, each with the concept patterns that matched (for reasons)."""
    present = {name for name, regex in _COMPILED.items() if name in _NEGATABLE and _affirmed(regex, text) or name not in _NEGATABLE and regex.search(text)}

    def holds(name: str) -> bool:
        return name[1:] not in present if name.startswith("!") else name in present
    found: dict[str, list[str]] = {}
    for point, rule in USE_RULES.items():
        if any(name in present for name in rule["veto"]):
            continue
        for alternative in rule["any"]:
            if all(holds(name) for name in alternative):
                found[point] = [CONCEPTS[name] for name in alternative if not name.startswith("!")]
                break
    return found
