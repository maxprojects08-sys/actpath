"""Tests for screening decisions and graph-backed evidence retrieval."""

from pathlib import Path

import pytest
import relate

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.extraction import extract_with_optional_llm, suggest_from_description
from actpath.retrieval import required_obligations, retrieve_legal_nodes, suggest_annex_iii_points, transparency_obligations
from scripts.build_graph import create_database
from actpath.storage import find_audits_using_article, list_saved_audits, read_saved_audit, reevaluate_saved_audit, save_audit
from actpath.what_if import compare_what_if


@pytest.fixture
def legal_database(tmp_path: Path) -> Path:
    source = Path(__file__).resolve().parents[1] / "data" / "ai_act.json"
    database = tmp_path / "legal.rl"
    create_database(source, database)
    return database


def test_annex_iii_profile_returns_graph_linked_obligations(legal_database):
    profile = AuditProfile(
        system_name="Hiring ranker",
        system_description="Ranks job applicants for recruitment",
        intended_purpose="Employment candidate selection",
        annex_iii_points=("4(a)",),
        role="deployer",
    )
    result = run_audit(profile, legal_database)
    assert any("high-risk" in category for category in result.risk_categories)
    assert {item["article"] for item in result.obligations} >= {"Article 26(1)", "Article 26(2)"}
    assert not any(item["article"] in {f"Article {number}" for number in range(9, 16)} for item in result.obligations)
    assert "Articles 16-21" not in {item["article"] for item in result.obligations}
    assert all(item["source"].startswith("Regulation (EU) 2024/1689") for item in result.obligations)
    assert result.paths
    assert all("RETURN" in path["query"] for path in result.paths)
    assert all(path["nodes"] and path["relationships"] for path in result.paths)
    assert any(
        rel["type"] == "BINDS" and rel["to"] == "role_deployer"
        for path in result.paths for rel in path["relationships"]
    )
    duty_path = next(path for path in result.paths if path.get("conclusion") == "Applicable obligation")
    assert duty_path["nodes"][0]["type"] == "AnnexIIIPoint"
    assert duty_path["relationships"][0]["type"] == "PART_OF"
    assert any(node["id"] == "annex_iii_4a" for node in duty_path["nodes"])
    assert "UNWIND $point_ids" in duty_path["query"]
    assert {node["type"] for node in duty_path["nodes"]} >= {"AnnexIIIPoint", "RiskCategory", "Obligation", "Role", "Article", "ApplicationDate"}
    assert all(node["type"] != "AuditFact" for path in result.paths for node in path["nodes"])


def test_audit_queries_existing_relate_database_read_only(legal_database):
    result = run_audit(AuditProfile(
        "Hiring ranker", "Ranks job applicants", "Recruitment", annex_iii_points=("4(a)",),
    ), legal_database)
    assert any("UNWIND $point_ids" in path["query"] for path in result.paths)
    assert all("nodes(p)" in path["query"] or "RETURN p" in path["query"] or "RETURN DISTINCT p" in path["query"] for path in result.paths)
    with relate.connect(str(legal_database), read_only=True) as connection:
        with pytest.raises(relate.OperationalError, match="read-only"):
            connection.execute("CREATE (:AuditFact {id: 'must_not_be_written'})")


