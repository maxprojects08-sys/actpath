import pytest
from copy import deepcopy

from actpath.law_updates import detect_unplanned_losses, rehearse_digital_omnibus


@pytest.mark.slow
def test_digital_omnibus_rehearsal_changes_only_declared_graph_entities(tmp_path):
    report = rehearse_digital_omnibus(audit_directory=tmp_path / "audits")

    assert report["passed"]
    assert report["changed"]
    assert report["before_fingerprint"] != report["after_fingerprint"]
    assert report["actual_changed_nodes"] == ["date_annex_i", "date_annex_iii"]
    assert report["actual_added_nodes"] == ["law_version_omnibus_2026"]
    assert report["unexpected_losses"] == {"nodes": [], "relationships": []}


def test_migration_loss_checker_flags_undeclared_node_and_relationship_removal():
    before = {
        "nodes": [{"id": "article_4"}, {"id": "obligation_4"}],
        "relationships": [["obligation_4", "DEFINED_IN", "article_4"]],
    }
    after = deepcopy(before)
    after["nodes"] = [{"id": "article_4"}]
    after["relationships"] = []

    losses = detect_unplanned_losses(before, after, {"removed_nodes": [], "removed_relationships": []})

    assert losses == {"nodes": ["obligation_4"], "relationships": [["obligation_4", "DEFINED_IN", "article_4"]]}
