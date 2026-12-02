from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from discover_publication_releases import (
    Sources, deduplicate_review, discovery_health, from_secondary,
    new_organization_review, primary_arxiv_leads, reconcile,
)


PAPER = {"id": 40, "title": "TACO-Zero: Zero-Shot Multi-Reference Compositional Video Editing",
         "authors": "Samuel Teodoro, Soo Ye Kim, Jihyong Oh+, Munchurl Kim+"}
ID = "2611.35430"


class DataCiteFixture(Sources):
    def __init__(self):
        super().__init__()
        self.errors.add("arXiv: HTTP 403")
        self.last_author = "Munchurl Kim"
        self.publisher = "arXiv"

    def json(self, url, provider):
        assert provider == "DataCite" and "2611.35430" not in url
        return {"data": [{"attributes": {
            "titles": [{"title": PAPER["title"].upper().replace("-", "–")}],
            "creators": [{"name": n} for n in ["Samuel Teodoro", "Soo Ye Kim", "Jihyong Oh", self.last_author]],
            "doi": "10.48550/arXiv." + ID, "publisher": self.publisher, "state": "findable",
        }}]}


class ResilienceTest(unittest.TestCase):
    def test_blocked_provider_versus_no_changes(self):
        source = Sources()
        self.assertEqual(discovery_health(source), "BLOCKED")
        source.metrics["arXiv"]["responses"] = 1
        self.assertEqual(discovery_health(source), "BLOCKED")
        source.metrics["arXiv"]["parsed_feeds"] = 1
        self.assertEqual(discovery_health(source), "SUCCESS")
        source.errors.add("Crossref: unavailable")
        self.assertEqual(discovery_health(source), "DEGRADED")

    def test_datacite_fallback_and_repeat(self):
        source = DataCiteFixture()
        proposals, review = reconcile([PAPER], from_secondary([PAPER], source, "DataCite"))
        self.assertEqual(len(proposals), 1)
        self.assertFalse(review)
        self.assertEqual(discovery_health(source), "DEGRADED")
        confirmed = {**PAPER, "arxiv_url": proposals[0]["url"]}
        self.assertEqual(reconcile([confirmed], from_secondary([confirmed], source, "DataCite")), ([], []))

    def test_secondary_cannot_replace_or_promote_an_unverified_identity(self):
        source = DataCiteFixture()
        source.last_author = "Different Person"
        self.assertFalse(list(from_secondary([PAPER], source, "DataCite")))
        source.last_author = "Munchurl Kim"
        source.publisher = "Unaffiliated publisher"
        proposals, review = reconcile([PAPER], from_secondary([PAPER], source, "DataCite"))
        self.assertFalse(proposals)
        self.assertEqual(review[0]["decision"], "Review Required")
        self.assertNotIn("venue_url", review[0])

    def test_public_project_lead_is_review_only(self):
        source = Sources()
        content = PAPER["title"] + " " + PAPER["authors"] + " https://arxiv.org/abs/" + ID
        evidence = "https://cmlab-korea.github.io/Example/"
        found = list(primary_arxiv_leads(PAPER, content, evidence, source, "GitHub Pages"))
        self.assertEqual(len(deduplicate_review(found + found)), 1)
        self.assertEqual(reconcile([PAPER], found)[0], [])
        found = list(primary_arxiv_leads(PAPER, content + " https://arxiv.org/abs/2611.00001", evidence,
                                         source, "GitHub Pages"))
        self.assertFalse(found)

    def test_otter_when_unregistered(self):
        class ProjectFixture(Sources):
            def json(self, url, provider):
                return [{"visibility": "public", "name": "OTTER", "has_pages": True}]

            def get(self, url, provider):
                return """<h1>OTTER</h1><p class="subtitle">One-Step Teacher-Free Image Restoration
                via Nonparametric Score Distillation</p>
                <div class="authors">Seungho Choi, Sanglim Han, Victoria Vesna, Jihyong Oh</div>
                <p>Chung-Ang University</p>"""

        source = ProjectFixture()
        people = [{"name": "Seungho Choi"}]
        leads = list(new_organization_review([], people, source))
        self.assertEqual(leads[0]["url"], "https://cmlab-korea.github.io/OTTER/")
        self.assertEqual(leads[0]["decision"], "Review Required")
        self.assertEqual(discovery_health(source), "BLOCKED")  # New-paper leads do not validate release tracking.
        self.assertFalse(list(new_organization_review([{"short": "OTTER", "title": "OTTER"}], people, source)))
        self.assertFalse(list(new_organization_review([], [{"name": "Different Person"}], source)))
