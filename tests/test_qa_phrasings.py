"""Everyday phrasings found in the qa-intake pass: each reading fix has a positive and a look-alike negative."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from actpath.extraction import suggest_from_description


def facts(text: str) -> dict:
    return suggest_from_description(text)


def prohibitions(text: str) -> list[str]:
    return facts(text)["possible_prohibited_practices"]


# Emotion recognition needs a sensing channel or an inference, not just an emotion word.
def test_workplace_emotion_from_voices_is_flagged() -> None:
    assert "emotion_workplace_or_school" in prohibitions(
        "Call centre software that analyses our agents' voices to see if they are stressed or annoyed.")


def test_self_reported_stress_at_work_is_not_emotion_recognition() -> None:
    result = facts("Wellbeing app where employees log their own stress level each week; nothing is inferred about them.")
    assert "emotion_workplace_or_school" not in result["possible_prohibited_practices"]
    assert not result["emotion_recognition"]


def test_mood_diary_for_students_is_not_emotion_recognition() -> None:
    assert "emotion_workplace_or_school" not in prohibitions(
        "Pupils keep a mood journal in our app and write how their week went; the app does not guess anything.")


def test_classroom_emotion_in_spanish_is_flagged() -> None:
    assert "emotion_workplace_or_school" in prohibitions("Sistema que detecta las emociones de los alumnos en el aula")


def test_classification_is_not_a_class() -> None:
    assert "emotion_workplace_or_school" not in prohibitions(
        "Text classification model that detects angry customer emails so they are answered faster.")


# Article 5(1)(g): sensitive traits from biometric data about people.
def test_sexual_orientation_from_voice_is_flagged() -> None:
    assert "sensitive_biometric_inference" in prohibitions("A tool that analyses a person's voice to tell if they are gay.")


def test_religion_of_buildings_in_pictures_is_not_flagged() -> None:
    assert "sensitive_biometric_inference" not in prohibitions(
        "Photo app that sorts holiday pictures of churches and mosques by religion.")


# Article 5(1)(a), (b), (c) in everyday words.
def test_subliminal_push_to_buy_is_flagged() -> None:
    assert "manipulation_or_deception" in prohibitions(
        "Game that shows messages too quickly to consciously see, to push players into buying gems.")


def test_image_manipulation_tool_is_not_flagged() -> None:
    assert "manipulation_or_deception" not in prohibitions(
        "Photo editor with image manipulation tools that push the colours and contrast so users can decide the look.")


def test_targeting_people_in_debt_with_aggressive_offers_is_flagged() -> None:
    assert "exploitation_of_vulnerability" in prohibitions(
        "Lending app that finds people deep in debt and lures them with payday loan offers.")


def test_helping_people_in_debt_is_not_flagged() -> None:
    assert "exploitation_of_vulnerability" not in prohibitions(
        "Budgeting app that helps people in debt find cheaper, low-interest loan offers.")


def test_score_from_unrelated_life_areas_is_social_scoring() -> None:
    assert "social_scoring" in prohibitions(
        "Our municipality rates residents by their social media posts and their parking fines to decide who gets a council flat.")


def test_rating_staff_on_sales_is_not_social_scoring() -> None:
    assert "social_scoring" not in prohibitions("Dashboard that rates employees at work on their monthly sales targets.")


# Article 50: chatting, synthetic media, deepfakes and public-interest text.
def test_talking_with_users_is_direct_interaction() -> None:
    assert facts("A companion app that talks with lonely users every evening.")["direct_human_interaction"]


def test_talking_to_a_database_is_not_direct_interaction() -> None:
    assert not facts("A connector that talks to our ERP database every night.")["direct_human_interaction"]


def test_creating_realistic_portraits_is_synthetic_content() -> None:
    assert facts("App that creates realistic portraits from a short text prompt.")["generates_synthetic_content"]


def test_reading_photos_of_invoices_is_not_synthetic_content() -> None:
    assert not facts("OCR that reads scanned photos of invoices into our ledger.")["generates_synthetic_content"]


def test_deepfake_of_real_people_reaches_article_50_4() -> None:
    result = facts("Our comedy channel makes videos of footballers saying things they never said.")
    assert result["generates_synthetic_content"] and result["public_interest_text"]


def test_cloning_someones_voice_is_a_deepfake() -> None:
    assert facts("We cloned my boss's voice for the company podcast.")["public_interest_text"]


def test_invented_product_photos_are_not_a_deepfake() -> None:
    result = facts("Tool that generates product photos of sofas in rooms that do not exist.")
    assert result["generates_synthetic_content"] and not result["public_interest_text"]


def test_unreviewed_ai_news_is_public_interest_text() -> None:
    assert facts("Our newspaper publishes match reports written by an AI with no editor checking them.")["public_interest_text"]


def test_ai_news_with_editor_review_is_exempt() -> None:
    assert not facts("Our newspaper publishes match reports written by an AI; an editor reviews every article.")["public_interest_text"]


# GPAI providers.
def test_pretraining_and_releasing_weights_is_gpai_provider() -> None:
    result = facts("We pretrained a large language model and are releasing the weights to developers.")
    assert result["provides_gpai_model"] and result["role"] == "provider"


def test_fine_tuning_a_narrow_model_is_not_gpai_provider() -> None:
    assert not facts("We fine-tuned a small sentiment model for our support inbox.")["provides_gpai_model"]


# Annex I products in everyday words.
@pytest.mark.parametrize("text", [
    "App that checks a photo of a skin spot and says how likely it is to be melanoma.",
    "Robot lawn mower that stops the blades when a child comes too close.",
    "Automatic emergency braking for the trucks we build.",
    "Hospital software that reads MRI images to flag tumours.",
])
def test_annex_i_products(text: str) -> None:
    assert facts(text)["annex_i_product"]


@pytest.mark.parametrize("text", [
    "Chatbot for a cancer research charity that answers donor questions.",
    "Conveyor system that stops the line when a label is crooked.",
    "Route planner for our trucks that avoids toll roads.",
])
def test_annex_i_look_alikes(text: str) -> None:
    assert not facts(text)["annex_i_product"]


# Lie detection at the border is migration (7(a)), not law enforcement (6(b)).
def test_border_lie_detector_is_migration() -> None:
    points = facts("Polygraph-style kiosk that questions travellers at the border and flags lying.")["annex_iii_points"]
    assert "7(a)" in points and "6(b)" not in points


def test_police_lie_detector_stays_law_enforcement() -> None:
    points = facts("Lie detector for police interviews with suspects.")["annex_iii_points"]
    assert "6(b)" in points and "7(a)" not in points


# Role from first-person build or buy verbs.
@pytest.mark.parametrize(("text", "role"), [
    ("We pretrained our own model for translating manuals.", "provider"),
    ("lo hemos desarrollado nosotros para los bancos", "provider"),
    ("We bought it from a vendor and run it on our help desk.", "deployer"),
    ("fem servir una eina per classificar factures", "deployer"),
])
def test_role_from_everyday_verbs(text: str, role: str) -> None:
    assert facts(text)["role"] == role


def test_make_sure_is_not_building() -> None:
    assert facts("I make sure our invoices are sorted by an AI tool.")["role"] is None


# fact_reasons: the wizard underlines each "Matched phrase" in the user's own sentence.
QA_CASES = json.loads((Path(__file__).parent / "qa_user_phrasings.json").read_text(encoding="utf-8"))["cases"]
PREFIX = "Matched phrase: "


def matched_phrases(text: str) -> dict[str, str]:
    reasons = facts(text)["fact_reasons"]
    assert all(reason.startswith(PREFIX) for reason in reasons.values()), reasons
    return {key: reason.removeprefix(PREFIX) for key, reason in reasons.items()}


@pytest.mark.parametrize("case", QA_CASES, ids=[case["id"] for case in QA_CASES])
def test_every_reason_phrase_occurs_in_the_text(case: dict) -> None:
    lowered = case["text"].lower()
    for key, phrase in matched_phrases(case["text"]).items():
        assert phrase and phrase in lowered, (key, phrase)


@pytest.mark.parametrize("case", QA_CASES, ids=[case["id"] for case in QA_CASES])
def test_every_detected_flag_point_and_practice_has_a_phrase(case: dict) -> None:
    result = facts(case["text"])
    reasons = result["fact_reasons"]
    keys = [f"Annex III {point}" for point in result["annex_iii_points"]]
    keys += [f"Article 5: {practice}" for practice in result["possible_prohibited_practices"]]
    keys += [key for key in ("direct_human_interaction", "generates_synthetic_content", "emotion_recognition", "used_at_workplace",
                             "deployer_is_employer", "uses_gpai_model", "provides_gpai_model", "annex_i_product", "public_interest_text",
                             "deployer_is_public_body", "profiles_natural_persons") if result[key]]
    keys += ["role"] if result["role"] else []
    keys += ["human_final_decision"] if result["human_final_decision"] is not None else []
    assert [key for key in keys if key not in reasons] == []


def test_composite_practice_names_trigger_words_not_its_code() -> None:
    phrases = matched_phrases("Software that films employees' faces in meetings to score how stressed they are.")
    assert phrases["Article 5: emotion_workplace_or_school"] == "stressed"
    assert phrases["used_at_workplace"] == "employees"


def test_reason_phrases_keep_the_users_own_spelling() -> None:
    phrases = matched_phrases("We  use GPT-4 in our chatbot’s replies; it is an insulin pump helper that sets the dose.")
    assert phrases["uses_gpai_model"] == "gpt-4"
    assert phrases["annex_i_product"] == "insulin pump"
    assert phrases["role"] == "we  use"


def test_composite_annex_iii_point_has_a_phrase() -> None:
    assert matched_phrases("Polygraph kiosk for travellers at the border.")["Annex III 7(a)"] == "polygraph"