def test_provider_duties_and_conditional_deployer_duties_have_correct_scope(legal_database):
    base = AuditProfile("Hiring ranker", "Ranks job applicants", "Recruitment selection", annex_iii_areas=("employment",), role="deployer")
    ordinary_deployer = run_audit(base, legal_database)
    articles = {item["article"] for item in ordinary_deployer.obligations}
    assert not any(article in {f"Article {number}" for number in range(9, 16)} for article in articles)
    assert "Article 27(1)" not in articles
    assert "Article 86(1)" not in articles

    qualified_deployer = run_audit(AuditProfile(
        **{**base.__dict__, "deployer_is_public_body": True, "affected_person_explanation_trigger": True}
    ), legal_database)
    qualified_articles = {item["article"] for item in qualified_deployer.obligations}
    assert "Article 27(1)" in qualified_articles
    assert "Article 86(1)" in qualified_articles
    assert all(item.get("plain_title") and item.get("plain_summary") for item in qualified_deployer.obligations)

    municipal_education = run_audit(AuditProfile(
        "Municipal education system", "A municipality uses AI to grade students", "Education assessment",
        annex_iii_points=("3(a)",), role="deployer", deployer_is_public_body=True,
    ), legal_database)
    assert "Article 27(1)" in {item["article"] for item in municipal_education.obligations}
    private_public_service = run_audit(AuditProfile(
        "Public-service education system", "A private provider assesses students for a public service", "Education assessment",
        annex_iii_points=("3(a)",), role="deployer", deployer_provides_public_services=True,
    ), legal_database)
    assert "Article 27(1)" in {item["article"] for item in private_public_service.obligations}

    credit_deployer = run_audit(AuditProfile(
        "Credit score", "Evaluates creditworthiness", "Credit scoring", annex_iii_points=("5(b)",), role="deployer"
    ), legal_database)
    assert "Article 27(1)" in {item["article"] for item in credit_deployer.obligations}
    assert "Article 26(7)" not in {item["article"] for item in credit_deployer.obligations}
    critical_infrastructure = run_audit(AuditProfile(
        "Infrastructure system", "Manages a power grid", "Critical infrastructure control",
        annex_iii_points=("2",), role="deployer", deployer_is_public_body=True,
        affected_person_explanation_trigger=True,
    ), legal_database)
    critical_articles = {item["article"] for item in critical_infrastructure.obligations}
    assert "Article 27(1)" not in critical_articles
    assert "Article 86(1)" not in critical_articles
    provider_critical_infrastructure = run_audit(AuditProfile(
        "Infrastructure provider", "Manages a power grid", "Critical infrastructure control",
        annex_iii_points=("2",), role="provider",
    ), legal_database)
    assert "Article 49" not in {item["article"] for item in provider_critical_infrastructure.obligations}

    provider = run_audit(AuditProfile(
        "Hiring ranker", "Ranks job applicants", "Recruitment selection", annex_iii_areas=("employment",), role="provider"
    ), legal_database)
    provider_articles = {item["article"] for item in provider.obligations}
    assert {"Article 9", "Article 14", "Article 16", "Article 17", "Article 21", "Article 43", "Article 49", "Article 73"} <= provider_articles
    assert not any(article.startswith("Article 26") for article in provider_articles)
    assert any(
        path["conclusion"] == "Provider responsibility under Article 16"
        and any(node["id"] == "article_16" for node in path["nodes"])
        for path in provider.paths
    )


def test_annex_i_deployers_do_not_get_annex_iii_only_duties(legal_database):
    result = run_audit(AuditProfile(
        "Regulated safety product", "A safety component in an Annex I product", "Product safety",
        role="deployer", annex_i_product=True, annex_i_failure_endangers_safety=True,
        deployer_is_public_body=True, deployer_provides_public_services=True,
        affected_person_explanation_trigger=True,
    ), legal_database)
    articles = {item["article"] for item in result.obligations}
    assert "Article 26(11)" not in articles
    assert "Article 27(1)" not in articles
    assert "Article 86(1)" not in articles
    assert "Article 26(1)" in articles


@pytest.mark.parametrize("area", ["work", "school"])
def test_article_5_emotion_prohibition_takes_priority_over_annex_iii(area, legal_database):
    from actpath.presentation import verdict_for_result

    result = run_audit(AuditProfile(
        "Emotion inference system", f"Infers emotions in {area}", "Emotion recognition",
        annex_iii_points=("1(c)",), role="deployer", emotion_recognition=True,
        possible_prohibited_practices=("emotion_workplace_or_school",),
    ), legal_database)
    assert verdict_for_result(result)[0] == "PROHIBITED"
    assert result.risk_categories == ["Potentially prohibited practice — Article 5"]
    assert not any(path.get("high_risk") for path in result.paths)
    assert not any(item["article"].startswith(("Article 26", "Article 27", "Article 86")) for item in result.obligations)


def test_article_26_7_requires_employer_and_workplace_context(legal_database):
    hiring = run_audit(AuditProfile(
        "Hiring ranker", "Ranks job applicants", "Recruitment selection",
        annex_iii_points=("4(a)",), role="deployer", deployer_is_employer=True,
    ), legal_database)
    assert "Article 26(7)" in {item["article"] for item in hiring.obligations}

    non_employer = run_audit(AuditProfile(
        "Hiring ranker", "Ranks job applicants", "Recruitment selection",
        annex_iii_points=("4(a)",), role="deployer", deployer_is_employer=False,
    ), legal_database)
    assert "Article 26(7)" not in {item["article"] for item in non_employer.obligations}

    explicit_workplace = run_audit(AuditProfile(
        "Internal assistant", "Used at workplace", "Assist workplace tasks",
        annex_iii_points=("4(a)",), role="deployer", deployer_is_employer=True,
        used_at_workplace=True,
    ), legal_database)
    assert "Article 26(7)" in {item["article"] for item in explicit_workplace.obligations}


