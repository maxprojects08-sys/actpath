"""Conservative spelling repair for the words the intake rules depend on.

People type fast: "candiates", "quizes", "studnets", "resumees". A word is repaired only towards a word in
VOCABULARY, only when it is not itself a vocabulary word, only when it is at least six letters long, and only by one
dropped, doubled/added or swapped letter (two for words of nine letters or more). Substituted letters are not
repaired, so a real word such as "landing" is never turned into "lending".
"""

from __future__ import annotations

import re
from functools import lru_cache

VOCABULARY = frozenset("""
students student pupils teachers teacher classroom classmates children schools school university universities college
exams exam quizzes quiz cheating cheats cheated copying homework essays assignments coursework grading graded marking
proctoring invigilation admission admissions applicants applicant applications application candidates candidate
recruitment recruiting recruiter interview interviews interviewing resumes resume shortlist shortlisting vacancy
vacancies employees employee workers worker managers manager supervisor colleagues promotion promotions dismissal
performance productivity monitoring monitors monitor tracking surveillance warehouse drivers couriers
benefits benefit welfare allowance eligible eligibility entitlement unemployment pension housing assistance
mortgage mortgages borrowers borrower lending creditworthiness credit loans insurance insurer premiums premium
emergency ambulance paramedics dispatch triage patients patient hospital
police detectives investigation investigators evidence suspects suspect criminal crimes offenders reoffend
prisoners probation border immigration migrants migration asylum refugees travellers visa passport
judges judicial court courts sentencing verdict elections election voters voting campaign political
recognition recognise recognize identify identifies identification facial biometric biometrics fingerprints
cameras camera emotions emotional feelings stressed frustrated annoyed engagement expressions
religion ethnicity sexuality orientation
deepfake deepfakes synthetic generated generates generator chatbot assistant avatar companion
subliminal manipulate manipulates manipulation vulnerable gambling addicted elderly dementia children
scraping scrapes harvesting nudify naked
diagnosis diagnose cancer tumour tumours tumor melanoma pneumonia scans medical device devices pacemaker insulin
vehicle vehicles braking autopilot autonomous machinery machine robot elevator forklift
electricity pipeline network traffic infrastructure
suspicious behaviour behavior attention
""".split())

# Real words one letter away from a vocabulary word, never repaired.
PROTECTED = frozenset(("patent", "patents", "borders", "creditor", "creditors", "examine", "monitored", "screener"))
_TOKEN = re.compile(r"[a-zà-ÿ']+")


def _edit_ok(word: str, target: str, budget: int) -> bool:
    """True when word becomes target with at most `budget` insertions, deletions or adjacent swaps (no substitutions)."""
    if abs(len(word) - len(target)) > budget:
        return False

    @lru_cache(maxsize=None)
    def dist(i: int, j: int) -> int:
        if i == len(word):
            return len(target) - j
        if j == len(target):
            return len(word) - i
        if word[i] == target[j]:
            return dist(i + 1, j + 1)
        best = 1 + min(dist(i + 1, j), dist(i, j + 1))
        if i + 1 < len(word) and j + 1 < len(target) and word[i] == target[j + 1] and word[i + 1] == target[j]:
            best = min(best, 1 + dist(i + 2, j + 2))
        return best

    return dist(0, 0) <= budget


@lru_cache(maxsize=4096)
def _repair(word: str) -> str | None:
    if len(word) < 6 or word in VOCABULARY or word in PROTECTED or "'" in word:
        return None
    budget = 2 if len(word) >= 9 else 1
    for target in sorted(VOCABULARY):
        # A different ending is an inflection ("feeling" / "feelings"), not a typo.
        if target.startswith(word) or word.startswith(target):
            continue
        if target[0] == word[0] and _edit_ok(word, target, budget):
            return target
    return None


def repair_typos(text: str) -> tuple[str, dict[str, str]]:
    """The text with repaired words, and a map from each repaired word back to what the person typed."""
    back: dict[str, str] = {}

    def fix(match: re.Match[str]) -> str:
        word = match.group(0)
        repaired = _repair(word)
        if repaired is None:
            return word
        back[repaired] = word
        return repaired

    return _TOKEN.sub(fix, text), back
