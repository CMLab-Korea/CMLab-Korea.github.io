from html import escape
import json
import re
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from stage_discoverability import distinction_badge, PAGES, localized_feature_card, publication_list, read_json, recent_updates, publication_counts, reviewer_cards, representative_papers, selected_work_pools, stage


from index_site_media import resolve_publication_media, validate_gallery
from sync_publications import update_catalog
from validate_journal_metrics import validate_catalog


class DiscoverabilityTest(unittest.TestCase):
    def test_static_member_homepages_preserve_names_order_and_marks(self):
        from stage_discoverability import linked_member_byline, member_homepages
        people = [
            {"name": "A Member", "aliases": ["A. Member"], "group": "alumni",
             "url": "https://example.edu/profile/"},
            {"name": "Same Name", "url": "https://example.edu/member"},
            {"name": "No Homepage"},
        ]
        collaborators = [{"person": "Same Name", "url": "https://example.edu/other"}]
        markup = linked_member_byline("Same Name*, A. Member† and No Homepage", member_homepages(people, collaborators))
        self.assertEqual(markup, 'Same Name*, <a href="https://example.edu/profile/" '
                         'rel="noopener noreferrer">A. Member</a>† and No Homepage')

    def test_gallery_validates_bilingual_fields_catalog_numbers_and_media(self):
        events = read_json(ROOT, "gallery.json")
        validate_gallery(events, ROOT)
        first, second = events[:2]
        invalid = (
            ([dict(first, summary_ko="")], "missing summary_ko"),
            ([first, dict(second, catalog_number=first["catalog_number"])], "Duplicate Gallery catalog_number"),
            ([dict(first, media=["assets/img/gallery/missing.jpg"])], "invalid media reference"),
        )
        for records, message in invalid:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                validate_gallery(records, ROOT)

    def test_compact_news_metrics_preserve_verified_detail_and_scope(self):
        journals = read_json(ROOT, "journals.json")
        editions = {row["id"]: row for row in read_json(ROOT, "conference-editions.json")["records"]}
        items = read_json(ROOT, "news.json")
        papers = {row["id"]: row for row in read_json(ROOT, "publications.json")}
        for language in ("en", "ko"):
            markup = recent_updates(items, journals, language=language, editions=editions, papers=papers)
            self.assertIn("JCR Q1 · IF 6.7 · Top 20.2%</summary>", markup)
            self.assertIn("Current common edition · 2025 JCR Data · 2026 Release", markup)
            self.assertIn("S2Journal IF(%)", markup)
        ref = {"conference_metric": {"edition_id": "iccv-2025", "track_id": "main",
                                      "selection": "highlight-submitted"}}
        row = {"date": "2026-12-01", "category": "Publication", "headline": ["Report ", ref]}
        markup = recent_updates([row], journals, language="en", editions=editions)
        self.assertIn("Acceptance 24.0%</summary>", markup)
        self.assertIn("Selection rate 2.34%", markup)
        self.assertIn("263/11,239", markup)
        self.assertIn("263/2,701", markup)
        ref["conference_metric"] = {"edition_id": "cvpr-2026", "track_id": "findings"}
        self.assertNotIn("news-metric-badge", recent_updates([row], journals, language="en", editions=editions))

    def test_historical_distinction_discloses_only_the_pi_confirmed_rate(self):
        papers = read_json(ROOT, "publications.json")
        by_id = {paper["id"]: paper for paper in papers}
        editions = {row["id"]: row for row in read_json(ROOT, "conference-editions.json")["records"]}
        for paper_id, rate in ((6, "3.6%"), (8, "3.6%"), (23, "3%")):
            with self.subTest(paper_id=paper_id):
                paper = by_id[paper_id]
                listing = publication_list([paper], editions=editions)
                summary, panel = listing.split("</summary>", 1)
                self.assertNotIn(rate, summary)
                detail = panel.split("</details>", 1)[0]
                self.assertIn(f"Selection rate {rate}</p>", detail)
                self.assertIn("PI-confirmed historical evidence", detail)
                self.assertNotRegex(detail, r"Official evidence|[0-9]/[0-9]|Main programme")
        official = dict(by_id[21], historical_distinction_rate=by_id[23]["historical_distinction_rate"])
        listing = publication_list([official], editions=editions)
        self.assertIn("Selection rate 0.78%", listing)
        self.assertIn("90/11,532", listing)
        self.assertNotIn("PI-confirmed historical evidence", listing)
        for language in ("en", "ko"):
            row = next(item for item in read_json(ROOT, "news.json")
                       if item["date"] == "2026-04" and item["category"] == "Award"
                       and {"distinction_paper": 6} in item["headline"])
            news = recent_updates([row], {"journals": []}, language=language, editions=editions, papers=by_id)
            self.assertEqual(news.count("Selection rate 3.6%</p>"), 2)
        by_id[23]["historical_distinction_rate"]["denominator"] = 100
        with self.assertRaisesRegex(ValueError, "Invalid PI-confirmed historical"):
            validate_catalog(papers)

    def test_public_manuscripts_count_by_type_and_preparation_stays_separate(self):
        manuscript = {"id": 101, "type": "Preprint", "venue_short": "Manuscript"}
        preparation = {"manuscripts_in_preparation": 4}
        before = publication_counts([manuscript], preparation)
        self.assertEqual(before, {"conference": 0, "journal": 0, "total": 0, "preprint": 1, "manuscripts": 4})
        self.assertEqual(publication_counts([dict(manuscript, arxiv_url="https://arxiv.org/abs/2601.00001")],
                                            preparation), before)
        for venue in ("Conference", "Journal"):
            accepted = publication_counts([dict(manuscript, type=venue, status="Accepted")], preparation)
            self.assertEqual((accepted["preprint"], accepted[venue.lower()], accepted["total"],
                              accepted["manuscripts"]), (0, 1, 1, 4))

    def test_reviewer_statistics_render_only_on_the_verified_card(self):
        records = read_json(ROOT, "reviewer-awards.json")
        original = reviewer_cards(records)
        self.assertEqual(original.count('class="achievement-card"'), 5)
        self.assertNotIn('class="achievement-rate"', original)
        verified = {**records[0], "verified_statistics": {"display": "Top 2%", "source_url":
                    "https://cvpr.thecvf.com/example", "checked_on": "2026-12-20"}}
        cards = reviewer_cards([verified, *records[1:]]).split("</li>")
        self.assertIn('>Top 2%</a>', cards[0])
        self.assertTrue(all("Top 2%" not in card for card in cards[1:]))

    def test_recent_updates_uses_month_label_and_exact_date_order_in_both_languages(self):
        dates = ["2026-12", "2026-12-03", "2026-12-17", "2026-11-30"]
        entries = [{"date": date, "category": "Publication", "headline": date,
                    "headline_ko": date, "show_day": True} for date in dates]
        rows = [
            ("2026-12-17", "12/2026"), ("2026-12-03", "12/2026"), ("2026-12", "12/2026"),
            ("2026-11-30", "11/2026")]
        for language in ("en", "ko"):
            with self.subTest(language=language):
                markup = recent_updates(entries, {"journals": []}, language=language)
                labels = {"12/2026": "Dec 2026", "11/2026": "Nov 2026"} if language == "en" else {"12/2026": "2026년 12월", "11/2026": "2026년 11월"}
                self.assertEqual(re.findall(r'<time datetime="([^"]+)">([^<]+)</time>', markup),
                                 [(date, labels[label]) for date, label in rows])

    def test_accepted_journal_update_preserves_catalog_and_links(self):
        papers = read_json(ROOT, "publications.json")
        news = read_json(ROOT, "news.json")
        original = json.loads(json.dumps(papers))
        sections = update_catalog(papers, news)
        self.assertEqual(sections[0] + sections[1], original)
        numbers = sorted(int(p["catalog_number"][1:]) for p in sections[0])
        self.assertEqual(numbers, list(range(1, len(sections[0]) + 1)))
        seal = next(p for p in papers if p["id"] == 34)
        self.assertEqual((seal["catalog_number"], seal["type"], seal["status"], seal["accepted_on"]),
                         ("J9", "Journal", "Accepted", "2026-12-17"))
        self.assertEqual(seal["venue_url"], "https://www.sciencedirect.com/science/article/pii/S0925231226034478")
        self.assertEqual(seal["doi"], "10.1016/j.neucom.2026.136049")
        self.assertEqual(seal["publisher_release"], {"stage": "journal_preproof", "available_online": "2026-12-23"})
        self.assertEqual(seal["arxiv_url"], "https://arxiv.org/abs/2604.26883")
        self.assertEqual(seal["project_url"], "https://cmlab-korea.github.io/SEAL/")

    def test_localized_feature_venue_matches_selected_work_rules(self):
        paper = {"id": 1, "title": "A Paper", "venue": "Conference", "year": 2026, "status": "Published"}
        cases = (
            ({"venue_short": "Preprint", "status": "Preprint / Under Review"}, "Preprint"),
            ({"venue_short": "CVPR'26", "distinction": "Highlight", "distinction_percent": "3.6%"},
             "CVPR&#x27;26 · " + distinction_badge("Highlight", "/")),
            ({"venue_short": "ICCV'26", "distinction": "Oral", "distinction_percent": "3%"},
             "ICCV&#x27;26 · " + distinction_badge("Oral", "/")),
            ({"distinction": "Oral"}, "Conference · " + distinction_badge("Oral", "/")),
        )
        for overrides, credit in cases:
            with self.subTest(overrides=overrides):
                card = localized_feature_card({**paper, **overrides})
                self.assertIn(f'<p class="feature-venue" lang="en">{credit}</p>', card)

    def test_catalog_link_integrity(self):
        aliases = read_json(ROOT, "media-migration.json")["legacy_paths"]
        for paper in read_json(ROOT, "publications.json"):
            with self.subTest(paper=paper["catalog_number"]):
                active = [paper[field] for field in ("venue_url", "project_url", "arxiv_url", "arxiv_revision",
                                                     "code_url", "dataset_url") if paper.get(field)]
                additional = [link["url"] for link in paper.get("additional_links", [])]
                unavailable = paper.get("unavailable_urls", [])
                for group in (additional, unavailable):
                    self.assertEqual(len(group), len(set(group)))
                for url in (*active, *additional, *unavailable):
                    parts = urlsplit(url)
                    self.assertIn(parts.scheme, {"http", "https"}, url)
                    self.assertTrue(parts.hostname and not parts.username and not parts.password, url)
                    self.assertNotRegex(url, r"\s|%(?![a-fA-F0-9]{2})")
                    self.assertNotIn(parts.hostname, {"example.com", "example.org", "example.net", "localhost"})
                    self.assertNotIn("//", parts.path, url)

                project = paper.get("project_url")
                evidence = paper.get("release_evidence", {}).get("project_url")
                if (project and evidence and urlsplit(project).netloc.endswith(".github.io")
                        and urlsplit(project).netloc == urlsplit(evidence).netloc):
                    self.assertEqual(project.rstrip("/"), evidence.rstrip("/"))

                arxiv_ids = set()
                for field in ("arxiv_url", "arxiv_revision"):
                    if urlsplit(paper.get(field, "")).hostname == "arxiv.org":
                        match = re.fullmatch(r"/(?:abs|pdf)/(.+?)(?:v[1-9]\d*)?(?:\.pdf)?",
                                             urlsplit(paper[field]).path)
                        self.assertIsNotNone(match, paper[field])
                        arxiv_ids.add(match[1])
                self.assertLessEqual(len(arxiv_ids), 1)

                static_row = publication_list([paper])
                for url in unavailable:
                    self.assertNotIn(f'href="{escape(url, quote=True)}"', static_row)

                for path in resolve_publication_media(paper, ROOT, aliases).values():
                    if path and not urlsplit(path).scheme:
                        self.assertTrue(path.startswith("assets/") and (ROOT / path).is_file(), path)

    def test_public_catalog_routes_and_identifiers(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp)
            for name in (*PAGES, "robots.txt"):
                target = site / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / name, target)
            shutil.copytree(ROOT / "data", site / "data")
            stage(site)
            urls = ET.parse(site / "sitemap.xml").findall("{*}url/{*}loc")
            self.assertEqual(len(urls), len(PAGES))
            self.assertFalse(any("research.html" in url.text for url in urls))
            for name, (_, description) in PAGES.items():
                html = (site / name).read_text()
                self.assertEqual(html.count('rel="canonical"'), 1, name)
                self.assertIn(description, html)
            for paper in read_json(site, "publications.json"):
                self.assertIn(f'id="paper-{paper["id"]}"', (site / "publications.html").read_text())
            for project in read_json(site, "projects.json")["projects"]:
                self.assertIn(f'id="project-{project["id"].lower()}"', (site / "projects.html").read_text())
            self.assertIn("Sitemap:", (site / "robots.txt").read_text())
            self.assertIn("/ko/", (site / "llms.txt").read_text())
            self.assertIn("Research Keywords", (site / "projects.html").read_text())
            projects = (site / "projects.html").read_text()
            anchor = projects.split('id="project-p6"', 1)[1].split("</li>", 1)[0]
            self.assertIn("산업현장 중심 창조산업 인재 양성을 위한 C.R.E.A.T.E. 플랫폼 구축", anchor)
            self.assertIn('<p class="project-topic">창조산업 인재 양성 · AI &amp; XR</p>', anchor)
            self.assertIn("Microdegree Education / 마이크로디그리 교육", anchor)
            p2 = projects.split('id="project-p2"', 1)[1].split("</li>", 1)[0]
            self.assertIn('<p class="project-topic">머신러닝', p2)
            l9 = projects.split('id="project-l9"', 1)[1].split("</li>", 1)[0]
            self.assertNotIn('class="project-program"', l9)
            p4 = projects.split('id="project-p4"', 1)[1].split("</li>", 1)[0]
            self.assertIn("중앙대학교 가상융합대학원", p4)
            self.assertIn("Graduate School of Virtual Convergence", p4)
            self.assertIn('href="https://meta.cau.ac.kr/"', p4)
            self.assertNotIn('class="project-topic"', p4)
            self.assertIn('datetime="2026-12-17"', (site / "index.html").read_text())
            ko_home = (site / "ko/index.html").read_text()
            self.assertNotRegex(ko_home, r"ko-updates|최근 소식|localized-recent-updates")
            self.assertTrue(any(row.get("headline_ko") for row in read_json(site, "news.json")))
            en_home = (site / "index.html").read_text()
            self.assertIn('Prof. Oh will serve as an Area Chair for <a href="https://iccv.thecvf.com/">ICCV 2027</a>.', en_home)
            totals = publication_counts(read_json(site, "publications.json"), read_json(site, "research-output.json"))
            for path in ("index.html", "ko/index.html", "publications.html"):
                html = (site / path).read_text()
                for key, value in re.findall(r'<(?:strong|span) data-stat="([^"]+)">([^<]*)</', html):
                    if key in totals:
                        self.assertEqual(value, str(totals[key]), (path, key))
            self.assertEqual(totals["manuscripts"], 4)
            people = (site / "people.html").read_text()
            achievements = people.split('id="paper-achievements"', 1)[1].split("</article>", 1)[0]
            self.assertEqual(achievements.count('class="achievement-group-label"'), 2)
            self.assertEqual(achievements.count('class="achievement-card"'), 6)
            self.assertNotIn("paper-distinction", achievements)
            self.assertEqual(re.findall(r'<summary class="achievement-rate"[^>]+>([^<]+)</summary>', achievements),
                             ["0.78%", "3%", "4.63%", "3.6%", "3.6%", "2.34%"])
            self.assertEqual(achievements.count("PI-confirmed historical evidence"), 3)
            services = (site / "people.html").read_text().split('<ul class="pi-service-list">', 1)[1]
            self.assertTrue(services.startswith(
                """<li>Area Chair: <a href="https://iccv.thecvf.com/">ICCV'27</a> (upcoming)</li>"""))
            self.assertEqual(anchor.count("formerly RISE"), 1)
            self.assertIn('href="https://cauanchor.cau.ac.kr/about.php?mid=m01_02"', anchor)
            self.assertIn("중앙대학교 앵커사업단", anchor)
            markup = re.search(r'<script type="application/ld\+json">(.*?)</script>',
                               (site / "publications.html").read_text(), flags=re.S)
            graph = json.loads(markup[1])["@graph"]
            self.assertEqual(sum(record["@type"] == "ScholarlyArticle" for record in graph),
                             len(read_json(site, "publications.json")))
            papers = {p["id"]: p for p in read_json(site, "publications.json")}
            for work in (row for row in graph if row["@type"] == "ScholarlyArticle"):
                paper = papers[int(work["@id"].split("#paper-")[1])]
                expected = [name.strip().rstrip("*†‡+").rstrip() for name in
                            re.split(r",\s*(?:and\s+)?|\s+and\s+", paper["authors"]) if name.strip()]
                self.assertEqual([author["name"] for author in work["author"]], expected)
                self.assertEqual(work["creativeWorkStatus"], paper["status"])
                if paper["type"] == "Preprint":
                    self.assertNotIn("isPartOf", work)
                    self.assertNotIn("identifier", work)
            ko = (site / "ko/index.html").read_text()
            initial = [paper for pool in selected_work_pools(papers.values()) for paper in pool[:2]]
            self.assertEqual([int(v) for v in re.findall(r'data-paper-id="(\d+)"', ko)],
                             [paper["id"] for paper in initial])
            grid = ko.split('<div class="feature-grid" id="featured-work">', 1)[1].split("</section>", 1)[0]
            self.assertEqual(grid.count('<article class="feature-card"'), len(initial))
            self.assertNotIn("<ol>", grid)
            for paper in initial:
                self.assertIn(f'data-paper-id="{paper["id"]}"', grid)
            self.assertIn(f'<p class="feature-summary">{initial[0]["summary_ko"]}</p>', grid)
            self.assertIn('<footer class="footer">', ko)
            self.assertIn('href="/people.html#research-network"', ko)
            self.assertNotIn("common-footer", ko)
            self.assertIn('class="footer-korean" aria-current="page" href="/ko/"', ko)
            self.assertIn('href="/join.html#application"', ko)
            self.assertIn('href="/projects.html"', ko)
            self.assertNotIn('href="/collaborate.html"', ko)
            join = (site / "join.html").read_text()
            self.assertIn('id="application"', join)
            self.assertIn('id="graduate-admissions"', join)
            self.assertNotIn("Graduate admissions and research enquiries", join)
            people = (site / "people.html").read_text()
            self.assertIn('id="research-network"', people)
            self.assertIn("창의적 비전 및 멀티미디어 연구실", ko)
            self.assertTrue(set(p["id"] for p in representative_papers(papers.values())) <= papers.keys())
            future = {"id": 99999, "type": "Preprint"}
            self.assertEqual(selected_work_pools([future, *papers.values()])[0][0], future)