def test_obligations_are_deduplicated_across_selected_annex_points(legal_database):
    result = run_audit(AuditProfile(
        "Employment decision system", "Ranks applicants and supports employee decisions",
        "Recruitment and worker management", annex_iii_points=("4(a)", "4(b)"), role="deployer",
    ), legal_database)
    ids = [item["obligation_id"] for item in result.obligations + result.transparency_obligations]
    articles = [item["article"] for item in result.obligations + result.transparency_obligations]
    assert len(ids) == len(set(ids))
    assert len(articles) == len(set(articles))


def test_evidence_paths_are_complete_deduplicated_and_under_limit(legal_database):
    points = ("1(a)", "1(b)", "1(c)", "2", "3(a)", "3(b)", "3(c)", "3(d)", "4(a)", "4(b)",
              "5(a)", "5(b)", "5(c)", "5(d)", "6(a)", "6(b)", "6(c)", "6(d)", "6(e)",
              "7(a)", "7(b)", "7(c)", "7(d)", "8(a)", "8(b)")
    result = run_audit(AuditProfile(
        "Broad screening", "Multiple Annex III uses", "Evaluate multiple AI uses",
        annex_iii_points=points, role="provider",
    ), legal_database)
    assert len(result.paths) < 25
    obligation_paths = [path for path in result.paths if path.get("obligation_id")]
    assert len({path["obligation_id"] for path in obligation_paths}) == len(obligation_paths)
    for path in obligation_paths:
        kinds = {node["type"] for node in path["nodes"]}
        assert {"Obligation", "Role", "Article", "ApplicationDate"} <= kinds


def test_article_63_exception_changes_cypher_classification_and_profiling_overrides(legal_database):
    base = AuditProfile(
        "Narrow hiring workflow", "Routes applications to a human reviewer", "Procedural application routing",
        annex_iii_areas=("employment",),
    )
    exception_profile = AuditProfile(
        **{
            **base.__dict__,
            "exception_no_significant_risk": True,
            "exception_no_material_influence": True,
            "exception_task_codes": ("narrow_procedural",),
            "intended_purpose": "Check whether an application file is complete; a human decides every recruitment outcome",
        }
    )
    exempted = run_audit(exception_profile, legal_database)
    assert "Potential high-risk AI system — Article 6(2) and Annex III" not in exempted.risk_categories
    assert exempted.risk_categories == ["Not high-risk under Article 6(3) — assessment must be documented (Art. 6(4)) and registered (Art. 49(2))"]
    assert any(path["high_risk"] is False for path in exempted.paths if path.get("conclusion", "").startswith("Article 6(3)"))
    assert {item["article"] for item in exempted.obligations} >= {"Article 6(4)", "Article 49(2)"}
    assert {item["role_id"] for item in exempted.obligations} == {"role_provider"}
    assert {path["conclusion"] for path in exempted.paths} >= {"Article 6(3) provider follow-up obligation"}
    assert any(node["id"] == "exception_narrow_procedural" for path in exempted.paths for node in path["nodes"])
    assert not any("profil" in finding.casefold() for finding in exempted.findings)

    no_materiality_fact_required = run_audit(AuditProfile(
        **{**base.__dict__, "exception_no_significant_risk": True, "exception_task_codes": ("narrow_procedural",)}
    ), legal_database)
    assert "Potential high-risk AI system — Article 6(2) and Annex III" not in no_materiality_fact_required.risk_categories

    profiled = run_audit(AuditProfile(**{**exception_profile.__dict__, "profiles_natural_persons": True}), legal_database)
    assert "Potential high-risk AI system — Article 6(2) and Annex III" in profiled.risk_categories
    assert any(
        rel["type"] == "OVERRIDES"
        for path in profiled.paths for rel in path["relationships"]
    )
    assert any("profiles natural persons" in finding for finding in profiled.findings)
    assert not any(item["article"] == "Article 6(4)" for item in profiled.obligations)


def test_transparency_profile_returns_article_50_paths(legal_database):
    profile = AuditProfile(
        system_name="Public chatbot",
        system_description="A chatbot that also creates synthetic text",
        intended_purpose="Answer questions from members of the public",
        direct_human_interaction=True,
        generates_synthetic_content=True,
    )
    duties = transparency_obligations(profile, legal_database)
    assert {item["article"] for item in duties} == {"Article 50(1)", "Article 50(2)"}


