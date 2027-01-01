from collections import Counter, defaultdict
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from discover_publication_releases import apply, from_publishers, publisher_targets, release_fingerprint, unseen_proposals
from index_site_media import load, save
from validate_journal_metrics import publisher_doi


class FixtureSources:
    def __init__(self):
        self.metrics = defaultdict(Counter)
        self.errors = set()
        self.rows = []
        self.pages = {}
        self.calls = []
        self.link_status = {}

    def json(self, url, provider):
        self.calls.append((provider, url))
        if provider == "Crossref":
            if self.rows is None:
                self.errors.add("Crossref: HTTP 429")
                return None
            return {"message": {"items": self.rows}} if "?" in url else {"message": self.rows[0]}
        return self.pages.get(provider)

    def get(self, url, provider):
        self.calls.append((provider, url))
        if url not in self.pages:
            self.errors.add(f"{provider}: HTTP 403")
        return self.pages.get(url)


def html_metadata(**fields):
    return "".join(f'<meta name="{name}" content="{escape(value, quote=True)}">'
                   for name, values in fields.items() for value in
                   (values if isinstance(values, list) else [values]))


class PublisherDiscoveryTest(unittest.TestCase):
    def setUp(self):
        self.paper = dict(id=7, title="A Verified Sticker Paper", authors="First Author* and Last Author†",
                          type="Journal", status="Accepted", venue="Neurocomputing", year=2026,
                          accepted_on="2026-12-17", media_folder="paper-7")
        self.journals = [dict(journal_id="neurocomputing", official_name="Neurocomputing",
                              aliases=[], issn="0925-2312", eissn="1872-8286")]
        self.conferences = {"cvpr": {"name": "CVPR", "abbreviation": "CVPR"},
                            "iclr": {"name": "ICLR", "abbreviation": "ICLR"}}
        self.editions = {f"{name}-2027": {"id": f"{name}-2027", "year": 2027, "conference_id": name}
                         for name in self.conferences}
        self.url = "https://www.sciencedirect.com/science/article/pii/S0925231226034478"
        self.doi = "10.1016/j.neucom.2026.136049"
        self.sources = FixtureSources()
        self.row = {"title": [self.paper["title"]], "author": [{"given": "First", "family": "Author"},
                     {"given": "Last", "family": "Author"}], "type": "journal-article", "DOI": self.doi,
                    "container-title": ["Neurocomputing"], "ISSN": ["0925-2312"],
                    "resource": {"primary": {"URL": self.url + "?tracking=ignored"}},
                    "published-online": {"date-parts": [[2026, 12, 23]]}, "article-number": "unverified"}
        self.sources.rows = [self.row]
        self.meta = {"citation_title": self.paper["title"], "citation_author": ["First Author", "Last Author"],
                     "citation_doi": self.doi, "citation_journal_title": "Neurocomputing",
                     "citation_publication_stage": "Journal Pre-proof"}
        self.sources.pages[self.url] = html_metadata(**self.meta)

    def scan(self, paper=None):
        return from_publishers([paper or self.paper], self.sources, self.journals,
                               self.conferences, self.editions)

    def test_normalizes_only_supported_publisher_dois(self):
        for value in (" 10.1016/J.NEUCOM.2026.136049 ", "HTTPS://DOI.ORG/10.1016%2FJ.NEUCOM.2026.136049"):
            self.assertEqual(publisher_doi(value), self.doi)
        for value in (None, 10, "10.48550/arXiv.2604.26883", "10.1016/a b", "10.1016/a%20b",
                      "10.1016/a%ZZ", "10.1016/a%252Fb", "10.1016///", "https://doi.org/10.1016/a?x=1",
                      "https://doi.org.evil.test/10.1016/a", "https://doi.org/10.1016/a#section"):
            with self.subTest(value=value):
                self.assertEqual(publisher_doi(value), "")

    def test_doi_conflicts_do_not_overwrite_or_assign_twice(self):
        other = {**self.paper, "id": 9}
        args = self.sources, self.journals, self.conferences, self.editions
        proposed, review = from_publishers([self.paper, other], *args)
        self.assertFalse(proposed)
        self.assertEqual({r["id"] for r in review if "multiple" in r["reason"]}, {7, 9})
        other.update(doi=self.doi, status="Published", volume="3", pages="1–8", venue_url=self.url)
        proposed, review = from_publishers([self.paper, other], *args)
        self.assertFalse(proposed)
        self.assertIn("conflicts", review[0]["reason"])
        found, review = self.scan({**self.paper, "doi": "10.1016/different", "venue_url": self.url})
        self.assertFalse(found)
        self.assertTrue(review)

    def test_completion_by_status_stage_and_locator(self):
        journal = {**self.paper, "status": "Published", "venue_url": self.url,
                   "doi": self.doi, "pages": "12–21"}
        self.assertTrue(list(publisher_targets([journal])))
        self.assertFalse(list(publisher_targets([{**journal, "volume": "8"}])))
        final = {**journal, "publisher_release": {"stage": "version_of_record"}}
        self.assertFalse(list(publisher_targets([final])))
        for stage in ("journal_preproof", "in_press", "early_access"):
            self.assertTrue(list(publisher_targets([{**journal, "volume": "8",
                                                     "publisher_release": {"stage": stage}}])))
        self.assertTrue(list(publisher_targets([{**final, "status": "Accepted"}])))
        self.assertTrue(list(publisher_targets([{**final, "pages": ""}])))
        conference = {**journal, "type": "Conference", "doi": ""}
        self.assertFalse(list(publisher_targets([conference])))
        self.assertTrue(list(publisher_targets([{**conference, "status": "Accepted"}])))

    def test_accepted_in_press_and_idempotent_atomic_changes(self):
        proposals, review = self.scan()
        self.assertFalse(review)
        self.assertEqual(proposals[0]["changes"], {
            "doi": self.doi, "venue_url": self.url,
            "publisher_release": {"stage": "journal_preproof", "available_online": "2026-12-23"},
        })
        fingerprint = release_fingerprint(proposals)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            path = root / "data/publications.json"
            save(path, [self.paper])
            apply(root, proposals)
            updated = load(path)[0]
            self.assertEqual((updated["id"], updated["status"], updated["year"], updated["media_folder"]),
                             (7, "Accepted", 2026, "paper-7"))
            self.assertEqual(self.scan(updated), ([], []))
        from discover_publication_releases import proposal_key
        self.assertEqual(unseen_proposals(proposals, {proposal_key(proposals[0])}), [])
        self.assertEqual(fingerprint, release_fingerprint(self.scan()[0]))

    def test_elsevier_resolver_location_is_canonicalized(self):
        self.row.pop("resource")
        resolver = "https://doi.org/" + self.doi
        self.sources.link_status[resolver] = (
            302, "https://linkinghub.elsevier.com/retrieve/pii/S0925231226034478?source=doi")
        proposals, _ = self.scan()
        self.assertEqual(proposals[0]["changes"]["venue_url"], self.url)

    def test_final_record_preserves_existing_url_and_online_date(self):
        existing = {**self.paper, "doi": self.doi, "venue_url": self.url + "?old=keep",
                    "publisher_release": {"stage": "journal_preproof", "available_online": "2026-12-23"}}
        self.sources.pages[self.url] = html_metadata(**{**self.meta, "citation_publication_stage": "Version of Record",
            "citation_publication_date": "2027-01-10", "citation_volume": "20", "citation_issue": "4",
            "citation_article_number": "106"})
        found, _ = self.scan(existing)
        patch = found[0]["changes"]
        self.assertNotIn("venue_url", patch)
        self.assertEqual((patch["status"], patch["year"], patch["article_number"]), ("Published", 2027, "106"))
        self.assertEqual(patch["publisher_release"]["available_online"], "2026-12-23")
        self.assertFalse(list(publisher_targets([{**existing, **patch}])))

    def test_fuzzy_title_incomplete_reversed_authors_and_wrong_venue_do_not_match(self):
        for changes in ({"title": ["A Verified Sticker Paper Plus"]}, {"author": self.row["author"][:1]},
                        {"author": self.row["author"][::-1]}, {"container-title": ["Another Journal"]},
                        {"ISSN": ["1234-5678"]}, {"type": "posted-content"}):
            with self.subTest(changes=changes):
                self.sources.rows = [{**self.row, **changes}]
                self.assertEqual(self.scan(), ([], []))
        self.sources.rows = [self.row]
        self.sources.pages[self.url] = html_metadata(**{**self.meta, "citation_author": ["First Author"]})
        proposed, review = self.scan()
        self.assertFalse(proposed)
        self.assertEqual(review[0]["decision"], "Review Required")

    def test_access_failure_and_missing_index_preserve_catalog(self):
        self.sources.pages.clear()
        proposed, review = self.scan()
        self.assertFalse(proposed)
        self.assertEqual(review[0]["decision"], "Review Required")
        self.sources.rows = []
        self.assertEqual(self.scan(), ([], []))
        self.sources.rows = None
        self.assertEqual(self.scan(), ([], []))
        self.assertIn("Crossref: HTTP 429", self.sources.errors)

    def test_official_proceedings_discovery_without_doi(self):
        paper = {**self.paper, "type": "Conference", "venue": "CVPR", "year": 2027,
                 "conference_edition_id": "cvpr-2027"}
        self.sources.rows = []
        path = "/content/CVPR2027/html/Author_Sticker_CVPR_2027_paper.html"
        url = "https://openaccess.thecvf.com" + path
        self.sources.pages["https://openaccess.thecvf.com/CVPR2027?day=all"] = f'<a href="{path}">{paper["title"]}</a>'
        self.sources.pages[url] = html_metadata(citation_title=paper["title"],
                                                citation_author=["First Author", "Last Author"])
        self.assertEqual(self.scan(paper)[0][0]["changes"],
                         {"venue_url": url, "publisher_release": {"stage": "proceedings"}, "status": "Published"})

    def test_openreview_requires_official_proceedings_group(self):
        paper = {**self.paper, "type": "Conference", "venue": "ICLR", "year": 2027,
                 "conference_edition_id": "iclr-2027"}
        self.sources.rows = []
        content = {"title": {"value": paper["title"]}, "authors": {"value": ["First Author", "Last Author"]},
                   "venue": {"value": "ICLR 2027 Poster"}, "venueid": {"value": "ICLR.cc/2027/Conference/Submission"}}
        self.sources.pages["OpenReview Proceedings"] = {"notes": [{"forum": "Paper_7", "content": content}]}
        self.assertEqual(self.scan(paper), ([], []))
        content["venueid"]["value"] = "ICLR.cc/2027/Conference"
        self.assertEqual(self.scan(paper)[0][0]["changes"]["venue_url"], "https://openreview.net/forum?id=Paper_7")
