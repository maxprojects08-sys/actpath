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