def test_annex_i_system_includes_provider_and_deployer_paths(legal_database):
    profile = AuditProfile("Medical device AI", "AI safety component", "Support a regulated medical device", annex_i_product=True)
    graph_duties = required_obligations(profile, legal_database)
    provider_duties = run_audit(profile, legal_database).obligations
    deployer_duties = run_audit(AuditProfile(
        "Medical device AI", "AI safety component", "Support a regulated medical device", annex_i_product=True, role="deployer"
    ), legal_database).obligations
    assert {item["article"] for item in graph_duties} >= {"Article 13", "Article 16", "Article 26(1)"}
    assert {item["article"] for item in provider_duties} >= {"Article 13", "Article 16", "Article 21"}
    assert "Article 26" not in {item["article"] for item in provider_duties}
    assert {item["applies_from"] for item in provider_duties if item["obligation_id"] != "ai_literacy" and item["applies_from"]} == {"2028-08-02"}
    assert next(item["applies_from"] for item in provider_duties if item["obligation_id"] == "ai_literacy") == "2025-02-02"
    assert "Article 49" not in {item["article"] for item in provider_duties}
    assert "Article 26(1)" in {item["article"] for item in deployer_duties}
    assert not any(item["article"] in {f"Article {number}" for number in range(9, 16)} for item in deployer_duties)
    assert "Article 27(1)" not in {item["article"] for item in deployer_duties}
    assert "Article 86(1)" not in {item["article"] for item in deployer_duties}


def test_annex_i_classification_checks_omnibus_safety_and_assessment_exclusions(legal_database):
    base = AuditProfile("Regulated AI", "Supports a regulated product", "Product safety function", annex_i_product=True)
    excluded = AuditProfile(**{**base.__dict__, "annex_i_non_safety_only_use": True})
    assert not excluded.annex_i_eligible
    assert "Potential high-risk product AI — Article 6(1) and Annex I" not in run_audit(excluded, legal_database).risk_categories

    safety_failure = AuditProfile(**{
        **base.__dict__, "annex_i_non_safety_only_use": True, "annex_i_failure_endangers_safety": True
    })
    assert safety_failure.annex_i_eligible
    assert "Potential high-risk product AI — Article 6(1) and Annex I" in run_audit(safety_failure, legal_database).risk_categories

    other_risk_assessment = AuditProfile(**{
        **base.__dict__, "annex_i_conformity_assessment_only_non_safety_risks": True
    })
    assert not other_risk_assessment.annex_i_eligible


def test_vector_retrieval_returns_cited_sources(legal_database):
    results = retrieve_legal_nodes("human oversight of employment high-risk AI", legal_database, limit=4)
    assert results
    assert any("Article 14" in result["article"] for result in results)
    assert all(result["source"].startswith(("Regulation (EU) 2024/1689", "Regulation (EU) 2026/1744")) for result in results)
    assert all("superseded" in result and "current_id" in result and "current_title" in result for result in results)


def test_hybrid_retrieval_follows_superseded_by_to_current_omnibus_date(legal_database):
    results = retrieve_legal_nodes("Original Article 113 date for Annex III high-risk obligations 2 August 2026", legal_database, limit=5)
    original = next(item for item in results if item["id"] == "date_annex_iii_original")
    assert original["superseded"] is True
    assert original["current_id"] == "date_annex_iii"
    assert original["current_title"] == "Application of Annex III high-risk obligations"
    assert original["rrf_score"] > 0


def test_vector_search_suggests_three_point_level_matches_and_filters_irrelevant_text(legal_database):
    hiring = suggest_annex_iii_points("An AI hiring tool ranks job applicants from CVs", legal_database)
    assert len(hiring) == 3
    assert hiring[0]["point_code"] == "4(a)"
    assert all(item["label"] == "AnnexIIIPoint" and 0 <= item["vector_score"] <= 1 for item in hiring)
    assert [item["vector_score"] for item in hiring] == sorted(
        [item["vector_score"] for item in hiring], reverse=True
    )
    exam = suggest_annex_iii_points("Remote exam proctoring detects cheating and student behaviour", legal_database)
    assert exam[0]["point_code"] == "3(d)"
    assert retrieve_legal_nodes("quasar pottery unrelated", legal_database, limit=5) == []


def test_possible_prohibited_practice_triggers_urgent_review(legal_database):
    profile = AuditProfile(
        system_name="Example system",
        system_description="Social scoring service",
        intended_purpose="Rank people using behavior over time",
        possible_prohibited_practices=("social_scoring",),
    )
    result = run_audit(profile, legal_database)
    assert result.screening_status == "Urgent legal review recommended"
    assert "Potentially prohibited practice — Article 5" in result.risk_categories


def test_new_article_5_prohibition_includes_effective_date_and_citation(legal_database):
    profile = AuditProfile(
        "Synthetic media tool",
        "Generates realistic intimate material without consent",
        "Create synthetic media",
        possible_prohibited_practices=("nonconsensual_intimate_material",),
    )
    result = run_audit(profile, legal_database)
    specific = next(item for item in result.related_sources if item["id"] == "prohibited_nonconsensual_intimate_material")
    assert specific["effective_date"] == "2026-12-02"
    assert specific["article"] == "Article 5(1)(ba), (1a), (1b)"


