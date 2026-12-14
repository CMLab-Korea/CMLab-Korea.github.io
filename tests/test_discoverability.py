import json
import re
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from stage_discoverability import PAGES, read_json, representative_papers, selected_work_pools, stage


class DiscoverabilityTest(unittest.TestCase):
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
