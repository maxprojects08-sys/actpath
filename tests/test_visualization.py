"""Display-only tests for the evidence-graph renderer. No database is required."""
from __future__ import annotations

import pytest

from actpath.visualization import (
    ADDED_COLOR,
    FULL,
    NODE_COLORS,
    REMOVED_COLOR,
    UNCHANGED_COLOR,
    graphviz_diff,
    graphviz_for_path,
)


def hiring_path() -> dict:
    """A realistic serialized Annex III 4(a) deployer path (actpath.graph_audit shape)."""
    return {
        "nodes": [
            {"id": "annex_iii_4a", "type": "AnnexIIIPoint",
             "title": "Annex III point 4(a)", "article": "Annex III, point 4(a)"},
            {"id": "annex_iii_area_employment", "type": "AnnexIIIArea",
             "title": "Employment, workers management and access to self-employment",
             "article": "Annex III"},
            {"id": "high_risk_annex_iii", "type": "RiskCategory",
             "title": "High-risk AI systems listed in Annex III",
             "article": "Articles 6(2), 113; Annex III"},
            {"id": "deployer_worker_notice", "type": "Obligation",
             "title": "Deployer - Article 26(7)",
             "plain_title": "Tell workers before workplace use of high-risk AI",
             "article": "Article 26(7)", "source": "Regulation (EU) 2024/1689"},
            {"id": "role_deployer", "type": "Role", "title": "Deployer", "article": "Article 3(3)"},
            {"id": "article_26", "type": "Article", "title": "Article 26", "article": "Article 26"},
            {"id": "date_annex_iii", "type": "ApplicationDate",
             "title": "Application of Annex III high-risk obligations",
             "article": "Article 113, third paragraph, point (c)(i)",
             "effective_date": "2027-12-02"},
        ],
        "relationships": [
            {"from": "annex_iii_4a", "type": "PART_OF", "to": "annex_iii_area_employment"},
            {"from": "annex_iii_area_employment", "type": "CLASSIFIED_AS", "to": "high_risk_annex_iii"},
            {"from": "high_risk_annex_iii", "type": "REQUIRES", "to": "deployer_worker_notice"},
            {"from": "deployer_worker_notice", "type": "BINDS", "to": "role_deployer"},
            {"from": "deployer_worker_notice", "type": "DEFINED_IN", "to": "article_26"},
            {"from": "deployer_worker_notice", "type": "APPLIES_FROM", "to": "date_annex_iii"},
        ],
    }


def prohibited_path() -> dict:
    """Real edge direction: RiskCategory -[:INCLUDES]-> ProhibitedPractice."""
    return {
        "nodes": [
            {"id": "prohibited_practices", "type": "RiskCategory", "title": "Prohibited AI practices",
             "article": "Article 5"},
            {"id": "prohibited_article5_f", "type": "ProhibitedPractice",
             "title": "Article 5(1)(f): Emotion inference in workplace or education",
             "article": "Article 5(1)(f)"},
            {"id": "date_article5_general", "type": "ApplicationDate",
             "title": "Application of Article 5(1)(a)-(h)", "effective_date": "2025-02-02",
             "article": "Article 113 and relevant provision"},
        ],
        "relationships": [
            {"from": "prohibited_practices", "type": "INCLUDES", "to": "prohibited_article5_f"},
            {"from": "prohibited_article5_f", "type": "APPLIES_FROM", "to": "date_article5_general"},
        ],
    }


def test_backward_compatible_single_argument():
    dot = graphviz_for_path(hiring_path())
    assert dot.startswith("digraph Evidence {")
    assert dot.rstrip().endswith("}")


def test_main_chain_drops_citation_and_role_scaffolding():
    dot = graphviz_for_path(hiring_path())
    assert '"article_26"' not in dot
    assert '"role_deployer"' not in dot