def test_preexisting_system_transitions_are_retrieved_by_graph_path(legal_database):
    profile = AuditProfile(
        "Content model",
        "Generates synthetic text with a general-purpose AI model",
        "Draft text",
        generates_synthetic_content=True,
        uses_gpai_model=True,
    )
    result = run_audit(profile, legal_database)
    transition_ids = {item["id"] for item in result.related_sources if item["label"] == "Transition"}
    assert transition_ids == {"gpai_preexisting_model_transition", "preexisting_synthetic_content_transition"}


def test_legacy_high_risk_transition_is_shown_only_when_known_to_the_audit(legal_database):
    profile = AuditProfile(
        "Recruitment system",
        "Ranks applicants for hiring",
        "Recruitment screening",
        annex_iii_points=("4(a)",),
        as_of_date="2026-07-26",
        as_known_on="2026-07-26",
    )
    before_publication = run_audit(profile, legal_database)
    assert "legacy_high_risk_system_transition" not in {
        item["id"] for item in before_publication.related_sources
    }

    current = run_audit(profile, legal_database, as_of_date="2026-12-10", as_known_on="2026-12-10")
    transition = next(
        item for item in current.related_sources if item["id"] == "legacy_high_risk_system_transition"
    )
    assert transition["article"].startswith("Article 111(2)")
    assert transition["effective_date"] == "2030-08-02"
    assert transition["date_label"] == "Public-authority compliance deadline"
    assert "significant changes" in transition["summary"]
    assert any("Article 6(2) and Annex III" in category for category in current.risk_categories)
    assert current.date_impacts[0]["current_date"] == "2027-12-02"


def test_gpai_provider_duties_and_dates_are_returned_from_fact_paths(legal_database):
    result = run_audit(AuditProfile(
        "AI assistant", "Uses a general-purpose AI model", "Provide a customer assistant",
        provides_gpai_model=True, gpai_systemic_risk=True,
    ), legal_database)
    model_duties = [item for item in result.obligations if item["obligation_id"] == "gpai_documentation"]
    assert len(model_duties) == 1
    assert {item["obligation_id"] for item in model_duties} == {"gpai_documentation"}
    assert any(item["applies_from"] == "2025-08-02" for item in model_duties)
    assert model_duties[0]["transition_date"] == "2027-08-02"
    assert sum("Article 53" in item["article"] for item in result.obligations) == 1
    assert all(
        path["nodes"][0]["type"] == "ModelCategory" and path["relationships"][0]["type"] in {"REQUIRES", "MAY_REQUIRE"}
        for path in result.paths if path.get("conclusion", "").endswith("provider obligation")
    )


def test_third_party_gpai_model_has_information_note_not_article_53_duty(legal_database):
    result = run_audit(AuditProfile(
        "Customer chatbot", "System integrates a third-party GPAI model", "Answer support questions",
        uses_third_party_gpai_model=True,
    ), legal_database)
    assert "gpai_documentation" not in {item["obligation_id"] for item in result.obligations}
    assert "gpai_systemic_risk" not in {item["obligation_id"] for item in result.obligations}
    note = next(item for item in result.related_sources if item["id"] == "gpai_downstream_information_right")
    assert note["article"] == "Article 53(1)(b)"
    assert any(node["id"] == "third_party_gpai_model" for path in result.paths for node in path["nodes"])


def test_local_extraction_suggests_but_does_not_decide():
    suggestions = suggest_from_description("A chatbot for recruitment that generates text using GPT")
    assert "4(a)" in suggestions["annex_iii_points"]
    assert "annex_iii_areas" not in suggestions
    assert suggestions["direct_human_interaction"] is True
    assert suggestions["generates_synthetic_content"] is True
    assert "only" in suggestions["review_note"]
    election = suggest_from_description("An AI service uses electoral microtargeting to influence voting behaviour")
    assert "8(b)" in election["annex_iii_points"]
    gpai_roles = suggest_from_description("We provide a GPAI model; our system also integrates a third-party GPAI model")
    assert gpai_roles["provides_gpai_model"] is True
    assert gpai_roles["uses_third_party_gpai_model"] is True


