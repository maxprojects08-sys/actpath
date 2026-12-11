"""Negated law-enforcement wording must not turn a private face-matching system into a police use."""

from actpath.extraction import suggest_from_description

NOT_POLICE = (
    "retail chain. security wants to switch on face matching: cameras at the door compare every shopper "
    "against our own list of past shoplifters and ping the guard in real time. we're not the police obviously."
)
POLICE = (
    "The police run live facial recognition on CCTV in a public square to find wanted persons in real time."
)


def test_negated_police_is_not_law_enforcement() -> None:
    facts = suggest_from_description(NOT_POLICE)
    assert "real_time_remote_biometric" not in facts.get("possible_prohibited_practices", [])
    assert not facts.get("deployer_is_public_body")


def test_affirmed_police_still_flags_real_time_biometric() -> None:
    facts = suggest_from_description(POLICE)
    assert "real_time_remote_biometric" in facts.get("possible_prohibited_practices", [])
    assert facts.get("deployer_is_public_body") is True


def test_hr_matches_as_a_whole_word_only() -> None:
    # Found by the metamorphic run: "three" and "through" contain "hr" but are not about HR.
    base = "A chatbot answers customer questions about our opening hours."
    for extra in (" The product launched three years ago.", " Requests go through our website."):
        assert suggest_from_description(base + extra)["annex_iii_points"] == suggest_from_description(base)["annex_iii_points"]
    assert "4(b)" in suggest_from_description("HR uses it to decide promotions and terminations of employees.")["annex_iii_points"]


def test_key_date_uses_only_the_selected_practice() -> None:
    # Found by the metamorphic run: a retrieval hit on social scoring (2 Feb 2025) set the key date for Art 5(1)(ba).
    from datetime import date

    from actpath.audit import run_audit
    from actpath.audit_types import AuditProfile
    from actpath.presentation import key_application_date

    profile = AuditProfile(system_name="Cross-context social scoring",
                           system_description="Scores citizens across unrelated contexts.", intended_purpose="Scoring",
                           possible_prohibited_practices=("nonconsensual_intimate_material",))
    result = run_audit(profile, as_of_date="2026-12-11")
    assert key_application_date(result, today=date(2026, 12, 11)).startswith("Key date: 2 December 2026")
