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


# Topics: what the person is describing, in plain words, with the phrase to underline.
TOPIC_CASES = [
    ("gpai_training", "We pretrain a large language model and release the weights to developers.", "We fine-tuned a small model on our product manuals."),
    ("social_scoring", "The city rates residents on their social media posts and parking fines to decide who gets housing.", "Dashboard that rates employees at work on sales."),
    ("manipulation", "Our app shows images too fast to consciously notice so users buy more.", "Our app shows a progress bar so users notice their savings."),
    ("biometric_categorisation", "Tool that analyses a person's face to guess their ethnicity.", "Directory of ethnic restaurants in our city."),
    ("emotion_detection", "Camera that detects whether shoppers look happy or sad.", "Playlist generator: pick happy or sad songs yourself."),
    ("face_recognition", "Door camera that recognises the faces of residents.", "We redesigned the user interface of our app."),
    ("deepfake", "App to swap faces in videos with celebrities.", "App to swap the colour theme of the interface."),
    ("voice_cloning", "Service that clones your voice from a short recording.", "Survey tool that collects the voice of the customer."),
    ("exam_proctoring", "Software that watches students through the webcam during online exams.", "CI tool that flags failing unit tests."),
    ("admissions", "Algorithm that decides admission to our university's law degree.", "Predicts hospital admissions for next week."),
    ("grading", "AI that grades pupils' homework.", "AI that grades coffee beans."),
    ("hiring", "Tool that screens CVs for our open vacancies.", "AI picks which excavators to hire for each site."),
    ("employee_monitoring", "Software that monitors employees' screens all day.", "Software that monitors server uptime."),
    ("fraud_detection", "Flags fraudulent card payments.", "Flags late card payments for reminders."),
    ("credit_scoring", "Model that decides who gets a loan at our bank.", "We detect fraud in loan applications."),
    ("insurance_pricing", "Health insurer sets premiums with machine learning.", "Sorts insurance claims by type."),
    ("benefits_eligibility", "Checks who is eligible for welfare benefits.", "The benefit of our app is speed."),
    ("emergency_triage", "Ranks emergency calls by urgency for the ambulance service.", "Triages IT tickets by urgency."),
    ("medical_imaging", "Reads chest X-rays for the radiologist.", "Superhero comic about X-men fans."),
    ("medical_diagnosis", "Symptom checker that diagnoses infections in patients.", "Diagnoses slow database queries."),
    ("predictive_policing", "Predicts which people will commit a crime next year.", "Plot organiser for crime novels that predicts twists."),
    ("border_control", "Checks visa applications at the border.", "Adds a border around product images."),
    ("law_enforcement", "Tool for police detectives to sort evidence.", "Board game where you play police detectives."),
    ("justice", "Assistant that helps judges find case law.", "Booking app for tennis courts."),
    ("elections", "Targets voters with tailored messages before the election.", "Schedules elective surgery."),
    ("news_generation", "AI writes the news for our newspaper.", "AI writes our company newsletter."),
    ("image_generation", "Generates realistic images from a text prompt.", "Image classification of bird species."),
    ("music_generation", "Composes new songs from a prompt.", "Music player with a shuffle button."),
    ("speech_synthesis", "Text-to-speech narration for audiobooks.", "Speech-to-text notes for doctors."),
    ("transcription", "Transcribes meeting recordings.", "Transport planning for our trucks."),
    ("translation", "Translates manuals into German.", "Monitors card transactions."),
    ("energy_grid", "Balances the electricity grid at peak times.", "Shows photos in a photo grid layout."),
    ("water_gas_network", "Controls pumps in the drinking water network.", "Schedules refills of the office water cooler."),
    ("traffic_control", "Sets the timing of traffic lights at junctions.", "Website traffic analytics for our shop."),
    ("driving_assist", "Lane keeping for the cars we build.", "Fuel cost tracker for our cars."),
    ("machine_safety", "Stops the forklift when a person walks in front.", "Uplifting playlist for the gym."),
    ("predictive_maintenance", "Predicts motor failures before they happen.", "Predicts customer churn."),
    ("quality_inspection", "Finds defects on circuit boards.", "Sleep quality tracker."),
    ("demand_forecasting", "Forecasts sales for next month.", "Shows the weather forecast."),
    ("inventory", "Keeps our inventory up to date.", "News about the stock market."),
    ("route_planning", "Plans delivery routes for our vans.", "Configures the wifi router."),
    ("content_moderation", "Hate speech detection for our forum.", "Keeps the greenhouse at moderate temperatures."),
    ("dating", "Dating app that suggests matches.", "Updating app that installs patches."),
    ("gambling", "Online casino bonus engine.", "Alphabet learning game for kids."),
    ("ad_targeting", "Shows targeted ads to shoppers.", "Admin panel for our shop."),
    ("cybersecurity", "Detects malware on laptops.", "Detects mould on bread."),
    ("spam_filtering", "Spam filter for email.", "Booking system for our spa."),
    ("sentiment_analysis", "Analyses customer reviews for sentiment.", "Stores customer reviews in a database."),
    ("customer_chatbot", "Chatbot for our web shop.", "Robotics kit for schools."),
    ("tutoring", "AI tutor for maths homework.", "Video tutorial editor."),
    ("code_assistant", "Helps developers write code faster.", "Scans QR codes on tickets."),
    ("content_writing", "Writes marketing emails for our bakery.", "Writes off bad debts in the ledger."),
    ("email_assistant", "Drafts replies to customer emails.", "Spam filter for email."),
    ("summarisation", "Summarises long reports.", "Summer camp booking site."),
    ("search", "Semantic search over our documents.", "Research grant tracker."),
    ("recommendation", "Recommends products to shoppers.", "Template for recommendation letters."),
    ("reviews_and_ratings", "App that rates restaurants from customer reviews.", "Rates of pay for our staff."),
    ("cooking", "Suggests recipes from what is in my fridge.", "Cooks the books in our ledger? No."),
    ("travel", "Helps me plan my holidays.", "Travelling salesman puzzle solver."),
    ("volunteering", "Matches volunteers to local charities.", "Matches singles on our dating app."),
    ("food", "App that rates how healthy your lunch looks.", "Lunar calendar widget."),
    ("nature", "Bird song identifier for hikers.", "Birthday reminder app."),
    ("parental_controls", "Turns off the tablet when screen time is up.", "Screenshot tool for designers."),
    ("accessibility", "Turns my slides into large-print versions.", "Accessories shop for phones."),
    ("reminders", "Reminds my kids to brush their teeth.", "Remote control for the garage door."),
    ("music_audio", "Music genre classifier.", "Generic invoice template."),
    ("identity_verification", "Fingerprint lock for my front door.", "Locksmith directory."),
    ("parking", "Checks if parking spaces are free from a camera.", "Park opening hours chatbot."),
    ("sensor_monitoring", "Monitors the temperature of our cold storage rooms.", "Monitors employees' screens all day."),
    ("photo_editing", "Removes the background from photos.", "Runs background checks on tenants."),
    ("image_recognition", "Tags photos by the objects in them.", "Tags support emails by topic."),
    ("people_counting", "Counts how many people enter the shop.", "Counts how many orders we shipped."),
    ("agriculture", "Detects disease in crops from drone images.", "Crops profile photos to a square."),
    ("weather", "Predicts tomorrow's weather.", "Shop for weatherproof jackets."),
    ("smart_home", "Smart thermostat for the flat.", "Smartphone repair shop."),
    ("games", "Chess engine.", "Endgame planning for sales teams."),
    ("ocr_extraction", "OCR for scanned letters.", "Occupancy sensor for meeting rooms."),
    ("accounting", "Bookkeeping for freelancers.", "Takes accountability for errors."),
    ("pricing", "Dynamic pricing for hotel rooms.", "Priceless memories photo book."),
    ("churn", "Predicts customer churn.", "Butter recipes from our dairy."),
    ("customer_support", "Routes support tickets to the right agent.", "Ticket sales for concerts."),
    ("legal_documents", "Drafts contracts for lawyers.", "Scheduling for contractors."),
    ("hr_admin", "Handles holiday requests for HR.", "Three-day weather forecast."),
    ("animal_care", "Reminds pet owners of vet visits.", "Veteran car museum guide."),
    ("healthcare_operations", "Plans bed occupancy in the hospital.", "Plans bed deliveries for a furniture shop."),
    ("writing_help", "Grammar checker for essays.", "Gramophone record shop."),
    ("toys", "Talking teddy for toddlers.", "Tools for carpenters."),
    ("wellbeing", "Mood journal app for teenagers.", "Moodle plugin for course files."),
    ("personal_finance", "Mortgage calculator for home buyers.", "Calendar sync for teams."),
    ("scheduling", "Schedules nurses' shifts.", "Shiftwork poems anthology."),
    ("analytics", "Dashboard with sales KPIs.", "Dash cam for cyclists."),
    ("general_ai_tools", "We use ChatGPT for drafts.", "We use a chat app for the team."),
]