def test_main_chain_keeps_the_decisive_chain():
    dot = graphviz_for_path(hiring_path())
    for node_id in ("annex_iii_4a", "annex_iii_area_employment",
                    "high_risk_annex_iii", "deployer_worker_notice", "date_annex_iii"):
        assert f'"{node_id}"' in dot


def test_main_chain_never_leaves_a_dangling_edge():
    dot = graphviz_for_path(hiring_path())
    assert "-> \"article_26\"" not in dot
    assert "-> \"role_deployer\"" not in dot
    assert '"article_26" ->' not in dot


def test_plain_title_is_preferred_over_legal_title():
    dot = graphviz_for_path(hiring_path())
    assert "Tell workers before" in dot
    assert "Deployer - Article 26(7)" not in dot


def test_citation_is_small_and_grey():
    dot = graphviz_for_path(hiring_path())
    assert 'POINT-SIZE="12"' in dot
    assert "#6b7280" in dot
    assert "Article 26(7)" in dot


def test_node_fonts_are_sixteen_or_larger():
    dot = graphviz_for_path(hiring_path())
    assert 'fontsize="16"' in dot
    assert 'POINT-SIZE="16"' in dot


def test_application_date_shows_the_date_itself():
    dot = graphviz_for_path(hiring_path())
    assert "2027-12-02" in dot


def test_layers_are_emitted_for_left_to_right_reading():
    path = hiring_path()
    path["nodes"].append({"id": "deployer_input_data", "type": "Obligation",
                          "title": "Deployer - Article 26(4)", "article": "Article 26(4)"})
    path["relationships"].append({"from": "high_risk_annex_iii", "type": "REQUIRES", "to": "deployer_input_data"})
    dot = graphviz_for_path(path)
    assert "rankdir=LR;" in dot
    assert "rank=same;" in dot


def test_full_mode_clusters_by_legal_function():
    dot = graphviz_for_path(hiring_path(), mode=FULL)
    assert "subgraph cluster_0" in dot
    assert "Legal basis" in dot
    assert "Obligations" in dot
    assert "Dates" in dot
    assert '"article_26"' in dot
    assert '"role_deployer"' in dot


def test_prohibition_chain_keeps_real_edge_direction():
    dot = graphviz_for_path(prohibited_path())
    assert '"prohibited_practices" -> "prohibited_article5_f"' in dot
    assert '"prohibited_article5_f" -> "date_article5_general"' in dot


def test_role_filter_keeps_duties_with_no_visible_binding():
    path = hiring_path()
    path["nodes"].append({"id": "ai_literacy", "type": "Obligation",
                          "title": "Support AI literacy (Article 4)", "article": "Article 4(1)"})
    dot = graphviz_for_path(path, role_id="role_deployer")
    assert '"ai_literacy"' in dot
    assert '"deployer_worker_notice"' in dot


def test_role_filter_drops_a_duty_bound_to_the_other_role():
    path = hiring_path()
    path["nodes"].append({"id": "role_provider", "type": "Role", "title": "Provider"})
    path["nodes"].append({"id": "provider_ce_marking", "type": "Obligation",
                          "title": "Provider - Article 48", "article": "Article 48"})
    path["relationships"].append({"from": "provider_ce_marking", "type": "BINDS", "to": "role_provider"})
    dot = graphviz_for_path(path, role_id="role_deployer")
    assert '"provider_ce_marking"' not in dot
    assert '"deployer_worker_notice"' in dot


def test_role_caption_uses_the_real_role_title():
    dot = graphviz_for_path(hiring_path(), role_id="role_deployer")
    assert "Duties shown for: Deployer" in dot


def test_use_case_root_is_opt_in():
    plain = graphviz_for_path(hiring_path())
    annotated = graphviz_for_path(hiring_path(), use_case="We rank job applicants")
    assert "__use_case__" not in plain
    assert "__use_case__" in annotated
    assert "We rank job applicants" in annotated
    assert '"__use_case__" -> "annex_iii_4a"' in annotated


