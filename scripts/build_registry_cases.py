"""Build tests/registry_cases.json from the public algorithm-register snapshots.

Input (committed, see submission/scale_eval/registry_raw/SOURCES.json):

* the Dutch Algorithm Register CSV download (algoritmes.overheid.nl, 1573 rows);
* the UK Algorithmic Transparency Recording Standard records (GOV.UK, 153 records, text split by heading).

Sample (fixed before any ActPath run): every Dutch entry the publishing organisation filed as
"Hoog-risico AI-systeem", plus NL_PER_OTHER_CATEGORY entries drawn at random (seed SEED) from each of the
two other Dutch publication categories, plus every UK record that has a Tier 1 description.

Expected answers:

* Dutch entries are register-labelled: the publication category the organisation chose is mapped with
  NL_LABEL_MAPPING. The two non-high-risk categories are an implied "not high-risk AI" (the organisation
  did not file the entry as a high-risk AI system); they do not say whether the system is AI at all.
* UK entries are agent-labelled: a separate Claude process that never saw ActPath's code or outputs read
  only the entry text and the AI Act text (Articles 3(1), 5, 6, 50 and Annex III) and fixed the answer
  with a short justification (submission/scale_eval/registry_labels/).

Dutch entries also carry an English translation made by a separate process that saw only the Dutch text,
and an agent second opinion that is NOT the expected answer (it is used only to sort discrepancies).

Usage:
  python -m scripts.build_registry_cases --agent-input   # write the entry texts the agents read
  python -m scripts.build_registry_cases                 # merge agent outputs, write tests/registry_cases.json
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import random
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "submission" / "scale_eval" / "registry_raw"
LABELS = ROOT / "submission" / "scale_eval" / "registry_labels"
CASES_PATH = ROOT / "tests" / "registry_cases.json"
SEED = 20261211
NL_PER_OTHER_CATEGORY = 50
DOWNLOADED_ON = "2026-12-11"
NL_HIGH_RISK = "Hoog-risico AI-systeem"
NL_LABEL_MAPPING = {
    NL_HIGH_RISK: "HIGH_RISK",
    "Impactvolle algoritmes": "NOT_HIGH_RISK",
    "Overige algoritmes": "NOT_HIGH_RISK",
}
LABELS_ALLOWED = ("PROHIBITED", "HIGH_RISK", "NOT_HIGH_RISK")
NL_TEXT_FIELDS = ("name", "description_short", "goal")
NL_RAW_FIELDS = ("name", "organization", "description_short", "category", "status", "goal", "methods_and_models",
                 "human_intervention", "provider", "publication_category", "algorithm_id", "publication_dt")
UK_TEXT_HEADINGS = ("name", "description")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sources() -> dict[str, Any]:
    return json.loads((RAW / "SOURCES.json").read_text(encoding="utf-8"))


def _gz_text(name: str) -> str:
    return gzip.decompress((RAW / name).read_bytes()).decode("utf-8-sig")


def load_nl() -> list[dict[str, str]]:
    reader = csv.DictReader(io.StringIO(_gz_text("nl_algoritmeregister_NLD_current.csv.gz")))
    return list(reader)


def sample_nl(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    rows = sorted(rows, key=lambda row: int(row["algorithm_id"]))
    rng = random.Random(SEED)
    picked = [row for row in rows if row["publication_category"] == NL_HIGH_RISK]
    for category in sorted(NL_LABEL_MAPPING):
        if category == NL_HIGH_RISK:
            continue
        pool = [row for row in rows if row["publication_category"] == category]
        picked.extend(rng.sample(pool, NL_PER_OTHER_CATEGORY))
    return picked


def nl_entry(row: dict[str, str], source: dict[str, Any]) -> dict[str, Any]:
    name, short, goal = (_clean(row[field]) for field in NL_TEXT_FIELDS)
    text = f"{name}. {short} {goal}".strip()
    return {
        "id": f"nl-{row['algorithm_id']}",
        "register": "NL Algoritmeregister",
        "lang": "nl",
        "source_url": f"https://algoritmes.overheid.nl/nl/algoritme/{row['algorithm_id']}",
        "official_retrieved_at": source["official_retrieved_at"],
        "downloaded_on": DOWNLOADED_ON,
        "organisation": _clean(row["organization"]),
        "title": name,
        "text": text,
        "raw": {field: row[field] for field in NL_RAW_FIELDS},
        "register_label": row["publication_category"],
    }


def load_uk() -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    records = json.loads(_gz_text("uk_atrs_records.json.gz"))
    sections: dict[str, list[dict[str, Any]]] = {}
    for line in _gz_text("uk_atrs_sections.jsonl.gz").splitlines():
        if line.strip():
            item = json.loads(line)
            sections.setdefault(item["record_id"], []).append(item)
    return records, sections


def uk_entry(record: dict[str, Any], sections: list[dict[str, Any]]) -> dict[str, Any] | None:
    first = {}
    for item in sorted(sections, key=lambda item: item["section_number"]):
        if item["heading_key"] in UK_TEXT_HEADINGS and item["heading_key"] not in first and _clean(item["text"]):
            first[item["heading_key"]] = _clean(item["text"])
    if "description" not in first:
        return None
    title = _clean(record["title"])
    name = first.get("name") or title
    return {
        "id": f"uk-{record['record_id']}",
        "register": "UK ATRS",
        "lang": "en",
        "source_url": record["source_url"],
        "official_retrieved_at": "2026-10-26",
        "downloaded_on": DOWNLOADED_ON,
        "organisation": _clean(str(record.get("organisation") or "")),
        "title": title,
        "text": f"{name}. {first['description']}",
        "raw": {"title": title, "organisation": record.get("organisation"), "phase": record.get("phase"),
                "function": record.get("function"), "date_published": record.get("date_published"),
                "gov_uk_summary": record.get("description"), "tier1_name": first.get("name"),
                "tier1_description": first["description"]},
        "register_label": None,
    }


def build_entries() -> list[dict[str, Any]]:
    sources = {item["file"]: item for item in _sources()["files"]}
    nl_source = sources["nl_algoritmeregister_NLD_current.csv.gz"]
    entries = [nl_entry(row, nl_source) for row in sample_nl(load_nl())]
    records, sections = load_uk()
    for record in sorted(records, key=lambda item: item["source_url"]):
        entry = uk_entry(record, sections.get(record["record_id"], []))
        if entry:
            entries.append(entry)
    return entries


def _read_agent_outputs(kind: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for path in sorted(LABELS.glob(f"{kind}_out_*.json")):
        for item in json.loads(path.read_text(encoding="utf-8")):
            out[item["id"]] = item
    return out


def build_cases() -> dict[str, Any]:
    entries = build_entries()
    labels = _read_agent_outputs("label")
    translations = _read_agent_outputs("translate")
    cases = []
    for entry in entries:
        case = dict(entry)
        agent = labels.get(entry["id"])
        if agent and agent["label"] not in LABELS_ALLOWED:
            raise ValueError(f"{entry['id']}: unknown agent label {agent['label']}")
        if entry["register_label"]:
            case["expected"] = NL_LABEL_MAPPING[entry["register_label"]]
            case["label_source"] = "register"
            case["agent_second_opinion"] = agent
            translated = translations.get(entry["id"])
            if not translated:
                raise ValueError(f"{entry['id']}: no translation")
            case["text_en_machine"] = translated["text_en"]
        else:
            if not agent:
                raise ValueError(f"{entry['id']}: no agent label")
            case["expected"] = agent["label"]
            case["label_source"] = "agent"
            case["agent_label"] = agent
        cases.append(case)
    return {
        "meta": {
            "built_by": "python -m scripts.build_registry_cases",
            "seed": SEED,
            "nl_per_other_category": NL_PER_OTHER_CATEGORY,
            "nl_label_mapping": NL_LABEL_MAPPING,
            "labels": list(LABELS_ALLOWED),
            "raw_snapshot_sha256": {item["file"]: item.get("sha256") for item in _sources()["files"] if item.get("sha256")},
            "agent_prompts": sorted(path.name for path in LABELS.glob("*_prompt.md")),
            "note": ("Expected answers were fixed before ActPath was run on any entry. NL: the register's publication "
                     "category (organisation's own filing), mapped as above. UK: a separate agent that saw only the "
                     "entry text and the AI Act text."),
        },
        "cases": cases,
    }


def write_agent_input() -> None:
    LABELS.mkdir(parents=True, exist_ok=True)
    entries = build_entries()
    items = [{"id": entry["id"], "text": entry["text"]} for entry in entries]
    (LABELS / "entries_for_agents.json").write_text(json.dumps(items, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(items)} entries ({sum(entry['lang'] == 'nl' for entry in entries)} NL, "
          f"{sum(entry['lang'] == 'en' for entry in entries)} UK)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--agent-input", action="store_true", help="write the entry texts the agents read")
    args = parser.parse_args()
    if args.agent_input:
        write_agent_input()
        return
    data = build_cases()
    CASES_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(data['cases'])} cases -> {CASES_PATH.relative_to(ROOT)} sha256 {sha256_file(CASES_PATH)}")


if __name__ == "__main__":
    main()
