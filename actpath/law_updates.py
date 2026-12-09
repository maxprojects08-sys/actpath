"""Rehearse legal-graph migrations on an isolated Relate copy."""

from __future__ import annotations

import copy
import hashlib
import json
import tempfile
from pathlib import Path
from typing import Any

import relate

from actpath.storage import DEFAULT_AUDIT_DIRECTORY, list_saved_audits, read_saved_audit
from scripts.build_graph import DEFAULT_SOURCE, create_database, load_graph_data

MIGRATION_FILE = Path(__file__).resolve().parents[1] / "data" / "migrations" / "2026_1744.json"


def _baseline_graph(source_data: dict[str, Any], migration: dict[str, Any]) -> dict[str, Any]:
    """Reconstruct the pre-amendment schedule inside a disposable graph snapshot."""
    data = copy.deepcopy(source_data)
    nodes = {node["id"]: node for node in data["nodes"]}
    for current_id, original_id in migration["baseline"].items():
        current = nodes[current_id]
        original = nodes[original_id]
        for key in ("title", "summary", "source", "article", "effective_date", "date", "recorded_from", "valid_from", "recorded_to", "valid_to", "schedule"):
            if key in original:
                current[key] = original[key]
            else:
                current.pop(key, None)
        current.pop("recorded_to", None)
        current.pop("valid_to", None)
    data["nodes"] = [node for node in data["nodes"] if node["id"] != "law_version_omnibus_2026"]
    data["edges"] = [
        edge for edge in data["edges"]
        if edge["from"] != "law_version_omnibus_2026"
        and edge["to"] != "law_version_omnibus_2026"
        and not (edge["type"] == "GOVERNS_APPLICATION" and edge["from"] == "law_version_ai_act_2024")
    ]
    data["edges"].extend([
        {"from": "law_version_ai_act_2024", "to": "date_annex_iii", "type": "GOVERNS_APPLICATION"},
        {"from": "law_version_ai_act_2024", "to": "date_annex_i", "type": "GOVERNS_APPLICATION"},
    ])
    return data


def _graph_snapshot(database: Path) -> dict[str, Any]:
    with relate.connect(str(database.resolve()), read_only=True) as connection:
        nodes = []
        for row in connection.execute("MATCH (n:LegalNode) RETURN properties(n) AS props, labels(n) AS labels").fetchall():
            props = {key: value for key, value in row["props"].items() if key != "embedding"}
            nodes.append({"id": props.get("id", ""), "labels": sorted(row["labels"]), "properties": props})
        relationships = [
            [row["start"], row["type"], row["end"]]
            for row in connection.execute(
                "MATCH (source:LegalNode)-[r]->(target:LegalNode) "
                "RETURN source.id AS start, type(r) AS type, target.id AS end"
            ).fetchall()
        ]
    nodes.sort(key=lambda item: item["id"])
    relationships.sort()
    payload = {"nodes": nodes, "relationships": relationships}
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    return {**payload, "fingerprint": hashlib.sha256(canonical).hexdigest()}


def _apply_migration(database: Path, migration: dict[str, Any]) -> None:
    with relate.connect(str(database.resolve())) as connection:
        connection.autocommit = False
        try:
            for operation in migration["operations"]:
                kind = operation["op"]
                if kind == "set_properties":
                    connection.execute(
                        "MATCH (n:ApplicationDate {id: $id}) SET n += $properties",
                        {"id": operation["node_id"], "properties": operation["properties"]},
                    )
                elif kind == "create_node":
                    label = operation["label"]
                    if not label.isidentifier():
                        raise ValueError(f"Invalid node label in migration: {label}")
                    connection.execute(
                        f"CREATE (n:{label}:LegalNode $properties)",
                        {"properties": operation["properties"]},
                    )
                elif kind == "create_relationship":
                    rel_type = operation["type"]
                    if not rel_type.isidentifier():
                        raise ValueError(f"Invalid relationship type in migration: {rel_type}")
                    connection.execute(
                        f"MATCH (source:LegalNode {{id: $from}}), (target:LegalNode {{id: $to}}) "
                        f"CREATE (source)-[:{rel_type}]->(target)",
                        {"from": operation["from"], "to": operation["to"]},
                    )
                else:
                    raise ValueError(f"Unsupported migration operation: {kind}")
            connection.commit()
        except Exception:
            connection.rollback()
            raise