def test_diff_marks_added_removed_and_unchanged():
    before = hiring_path()
    after = hiring_path()
    after["nodes"] = [n for n in after["nodes"] if n["id"] != "deployer_worker_notice"]
    after["relationships"] = [e for e in after["relationships"]
                              if e["from"] != "deployer_worker_notice" and e["to"] != "deployer_worker_notice"]
    after["nodes"].append({"id": "deployer_input_data", "type": "Obligation",
                           "title": "Deployer - Article 26(4)", "article": "Article 26(4)"})
    after["relationships"].append({"from": "high_risk_annex_iii", "type": "REQUIRES", "to": "deployer_input_data"})
    dot = graphviz_diff(before, after)
    assert ADDED_COLOR in dot
    assert REMOVED_COLOR in dot
    assert UNCHANGED_COLOR in dot
    assert "dashed" in dot
    assert "bold" in dot
    assert '"deployer_input_data"' in dot
    assert '"deployer_worker_notice"' in dot


def test_diff_of_identical_graphs_has_no_added_or_removed_colour():
    dot = graphviz_diff(hiring_path(), hiring_path())
    assert ADDED_COLOR not in dot
    assert REMOVED_COLOR not in dot
    assert UNCHANGED_COLOR in dot


@pytest.mark.parametrize("payload", [None, {}, {"nodes": []}, {"nodes": [], "relationships": []}])
def test_empty_input_returns_a_valid_graph(payload):
    dot = graphviz_for_path(payload)
    assert dot.startswith("digraph Evidence {")
    assert dot.rstrip().endswith("}")
    assert graphviz_diff(payload, payload).rstrip().endswith("}")


def test_output_is_deterministic():
    assert graphviz_for_path(hiring_path()) == graphviz_for_path(hiring_path())
    assert graphviz_diff(hiring_path(), hiring_path()) == graphviz_diff(hiring_path(), hiring_path())


def test_output_is_plain_ascii():
    assert graphviz_for_path(hiring_path(), use_case="We rank job applicants").isascii()
    assert graphviz_diff(hiring_path(), prohibited_path()).isascii()


def test_html_label_characters_are_escaped():
    path = {"nodes": [{"id": "n1", "type": "Obligation",
                       "title": 'Duties & <checks> "quoted"', "article": "Article 9"}],
            "relationships": []}
    dot = graphviz_for_path(path)
    assert "&amp;" in dot
    assert "&lt;checks&gt;" in dot
    assert "&quot;" in dot


def test_duplicate_nodes_and_edges_are_collapsed():
    path = hiring_path()
    path["nodes"].append(dict(path["nodes"][0]))
    path["relationships"].append(dict(path["relationships"][0]))
    dot = graphviz_for_path(path)
    assert dot.count('"annex_iii_4a" [') == 1
    assert dot.count('"annex_iii_4a" -> "annex_iii_area_employment"') == 1


def test_non_legal_graph_is_not_clustered_as_legal_basis():
    path = {
        "nodes": [
            {"id": "law_change", "type": "LawChange", "title": "Digital Omnibus"},
            {"id": "creditlens", "type": "DirectSystem", "title": "CreditLens"},
            {"id": "inboxguard", "type": "DownstreamSystem", "title": "InboxGuard"},
        ],
        "relationships": [
            {"from": "law_change", "type": "AFFECTS", "to": "creditlens"},
            {"from": "creditlens", "type": "DEPENDS_ON (upstream)", "to": "inboxguard"},
        ],
    }
    dot = graphviz_for_path(path, mode=FULL)
    assert "Legal basis" not in dot
    assert "depends on (upstream)" in dot


def test_unknown_node_type_still_renders():
    path = {"nodes": [{"id": "mystery", "type": "SomethingNew", "title": "Mystery"}], "relationships": []}
    assert '"mystery"' in graphviz_for_path(path)


def test_public_colour_constant_is_preserved():
    assert NODE_COLORS["Obligation"] == "#bbf7d0"
