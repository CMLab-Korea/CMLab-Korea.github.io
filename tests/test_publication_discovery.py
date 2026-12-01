import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from discover_publication_releases import (apply, candidate, exact, from_arxiv, identity,
                                           proposal_key, reconcile, release_fingerprint, repo_records, safe_url, unseen_proposals)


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
