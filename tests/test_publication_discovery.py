import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from discover_publication_releases import (
    GITHUB, Sources, apply, authors, candidate, exact, from_arxiv, identity, new_arxiv_review,
    proposal_key, reconcile, release_fingerprint, repo_records, safe_url, unseen_proposals, verify_tracking,
)


class DiscoveryTest(unittest.TestCase):
    def setUp(self):
        self.paper = {"id": 901, "short": "Example", "title": "Example: Verified Visual Results",
                      "authors": "Example Author*, Second Author†", "type": "Preprint",
                      "catalog_number": "U1", "venue_short": "Manuscript", "status": "Under Review"}
        self.page = "https://cmlab-korea.github.io/Example/"
        self.repo = "https://github.com/CMLab-Korea/Example"
        self.arxiv = "https://arxiv.org/abs/2701.00001v2"

    def test_exact_title_and_complete_author_list(self):
        self.assertTrue(exact(self.paper, "Example: Verified Visual Results", ["Example Author", "Second Author"]))
        self.assertFalse(exact(self.paper, "Example: Verified Visual Result", ["Example Author", "Second Author"]))
        self.assertFalse(exact(self.paper, self.paper["title"], ["Example Author", "Different Author"]))
        self.assertFalse(identity(self.paper, '<h1>Example</h1><script>Example Author and Second Author</script>'))

    def test_existing_links_and_ambiguity(self):
        project = candidate(self.paper, "project_url", self.page, self.repo, "fixture")
        other = candidate(self.paper, "project_url", self.page.replace("Example", "Another"), self.repo, "fixture")
        proposed, review = reconcile([self.paper], [project, other])
        self.assertFalse(proposed)
        self.assertEqual(len(review), 2)
        proposed, review = reconcile([{**self.paper, "project_url": other["url"]}], [project])
        self.assertFalse(proposed)
        self.assertEqual(review[0]["decision"], "Review Required")

    def test_project_move_needs_identity_and_authoritative_evidence(self):
        old = self.page
        new = self.page.replace("Example", "arXiv-Example")
        paper = {**self.paper, "project_url": old, "arxiv_url": self.arxiv}
        item = candidate(paper, "project_url", new, new, "verified page")
        sources = Sources()
        sources.cache[old] = None
        sources.cache[new] = f"{paper['title']} Example Author, Second Author {self.arxiv}"
        api = GITHUB + "repos/CMLab-Korea/"
        sources.cache[api + "Example"] = None
        sources.cache[api + "arXiv-Example"] = '{"id": 120, "full_name": "CMLab-Korea/arXiv-Example", "visibility": "public"}'
        sources.link_status[api + "Example"] = (301, GITHUB + "repositories/120")
        for status in (200, 302, 403, 429, 500):
            with self.subTest(status=status):
                sources.link_status[old] = (status, new)
                self.assertEqual(reconcile([paper], [item], sources)[0], [])
        for status in (301, 308, 404, 410):
            with self.subTest(status=status):
                sources.link_status[old] = (status, new if status in (301, 308) else None)
                self.assertEqual(reconcile([paper], [item], sources)[0][0]["replaces"], old)
        sources.link_status[api + "Example"] = (404, None)
        self.assertEqual(reconcile([paper], [item], sources)[0], [])
        sources.link_status[old] = (301, new)
        sources.cache[new] = f"{paper['title']} Second Author, Example Author {self.arxiv}"
        self.assertEqual(reconcile([paper], [item], sources)[0], [])

    def test_wrong_code_candidate_stays_in_review(self):
        code = candidate(self.paper, "code_url", self.repo, self.repo, "placeholder", True)
        proposed, review = reconcile([self.paper], [code])
        self.assertFalse(proposed)
        self.assertEqual(review[0]["decision"], "Review Required")

    def test_revision_requires_same_id_and_new_version(self):
        current = {**self.paper, "arxiv_url": self.arxiv.replace("v2", "v1")}
        revision = candidate(current, "arxiv_revision", self.arxiv, self.arxiv, "fixture")
        self.assertEqual(reconcile([current], [revision])[0], [revision])
        self.assertFalse(reconcile([{**current, "arxiv_revision": self.arxiv}], [revision])[0])
        wrong = {**revision, "url": self.arxiv.replace("00001", "00002")}
        self.assertFalse(reconcile([current], [wrong])[0])

    def test_arxiv_metadata_and_hf_id(self):
        class Fixture:
            errors = set()

            def get(self, url, provider):
                return """<feed xmlns="http://www.w3.org/2005/Atom">
                <entry><id>http://arxiv.org/abs/2701.00001v2</id>
                <title>Example: Verified Visual Results</title>
                <author><name>Example Author</name></author>
                <author><name>Second Author</name></author>
                </entry></feed>"""

            def json(self, url, provider):
                return {"id": "2701.00001"}

        found = list(from_arxiv([self.paper], Fixture()))
        self.assertEqual({item["field"] for item in found}, {"arxiv_url", "arxiv_revision", "Hugging Face Paper"})
        self.assertTrue(all(item["decision"] == "Verified" for item in found))

    def test_taco_zero_external_project_and_repeat(self):
        paper = {"id": 40, "title": "TACO-Zero: Zero-Shot Multi-Reference Compositional Video Editing",
                 "authors": "Samuel Teodoro, Soo Ye Kim, Jihyong Oh+, Munchurl Kim+"}
        project = "https://kaist-viclab.github.io/taco-zero-site/"
        arxiv = "https://arxiv.org/abs/2611.35430v1"

        class TacoSource:
            errors = set()
            page = f'<h1>Zero-Shot Multi-Reference Compositional Video Editing</h1>Samuel Teodoro, Soo Ye Kim, Jihyong Oh, Munchurl Kim <a href="{arxiv}">Paper</a>'

            def get(self, url, provider):
                if provider == "GitHub Pages":
                    return self.page
                return f"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:a="http://arxiv.org/schemas/atom">
                <entry><id>{arxiv}</id><title>{paper["title"]}</title>
                <author><name>Samuel Teodoro</name></author><author><name>Soo Ye Kim</name></author>
                <author><name>Jihyong Oh</name></author><author><name>Munchurl Kim</name></author>
                <a:comment>Project: {project}</a:comment></entry></feed>"""

            def json(self, url, provider):
                return None

        source = TacoSource()
        proposed, review = reconcile([paper], from_arxiv([paper], source))
        self.assertFalse(review)
        changes = {item["field"]: item["url"] for item in proposed}
        self.assertEqual(changes["project_url"], project)
        current = {**paper, **changes}
        self.assertEqual(reconcile([current], from_arxiv([current], source)), ([], []))
        source.page = source.page.replace("Soo Ye Kim", "Different Author")
        proposed, review = reconcile([paper], from_arxiv([paper], source))
        self.assertNotIn("project_url", {item["field"] for item in proposed})
        self.assertIn("project_url", {item["field"] for item in review})

    def test_three_held_out_titles_and_repeat(self):
        import xml.etree.ElementTree as ET
        from urllib.parse import parse_qs, urlsplit
        catalog = json.loads((Path(__file__).resolve().parents[1] / "data/publications.json").read_text())
        real = [p for p in catalog if p.get("short") in {"TACO-Zero", "PerturbGS", "DOMINO"}]
        namespace = "{http://www.w3.org/2005/Atom}"
        feed = ET.Element(namespace + "feed")
        for paper in real:
            entry = ET.SubElement(feed, namespace + "entry")
            ET.SubElement(entry, namespace + "id").text = paper["arxiv_url"]
            ET.SubElement(entry, namespace + "title").text = paper["title"].upper().replace("-", "–")
            for name in authors(paper):
                ET.SubElement(ET.SubElement(entry, namespace + "author"), namespace + "name").text = name

        class SavedFixture:
            errors = set()

            def get(self, url, provider):
                query = parse_qs(urlsplit(url).query)["search_query"][0]
                assert "ti:" in query and "id:" not in query
                return ET.tostring(feed)

            def json(self, url, provider):
                return None

        source = SavedFixture()
        self.assertEqual(len(real), 3)
        self.assertTrue(all(row["matched"] for row in verify_tracking(real, source)))
        held_out = [{**p, "arxiv_url": ""} for p in real]
        candidates = list(from_arxiv(held_out, source))
        self.assertEqual(len(reconcile(held_out, candidates)[0]), 3)
        self.assertEqual(reconcile(real, candidates), ([], []))

    def test_unregistered_requires_affiliations_and_never_applies(self):
        class Source:
            errors = set()
            affiliation = "Chung-Ang University"

            def get(self, url, provider):
                return f"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:a="http://arxiv.org/schemas/atom">
                <entry><id>https://arxiv.org/abs/2611.40957</id><title>OTTER</title>
                <author><name>Seungho Choi</name><a:affiliation>{self.affiliation}</a:affiliation></author>
                <author><name>Jihyong Oh</name><a:affiliation>Chung-Ang University</a:affiliation></author>
                </entry></feed>"""

        source = Source()
        roster = [{"name": "Seungho Choi"}]
        self.assertEqual(len(list(new_arxiv_review([], roster, source))), 1)
        self.assertFalse(list(new_arxiv_review([{"title": "OTTER"}], roster, source)))
        source.affiliation = ""
        self.assertFalse(list(new_arxiv_review([], roster, source)))

    def test_apply_preserves_identity_and_acceptance(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "data").mkdir()
            path = root / "data/publications.json"
            path.write_text(json.dumps([self.paper]))
            (root / "data/news.json").write_text("[]")
            project = candidate(self.paper, "project_url", self.page, self.repo, "fixture")
            apply(root, [project])
            result, = json.loads(path.read_text())
        for field in ("id", "catalog_number", "type", "status"):
            self.assertEqual(result[field], self.paper[field])
        self.assertEqual(result["venue_short"], "Preprint")
        self.assertNotIn("accepted_on", result)

    def test_pr_fingerprint_tracks_changes_not_evidence(self):
        first = candidate(self.paper, "project_url", self.page, self.repo, "fixture")
        second = {**first, "field": "arxiv_url", "url": self.arxiv}
        self.assertEqual(release_fingerprint([first, second]), release_fingerprint([second, {**first, "reason": "new"}]))
        self.assertNotEqual(release_fingerprint([first, second]), release_fingerprint([first]))
        self.assertEqual(unseen_proposals([first, second], {proposal_key(first)}), [second])

    def test_private_repositories_are_filtered_before_lookup(self):
        class Fixture:
            def json(self, url, provider):
                return [{"name": "example-private", "visibility": "private", "private": True},
                        {"name": "example-public", "visibility": "public", "private": False},
                        {"name": "example-internal", "visibility": "internal", "private": False}]

        self.assertEqual([repo["name"] for repo in repo_records(Fixture())], ["example-public"])

    def test_private_or_tokenized_url_is_never_emitted(self):
        for url in ("https://drive.google.com/drive/folders/test", self.repo+"?token=example",
                    "https://user@github.com/CMLab-Korea/Example",
                    "https://huggingface.co/private-org/Example?token=example"):
            self.assertFalse(safe_url(url))
            self.assertIsNone(candidate(self.paper, "project_url", url, self.repo, "fixture"))


if __name__ == "__main__":
    unittest.main()
