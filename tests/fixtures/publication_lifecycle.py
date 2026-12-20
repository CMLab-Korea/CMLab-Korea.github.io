"""Generate isolated publication lifecycle states and their real Pages output."""
import copy
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from stage_discoverability import PAGES, stage
from sync_publications import update_catalog
from validate_journal_metrics import audit

base = json.loads((ROOT / "tests/fixtures/jcr-synthetic.json").read_text())
registry = base["registry"]
journal = registry["journals"][0]
journal["metrics"] = base["records"]
journal["scie"] = [{"year": 2027, "status": "indexed", "verification_status": "verified",
                    "public_authorized": True}]
registry["journals"].append({**journal, "journal_id": "unrated", "official_name": "Synthetic Unrated Journal",
                             "aliases": [], "issn": None, "eissn": None, "metrics": [], "scie": []})

links = {"arxiv_url": "https://arxiv.org/abs/2601.00001",
         "project_url": "https://example.org/research",
         "teaser": "assets/research.webp", "media_folder": "Stable media folder"}
paper = {**base["publications"][3], **links, "authors": "Synthetic Collaborator, Jihyong Oh†",
         "area": "Pixel-Level Intelligence", "short": "Synthetic", "summary_ko": "검증용 연구입니다."}
papers = [
    {**paper, "id": 101, "catalog_number": "U4", "title": "Synthetic Journal Transition"},
    {**paper, "id": 102, "catalog_number": "U3", "title": "Synthetic Conference Transition"},
    {**paper, "id": 103, "catalog_number": "U2", "title": "Synthetic Unrated Transition"},
    {**paper, "id": 104, "title": "Synthetic Remaining Manuscript", "venue_short": "Manuscript"}
]
papers[-1].pop("arxiv_url", None)
news = [{"date": "2026-12-17", "category": "Publication", "headline": ["Synthetic acceptance"],
         "headline_ko": ["가상 게재 승인"], "publication_updates": [
             {"id": 101, "acceptance": {"type": "Journal", "venue": "Synthetic Journal",
                                        "venue_short": "Synth", "year": 2026}},
             {"id": 102, "acceptance": {"type": "Conference", "venue": "Synthetic Conference",
                                        "venue_short": "SConf'26", "year": 2026}},
             {"id": 103, "acceptance": {"type": "Journal", "venue": "Synthetic Unrated Journal",
                                        "venue_short": "Unrated", "year": 2026}}
         ]}]


def catalog(items):
    groups = update_catalog(items, news)
    return groups[0] + groups[1]


accepted = catalog(copy.deepcopy(papers))
published = copy.deepcopy(accepted)
promoted = next(record for record in published if record["id"] == 101)
promoted.update(status="Published", year=2027, venue_url="https://doi.org/10.99999/synthetic",
                volume="12", article_number="15")
expected = copy.deepcopy(published)
assert catalog(published) == expected, "An acceptance replay must preserve final publisher metadata"

for records in (accepted, published):
    assert {p["id"] for p in records} == {p["id"] for p in papers}
    by_id = {p["id"]: p for p in records}
    assert [(by_id[i]["catalog_number"], by_id[i]["type"]) for i in (101, 102, 103, 104)] == [
        ("J2", "Journal"), ("C1", "Conference"), ("J1", "Journal"), ("U1", "Preprint")]
    assert all(by_id[i]["accepted_on"] == news[0]["date"] for i in (101, 102, 103))
    assert all(p[k] == v for p in records for k, v in links.items()
               if p["id"] != 104 or k != "arxiv_url")
    assert audit(registry, records)[1] == [("J1", "no-verified-common-edition")]

for name, records in (("accepted", accepted), ("published", published)):
    target = Path(sys.argv[1]) / name
    (target / "ko").mkdir(parents=True)
    for path in (*PAGES, "robots.txt"):
        shutil.copy(ROOT / path, target / path)
    (target / "data").mkdir()
    shutil.copy(ROOT / "data/projects.json", target / "data/projects.json")
    inputs = {"publications": records, "news": news, "journals": registry,
              "research-output": {"manuscripts_in_preparation": 1}}
    for key, value in inputs.items():
        (target / "data" / f"{key}.json").write_text(json.dumps(value))
    stage(target, ROOT)
