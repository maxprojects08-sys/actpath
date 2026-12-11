"""Read-only API additions used by the React app."""

import pytest
from fastapi.testclient import TestClient

from api.index import app

client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def _keep_client_open():
    """One portal and worker thread for the module, so pooled store connections are reused."""
    with client:
        yield


def test_act_search_returns_official_wording_with_cypher():
    response = client.get("/api/act/search", params={"q": "human oversight"})
    assert response.status_code == 200
    body = response.json()
    assert body["hits"], body
    assert any(hit["reference"].startswith("Article 14") for hit in body["hits"])
    assert "queryNodes" in body["steps"][0]["cypher"]


def test_act_search_survives_odd_input():
    for text in ["((", "AND OR NOT", "~*?", "a" * 150]:
        response = client.get("/api/act/search", params={"q": text})
        assert response.status_code in {200, 400, 422}


def test_act_node_links_paragraph_to_duty():
    body = client.get("/api/act/node", params={"id": "text_art_26_par_2"}).json()
    assert body["reference"] == "Article 26(2)"
    assert "human oversight" in body["text"]
    assert [duty["id"] for duty in body["grounds_duties"]] == ["deployer_human_oversight"]
    assert body["ancestors"][-1]["id"] == "text_art_26"


def test_duty_grounding_follows_grounded_in():
    body = client.get("/api/duty/grounding", params={"duty_id": "deployer_human_oversight"}).json()
    assert body["paragraphs"][0]["reference"] == "Article 26(2)"
    assert {"from": "deployer_human_oversight", "to": "text_art_26_par_2", "type": "GROUNDED_IN"} in body["edges"]


def test_law_change_reports_annex_iii_dates_from_graph():
    body = client.post("/api/law-change", json={"schedule": "annex_iii", "duty_ids": ["deployer_human_oversight"]}).json()
    assert body["original_date"] == "2026-08-02"
    assert body["current_date"] == "2027-12-02"
    assert body["affected_in_result"] == 1
    assert body["affected_duties"][0]["id"] == "deployer_human_oversight"


def test_unknown_law_change_is_a_clean_error():
    response = client.post("/api/law-change", json={"schedule": "nothing_here"})
    assert response.status_code == 400


def test_modern_cypher_saved_questions_run():
    ids = {query["id"] for query in client.get("/api/explore/queries").json()["queries"]}
    for query_id in ["quantified_path_duties", "any_shortest_duty", "count_subquery_articles",
                     "exists_penalties", "text_layer_grounding"]:
        assert query_id in ids
        response = client.post("/api/explore/run", json={"query_id": query_id})
        assert response.status_code == 200, response.text
        assert response.json()["rows"], query_id


def test_cached_demo_screen_says_it_was_cached():
    first = client.post("/api/screen", json={"demo_id": "spam-filter"}).json()["provenance"]
    second = client.post("/api/screen", json={"demo_id": "spam-filter"}).json()["provenance"]
    assert second["cached"] is True
    assert second["queries"] == first["queries"]
    assert second["total_ms"] == first["total_ms"]


def test_heldout_report_is_parsed_from_the_file():
    body = client.get("/api/heldout").json()
    labels = {metric["label"]: (metric["count"], metric["total"]) for metric in body["metrics"]}
    assert labels["Exact verdict match, all cases (unresolved counts as a miss)"] == (7, 30)
    assert labels["Exact Annex III point-set match, non-low-confidence"] == (25, 29)


def test_law_change_picks_the_schedule_from_the_current_date():
    body = client.post("/api/law-change", json={"current_date": "2028-08-02"}).json()
    assert body["schedule"] == "annex_i"
    assert body["original_date"] == "2027-08-02"
    assert body["current_date"] == "2028-08-02"


def test_law_change_lists_duties_in_article_order():
    body = client.post("/api/law-change", json={"schedule": "annex_iii"}).json()
    numbers = [int(d["article"].split()[1].split("(")[0]) for d in body["affected_duties"] if d["article"].startswith("Article ")]
    assert numbers == sorted(numbers)


def test_saved_questions_sort_articles_naturally():
    body = client.post("/api/explore/run", json={"query_id": "exists_penalties"}).json()
    articles = [row["article"] for row in body["rows"]]
    assert articles.index("Article 26(2)") < articles.index("Article 26(11)")


def test_intake_reasons_come_from_graph_nodes():
    body = client.get("/api/intake/reasons").json()
    assert body["reasons"]["profiles_natural_persons"]["node_id"] == "profiling_natural_persons"
    assert "profiling" in body["reasons"]["profiles_natural_persons"]["text"]
    assert body["reasons"]["human_final_decision"]["article"].startswith("Article 6(3)")
    assert body["cypher_queries"] == 1


def test_intake_lists_every_detected_use_first():
    # The wizard pre-selects the uses the keyword rules detected, so each one must be shown, before the search hits.
    body = client.post("/api/intake", json={"description": "Our app scores loan applicants and suggests who should get credit."}).json()
    detected = body["suggested_facts"]["annex_iii_points"]
    shown = [point["point_code"] for point in body["annex_iii_points"]]
    assert detected and shown[: len(detected)] == detected
    assert len(shown) == len(set(shown))
    assert all(point["description"] for point in body["annex_iii_points"])


def test_intake_widened_phrasing_and_full_catalogue():
    from actpath.extraction import suggest_from_description

    credit = suggest_from_description("Our AI tool scores credit applicants for lenders.")
    assert "5(b)" in credit["annex_iii_points"] and "4(a)" not in credit["annex_iii_points"]
    workplace = suggest_from_description("Software that watches employees' faces on the webcam and detects if they are stressed.")
    assert "emotion_workplace_or_school" in workplace["possible_prohibited_practices"]
    support = suggest_from_description("Our support team routes angry customers to senior agents.")
    assert support["possible_prohibited_practices"] == []

    response = client.post("/api/intake", json={"description": "We built a spam filter for our email service."}).json()
    codes = {point["point_code"] for point in response["annex_iii_points"]}
    assert len(codes) == 25 and all(point["area"] for point in response["annex_iii_points"])


def test_face_words_match_whole_words_only():
    from actpath.extraction import suggest_from_description

    assert suggest_from_description("We scraped web text and host the weights on huggingface.")["possible_prohibited_practices"] == []
    assert "untargeted_facial_scraping" in suggest_from_description("We crawl the web and index every face we find.")["possible_prohibited_practices"]


def test_intake_lists_every_area_even_when_sure():
    # "No, it's something else" in the wizard offers every area, so the full catalogue is always listed.
    body = client.post("/api/intake", json={"description": "Our AI ranks job applicants and filters CVs."}).json()
    codes = [point["point_code"] for point in body["annex_iii_points"]]
    assert len(set(codes)) == 25 and codes[0] in body["suggested_facts"]["annex_iii_points"]


def test_decision_layer_is_read_live_and_matches_the_published_manifest():
    """The Explore graph reads the decision layer from the store; it must be the same layer the WASM export ships."""
    import json
    from pathlib import Path

    manifest = json.loads((Path(__file__).resolve().parents[1] / "web" / "public" / "decision.cypher.json").read_text())
    response = client.get("/api/graph/decision-layer")
    assert response.status_code == 200
    body = response.json()
    assert len(body["nodes"]) == manifest["nodes"]
    assert len(body["links"]) == manifest["relationships"]
    assert body["graph_version"] == manifest["graph_version"]
    ids = {node["id"] for node in body["nodes"]}
    assert all(source in ids and target in ids for source, target, _type in body["links"])
    assert not any(node["label"].startswith("Text") for node in body["nodes"])