def topic_ids(text: str) -> list[str]:
    return [topic["id"] for topic in facts(text)["topics"]]


def test_every_topic_has_a_test() -> None:
    from actpath.extraction import TOPICS

    assert sorted(topic["id"] for topic in TOPICS) == sorted(case[0] for case in TOPIC_CASES)


@pytest.mark.parametrize(("topic", "positive", "negative"), TOPIC_CASES, ids=[case[0] for case in TOPIC_CASES])
def test_topic_positive_and_look_alike(topic: str, positive: str, negative: str) -> None:
    assert topic in topic_ids(positive)
    assert topic not in topic_ids(negative)


def test_topics_carry_a_label_and_the_users_words() -> None:
    result = facts("Spam filter for our company email.")
    assert result["topics"][0] == {"id": "spam_filtering", "label": "Email spam filtering", "phrase": "spam"}
    assert result["fact_reasons"]["topic:spam_filtering"] == "Matched phrase: spam"


def test_at_most_three_topics_most_specific_first() -> None:
    ids = topic_ids("Chatbot that predicts sales, summarises reports, translates emails and grades pupils' homework.")
    assert len(ids) == 3 and ids[0] == "grading"


@pytest.mark.parametrize("case", QA_CASES, ids=[case["id"] for case in QA_CASES])
def test_topic_phrases_occur_in_the_text(case: dict) -> None:
    for topic in facts(case["text"])["topics"]:
        assert topic["phrase"] and topic["phrase"] in case["text"].lower(), topic


def test_most_qa_descriptions_get_a_topic() -> None:
    covered = sum(bool(facts(case["text"])["topics"]) for case in QA_CASES)
    assert covered / len(QA_CASES) >= 0.9


def test_everyday_tool_reading_only_when_nothing_concerns_people() -> None:
    assert topic_ids("Bird song identifier") == ["nature"]
    assert topic_ids("Detects leaks in our office plumbing.") == ["sensor_monitoring"]
    assert topic_ids("Converts old floppy disk archives into modern formats.") == ["everyday_tool"]
    # A person or a regulated area in the text: no everyday reading, the wizard asks instead.
    assert "everyday_tool" not in topic_ids("Software that sorts out who gets the flats in our building.")
    assert "everyday_tool" not in topic_ids("Tool for teachers to give marks to the end of term projects.")


def test_max_sentence_reads_as_exam_proctoring() -> None:
    result = facts("an AI that watches kids don't copy")
    assert result["annex_iii_points"] == ["3(d)"]
    assert result["possible_prohibited_practices"] == []