def test_llm_schema_only_suggests_annex_iii_points(monkeypatch):
    import json
    from types import SimpleNamespace

    captured = {}

    class FakeResponses:
        def create(self, **kwargs):
            captured.update(kwargs)
            output = {
                "annex_iii_points": ["4(a)"], "annex_i_product": False,
                "possible_prohibited_practices": [], "direct_human_interaction": False,
                "generates_synthetic_content": False, "emotion_recognition": False,
                "biometric_categorisation": False, "public_interest_text": False,
                "uses_gpai_model": False, "provides_gpai_model": False,
                "uses_third_party_gpai_model": False,
            }
            return SimpleNamespace(output_text=json.dumps(output))

    class FakeClient:
        responses = FakeResponses()

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    suggestions = extract_with_optional_llm("Recruitment ranking", user_opted_in=True, client=FakeClient())
    schema = captured["text"]["format"]["schema"]
    assert "annex_iii_areas" not in schema["properties"]
    assert schema["properties"]["annex_iii_points"]["items"]["enum"]
    assert suggestions["annex_iii_points"] == ["4(a)"]


@pytest.mark.parametrize("point_code", ["1(a)", "2", "3(a)", "4(a)", "5(b)", "6(a)", "7(a)", "8(b)"])
def test_each_annex_iii_area_has_a_point_level_high_risk_path(legal_database, point_code):
    result = run_audit(AuditProfile(
        "Point screening", f"Uses AI for Annex III point {point_code}", "Screen the stated use",
        annex_iii_points=(point_code,), role="deployer",
    ), legal_database)
    assert "Potential high-risk AI system — Article 6(2) and Annex III" in result.risk_categories
    assert any(
        node["type"] == "AnnexIIIPoint" and node["article"] == f"Annex III, point {point_code}"
        for path in result.paths for node in path["nodes"]
    )


def test_digital_omnibus_date_impact_is_a_native_supersession_path(legal_database):
    result = run_audit(AuditProfile(
        "Hiring ranker", "Ranks job applicants", "Recruitment selection",
        annex_iii_points=("4(a)",),
    ), legal_database)
    impact = next(path for path in result.paths if path["conclusion"] == "Digital Omnibus application-date change")
    assert {node["id"] for node in impact["nodes"]} == {
        "date_annex_iii_original", "date_annex_iii", "high_risk_annex_iii",
    }
    assert {tuple((rel["from"], rel["type"], rel["to"])) for rel in impact["relationships"]} == {
        ("date_annex_iii_original", "SUPERSEDED_BY", "date_annex_iii"),
        ("high_risk_annex_iii", "APPLIES_FROM", "date_annex_iii"),
    }
    assert "2 August 2026 to 2 December 2027" in next(f for f in result.findings if "moved from" in f)
    assert "2026/1744" in next(node for node in impact["nodes"] if node["id"] == "date_annex_iii")["source"]


def test_annex_i_date_impact_uses_its_separate_original_deadline(legal_database):
    result = run_audit(AuditProfile(
        "Safety component", "AI medical device", "Device safety component", annex_i_product=True,
    ), legal_database)
    impact = next(path for path in result.paths if path["conclusion"] == "Digital Omnibus application-date change")
    assert {node["id"] for node in impact["nodes"]} == {
        "date_annex_i_original", "date_annex_i", "high_risk_annex_i",
    }
    assert "2 August 2027 to 2 August 2028" in next(f for f in result.findings if "moved from" in f)


def test_democratic_processes_alias_keeps_annex_iii_point_8b(legal_database):
    result = run_audit(AuditProfile(
        "Election recommender", "Targets voters", "Influence voting behaviour",
        annex_iii_areas=("democratic_processes",),
    ), legal_database)
    assert "Potential high-risk AI system — Article 6(2) and Annex III" in result.risk_categories
    assert any(node["id"] == "annex_iii_8b" for path in result.paths for node in path["nodes"])


def test_minimum_risk_screening_always_has_article_4_and_voluntary_article_95_path(legal_database):
    result = run_audit(AuditProfile("Spam filter", "Filters unwanted email", "Reduce spam"), legal_database)
    assert result.risk_categories == ["Minimum-risk screening baseline — no higher-risk trigger selected"]
    literacy = next(item for item in result.obligations if item["obligation_id"] == "ai_literacy")
    assert literacy["article"] == "Article 4(1)"
    assert literacy["role_id"] == "role_provider"
    assert "No specific literacy level must be guaranteed" in literacy["summary"]
    baseline_paths = [path for path in result.paths if path["conclusion"].startswith("Article 4 AI literacy")]
    assert any(node["article"] == "Article 95(1)-(3)" and node["type"] == "VoluntaryCode" for path in baseline_paths for node in path["nodes"])
    assert any(rel["type"] == "OFFERS_OPTIONAL_CODE" for path in baseline_paths for rel in path["relationships"])
    assert {node.get("effective_date") for path in baseline_paths for node in path["nodes"] if node["type"] == "ApplicationDate"} == {"2025-02-02", "2026-07-27"}
    assert any("Article 95" in item["article"] for item in result.related_sources if item["label"] == "VoluntaryCode")
    assert not any("profil" in finding.casefold() for finding in result.findings)
    assert not any("profil" in (str(item.get("title", "")) + " " + str(item.get("summary", ""))).casefold() for item in result.related_sources)


