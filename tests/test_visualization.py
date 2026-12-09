from actpath.visualization import graphviz_for_path


def test_evidence_graph_has_readable_labels_colors_and_real_line_breaks():
    dot = graphviz_for_path({
        "nodes": [
            {"id": "duty", "type": "Obligation", "title": "Deployer - Article 26(1)", "article": "Article 26(1)"},
            {"id": "article", "type": "Article", "title": "Article 26(1)", "article": "Article 26(1)"},
            {"id": "date", "type": "ApplicationDate", "title": "Annex III high-risk obligations", "article": "Article 6(2)"},
        ],
        "relationships": [{"from": "duty", "to": "article", "type": "DEFINED_IN"}],
    })

    assert 'fontsize="12"' in dot
    assert 'fillcolor="#bbf7d0"' in dot
    assert 'label="Deployer - Article 26(1)"' in dot
    assert 'label="Article 26(1)"' in dot
    assert r"\n" in dot
    assert r"\\n" not in dot