def detect_unplanned_losses(before: dict[str, Any], after: dict[str, Any], expected: dict[str, Any]) -> dict[str, list[Any]]:
    """Compare graph identities and return undeclared node or relationship losses."""
    before_nodes = {node["id"] for node in before["nodes"]}
    after_nodes = {node["id"] for node in after["nodes"]}
    before_rels = {tuple(edge) for edge in before["relationships"]}
    after_rels = {tuple(edge) for edge in after["relationships"]}
    unexpected_nodes = sorted((before_nodes - after_nodes) - set(expected.get("removed_nodes", [])))
    declared_rels = {tuple(edge) for edge in expected.get("removed_relationships", [])}
    unexpected_rels = sorted((before_rels - after_rels) - declared_rels)
    return {"nodes": unexpected_nodes, "relationships": [list(edge) for edge in unexpected_rels]}


def rehearse_digital_omnibus(source: Path = DEFAULT_SOURCE, migration_file: Path = MIGRATION_FILE,
                            audit_directory: Path = DEFAULT_AUDIT_DIRECTORY) -> dict[str, Any]:
    """Build the pre-amendment state, apply the Omnibus migration, and audit its impact."""
    migration = json.loads(migration_file.read_text(encoding="utf-8"))
    source_data = load_graph_data(source)
    baseline = _baseline_graph(source_data, migration)
    with tempfile.TemporaryDirectory(prefix="actpath-migration-") as temporary:
        temporary_path = Path(temporary)
        baseline_json = temporary_path / "baseline.json"
        baseline_database = temporary_path / "baseline.rl"
        baseline_json.write_text(json.dumps(baseline, ensure_ascii=False), encoding="utf-8")
        create_database(baseline_json, baseline_database)
        before = _graph_snapshot(baseline_database)
        _apply_migration(baseline_database, migration)
        after = _graph_snapshot(baseline_database)

    expected = migration["expected"]
    before_nodes = {node["id"]: node for node in before["nodes"]}
    after_nodes = {node["id"]: node for node in after["nodes"]}
    actual_added_nodes = sorted(after_nodes.keys() - before_nodes.keys())
    actual_changed_nodes = sorted(
        node_id for node_id in before_nodes.keys() & after_nodes.keys()
        if before_nodes[node_id] != after_nodes[node_id]
    )
    before_rels = {tuple(edge) for edge in before["relationships"]}
    after_rels = {tuple(edge) for edge in after["relationships"]}
    actual_added_rels = sorted([list(edge) for edge in after_rels - before_rels])
    unexpected_losses = detect_unplanned_losses(before, after, expected)
    mismatches = {
        "added_nodes": sorted(set(actual_added_nodes) ^ set(expected.get("added_nodes", []))),
        "updated_nodes": sorted(set(actual_changed_nodes) ^ set(expected.get("updated_nodes", []))),
        "added_relationships": sorted(set(map(tuple, actual_added_rels)) ^ set(map(tuple, expected.get("added_relationships", [])))),
    }
    affected_audits = []
    changed_ids = set(expected.get("updated_nodes", [])) | set(expected.get("added_nodes", []))
    for audit in list_saved_audits(audit_directory):
        try:
            saved = read_saved_audit(Path(audit["path"]))
        except (OSError, relate.Error, ValueError, TypeError):
            continue
        references = {item.get("id") for item in saved["snapshot"].get("references", [])}
        impacted = sorted(changed_ids & references)
        if impacted:
            affected_audits.append({"path": audit["path"], "system_name": saved["system_name"],
                                    "legal_ids": impacted, "reason": "References an Annex I/III application-date node changed by the migration."})
    return {
        "migration_id": migration["id"], "title": migration["title"], "source": migration["source"],
        "before_fingerprint": before["fingerprint"], "after_fingerprint": after["fingerprint"],
        "changed": before["fingerprint"] != after["fingerprint"],
        "actual_added_nodes": actual_added_nodes, "actual_changed_nodes": actual_changed_nodes,
        "actual_added_relationships": actual_added_rels, "unexpected_losses": unexpected_losses,
        "mismatches": mismatches, "passed": not any(unexpected_losses.values()) and not any(mismatches.values()),
        "affected_audits": affected_audits,
    }