def test_llm_extraction_requires_explicit_opt_in(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    with pytest.raises(PermissionError):
        extract_with_optional_llm("Private project text", user_opted_in=False, client=object())


def test_what_if_reports_changed_obligations(legal_database):
    profile = AuditProfile("Assistant", "A customer support assistant", "Answer customer questions")
    before, after, delta = compare_what_if(
        profile,
        {"direct_human_interaction": True, "generates_synthetic_content": True},
        legal_database,
    )
    assert not before.transparency_obligations
    assert len(after.transparency_obligations) == 2
    assert set(delta["added_obligations"]) == {"ai_interaction_notice", "synthetic_content_marking"}


def test_saved_audits_use_separate_database_files(legal_database, tmp_path):
    profile = AuditProfile("System A", "A public chatbot", "Support", direct_human_interaction=True)
    result = run_audit(profile, legal_database)
    first = save_audit(profile, result, tmp_path / "audits")
    second = save_audit(profile, result, tmp_path / "audits")
    assert first != second
    assert first.exists() and second.exists()
    saved_files = list_saved_audits(tmp_path / "audits")
    assert len(saved_files) == 2
    saved = read_saved_audit(first)
    assert saved["profile"] == profile
    assert saved["snapshot"]["paths"]
    assert {ref["id"] for ref in saved["snapshot"]["references"]} >= {"ai_interaction_notice", "article_50"}
    with relate.connect(str(first), read_only=True) as connection:
        assert connection.execute("MATCH (:Audit)-[:HAS_PATH]->(p:AuditPath) RETURN count(p) AS n").single()["n"]
        assert connection.execute("MATCH (:Audit)-[:REFERENCES]->(r:LegalReference) RETURN count(r) AS n").single()["n"]
    comparison = reevaluate_saved_audit(first, legal_database)
    assert comparison["added_conclusions"] == []
    assert comparison["removed_conclusions"] == []
    assert comparison["added_obligations"] == []
    assert comparison["removed_obligations"] == []
    assert comparison["changed_legal_references"] == []

    import json
    source = Path(__file__).resolve().parents[1] / "data" / "ai_act.json"
    changed_data = json.loads(source.read_text(encoding="utf-8"))
    article_four = next(node for node in changed_data["nodes"] if node["id"] == "article_4")
    article_four["title"] = "Article 4 amended title for regression test"
    changed_source = tmp_path / "changed-law.json"
    changed_source.write_text(json.dumps(changed_data), encoding="utf-8")
    changed_database = tmp_path / "changed-law.rl"
    create_database(changed_source, changed_database)
    changed = reevaluate_saved_audit(first, changed_database)
    assert "article_4" in {item["id"] for item in changed["changed_legal_references"]}


def test_save_audit_rolls_back_and_leaves_no_partial_file_on_error(legal_database, tmp_path, monkeypatch):
    import json
    import actpath.storage as storage_module

    profile = AuditProfile("System Fail", "A public chatbot", "Support", direct_human_interaction=True)
    result = run_audit(profile, legal_database)
    audit_dir = tmp_path / "audits"

    real_dumps = json.dumps
    calls = 0

    def failing_dumps(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls >= 4:
            raise RuntimeError("Simulated failure mid-transaction")
        return real_dumps(*args, **kwargs)

    monkeypatch.setattr(storage_module.json, "dumps", failing_dumps)
    with pytest.raises(RuntimeError, match="Simulated failure mid-transaction"):
        save_audit(profile, result, audit_dir)
    assert list(audit_dir.glob("*")) == []


def test_saved_audit_persists_query_run_provenance_and_article_search(legal_database, tmp_path, monkeypatch):
    from actpath.query_log import record_query_run
    import actpath.query_log as query_log

    monkeypatch.setattr(query_log, "FAILED_QUERY_RUNS_DIRECTORY", tmp_path / "query_failures")

    audit_dir = tmp_path / "audits"
    hiring_profile = AuditProfile(
        "CandidateMatch", "Ranks job applicants", "Recruitment",
        annex_iii_points=("4(a)",), role="deployer", deployer_is_employer=True,
    )
    chatbot_profile = AuditProfile(
        "HelpDesk AI", "Public chatbot", "Customer support",
        direct_human_interaction=True, role="provider",
    )
    hiring_result = run_audit(hiring_profile, legal_database)
    chatbot_result = run_audit(chatbot_profile, legal_database)

    assert hiring_result.query_runs
    assert all(
        {"id", "name", "cypher", "params_json", "started_at", "duration_ms", "row_count", "error", "touched_ids"} <= run.keys()
        for run in hiring_result.query_runs
    )

    hiring_file = save_audit(hiring_profile, hiring_result, audit_dir)
    chatbot_file = save_audit(chatbot_profile, chatbot_result, audit_dir)
    assert chatbot_file.exists()

    with relate.connect(str(hiring_file), read_only=True) as connection:
        ran_rows = connection.execute(
            "MATCH (:Audit)-[ran:RAN]->(qr:QueryRun) "
            "RETURN ran.order AS query_order, qr.id AS id, qr.name AS name, qr.cypher AS cypher, "
            "qr.params_json AS params_json, qr.started_at AS started_at, qr.duration_ms AS duration_ms, "
            "qr.row_count AS row_count, qr.error AS error ORDER BY query_order"
        ).fetchall()
        assert len(ran_rows) == len(hiring_result.query_runs)
        assert [row["query_order"] for row in ran_rows] == list(range(1, len(ran_rows) + 1))
        assert all(row["duration_ms"] >= 0 and row["started_at"] and row["cypher"] for row in ran_rows)
        touched_rows = connection.execute(
            "MATCH (:QueryRun)-[:TOUCHED]->(ref:LegalRef) RETURN DISTINCT ref.id AS id"
        ).fetchall()
        assert {"annex_iii_4a", "article_26", "article_4"} <= {row["id"] for row in touched_rows}

    saved_hiring = read_saved_audit(hiring_file)
    assert len(saved_hiring["query_runs"]) == len(hiring_result.query_runs)
    assert saved_hiring["query_runs"][0]["order"] == 1
    assert all(item["status"] == "succeeded" for item in saved_hiring["query_runs"])

    art26_matches = find_audits_using_article("Article 26", audit_dir)
    assert [item["system_name"] for item in art26_matches] == ["CandidateMatch"]
    assert "article_26" in art26_matches[0]["matched_refs"]

    art50_1_matches = find_audits_using_article("Article 50(1)", audit_dir)
    assert [item["system_name"] for item in art50_1_matches] == ["HelpDesk AI"]

    art4_matches = find_audits_using_article("Article 4", audit_dir)
    assert {item["system_name"] for item in art4_matches} == {"CandidateMatch", "HelpDesk AI"}

    assert find_audits_using_article("Article 2", audit_dir) == []

    # Verify failed queries record error text in QueryRun provenance.
    error_runs: list[dict] = []
    with relate.connect(str(legal_database), read_only=True) as connection:
        with pytest.raises(relate.Error):
            record_query_run(connection, "broken_query", "MATCH (n INVALID SYNTAX", {}, error_runs)
    assert len(error_runs) == 1
    assert error_runs[0]["error"]
    assert error_runs[0]["row_count"] == 0
    assert error_runs[0]["status"] == "rolled_back"
    failed_files = list((tmp_path / "query_failures").glob("*.rl"))
    assert len(failed_files) == 1
    with relate.connect(str(failed_files[0]), read_only=True) as failed_connection:
        failed = failed_connection.execute(
            "MATCH (qr:QueryRun) RETURN qr.status AS status, qr.error AS error"
        ).single()
        assert failed["status"] == "rolled_back"
        assert failed["error"]
        assert failed_connection.execute("MATCH (n) RETURN count(n) AS n").single()["n"] == 1


def test_article_49_3_public_deployer_registration_scope(legal_database):
    public_benefits = run_audit(AuditProfile(
        "Benefit Screener", "Assesses public-benefit eligibility", "Public assistance screening",
        annex_iii_points=("5(a)",), role="deployer", deployer_is_public_body=True,
    ), legal_database)
    assert "Article 49(3)" in {item["article"] for item in public_benefits.obligations}

    private_deployer = run_audit(AuditProfile(
        "Private Health Triage", "Assesses emergency triage priority", "Private triage",
        annex_iii_points=("5(a)",), role="deployer", deployer_is_public_body=False,
    ), legal_database)
    assert "Article 49(3)" not in {item["article"] for item in private_deployer.obligations}

    public_point_2 = run_audit(AuditProfile(
        "Grid Controller", "Manages critical energy infrastructure", "Power grid control",
        annex_iii_points=("2",), role="deployer", deployer_is_public_body=True,
    ), legal_database)
    assert "Article 49(3)" not in {item["article"] for item in public_point_2.obligations}
