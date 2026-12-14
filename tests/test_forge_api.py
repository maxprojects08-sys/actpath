"""The compact classification endpoint used by the Atlassian Forge app."""

from __future__ import annotations

from fastapi.testclient import TestClient

from api.index import app

client = TestClient(app)


def classify(**body):
    response = client.post("/api/forge/classify", json=body)
    return response.status_code, response.json()


def test_recruitment_provider_is_high_risk_with_cited_duties():
    status, data = classify(description="We are building an AI tool that ranks job applicants for our recruiting customers.")
    assert status == 200
    assert data["status"] == "classified"
    assert data["verdict"]["label"] == "HIGH-RISK"
    assert data["system"]["role"] == "provider"
    assert [p["point_code"] for p in data["system"]["annex_iii_points"]] == ["4(a)"]
    assert data["duties"] and all(d["article"].startswith("Article") for d in data["duties"])
    assert all(d["eurlex_url"].startswith("https://eur-lex.europa.eu/") for d in data["duties"] if d["eurlex_url"])
    assert data["provenance"]["graph_version"]
    assert data["provenance"]["verified_claims"] == data["provenance"]["total_claims"]
    assert "not legal advice" in data["disclaimer"]


def test_unknown_role_asks_instead_of_guessing():
    status, data = classify(description="Chatbot answering customer questions about our return policy")
    assert status == 200
    assert data["status"] == "needs_input"
    assert data["verdict"] is None
    assert data["question"]["id"] == "role"
    values = [o["value"] for o in data["question"]["options"]]
    assert values[:2] == ["provider", "deployer"]


def test_answer_from_question_options_completes_the_screen():
    _, first = classify(description="Chatbot answering customer questions about our return policy")
    deployer = next(o for o in first["question"]["options"] if o["value"] == "deployer")
    status, data = classify(description="Chatbot answering customer questions about our return policy",
                            answers=deployer["facts"])
    assert status == 200
    assert data["status"] == "classified"
    assert data["system"]["role"] == "deployer"
    assert data["verdict"]["label"] != "HIGH-RISK"


def test_confirmed_use_overrides_detection():
    status, data = classify(description="Internal tool that helps our team", role="deployer", annex_iii_points=["5(b)"])
    assert status == 200
    assert data["verdict"]["label"] == "HIGH-RISK"
    assert data["system"]["annex_iii_points"][0]["area"]


def test_response_is_small_enough_for_an_agent():
    response = client.post("/api/forge/classify", json={"description": "We use a vendor AI to score loan applicants creditworthiness"})
    assert response.status_code == 200
    assert len(response.content) < 12_000


def test_unknown_answer_keys_are_rejected():
    status, data = classify(description="Some AI", answers={"bogus": True})
    assert status == 400
    assert "bogus" in data["error"]["message"]


def test_extra_fields_are_rejected():
    status, _ = classify(description="Some AI", secret="x")
    assert status == 422


def test_duty_ids_cover_every_duty_for_what_if_diffs():
    status, data = classify(description="We are building an AI tool that ranks job applicants for our recruiting customers.")
    assert status == 200
    assert len(data["duty_ids"]) == data["duty_count"]
    assert data["duty_count"] > len(data["duties"]), "provider duties exceed the short list, so ids are needed"
    assert {d["id"] for d in data["duties"]} <= set(data["duty_ids"])
    status, pending = classify(description="An AI system that does things.")
    assert status == 200
    assert pending.get("duty_ids", []) == [] or pending["status"] == "classified"


SCHEDULER = ("We use an AI scheduling assistant from our calendar provider that finds free slots and books interviews "
             "between candidates and hiring managers. It does not look at CVs or rate anyone.")


def test_interview_scheduling_asks_the_article_6_3_question():
    _, data = classify(description=SCHEDULER)
    assert data["status"] == "needs_input"
    assert data["question"]["id"] == "human_final_decision"
    _, data = classify(description=SCHEDULER, answers={"human_final_decision": True})
    assert data["verdict"]["label"] == "NOT HIGH-RISK"
    _, data = classify(description=SCHEDULER, answers={"human_final_decision": False})
    assert data["verdict"]["label"] == "HIGH-RISK"


def test_role_read_from_page_style_sourcing_lines():
    _, data = classify(description="Rank incoming job applications.\nSource. Licensed from an external vendor; we configure thresholds only.")
    assert data["system"]["role"] == "deployer"
    _, data = classify(description="Score customer churn risk for marketing.\nBuild. In-house model, trained by our data team.")
    assert data["system"]["role"] == "provider"


def test_legal_basis_names_the_decisive_provisions_first():
    _, data = classify(description="We are building an AI tool that ranks job applicants for our recruiting customers.")
    basis = data["verdict"]["legal_basis"]
    assert any("Annex III" in entry or "Article 6" in entry for entry in basis[:3]), basis


def test_oversized_answers_are_rejected():
    status, _ = classify(description="Some AI", answers={"exception_task_codes": ["x" * 100]})
    assert status == 422
    status, _ = classify(description="Some AI", answers={"human_final_decision": {"nested": True}})
    assert status == 422


INVOICES = ("Invoice capture: design. We use an AI model to read supplier invoices, extract amounts and VAT numbers, "
            "and pre-fill entries in our accounting system. Finance staff approve every entry.")


def test_a_use_only_the_similarity_matcher_suggests_is_asked_not_assumed():
    _, data = classify(description=INVOICES)
    assert data["status"] == "needs_input"
    assert data["question"]["id"] == "annex_iii_area"
    none = next(o for o in data["question"]["options"] if o["value"] == "none")
    _, data = classify(description=INVOICES, answers=none["facts"])
    assert data["verdict"]["label"] == "MINIMAL"


def test_role_read_from_plans_and_organisations():
    _, data = classify(description="Our HR team will use a vendor AI model that ranks job applicants")
    assert data["system"]["role"] == "deployer"
    _, data = classify(description="Our bank builds an AI model that evaluates creditworthiness")
    assert data["system"]["role"] == "provider"
