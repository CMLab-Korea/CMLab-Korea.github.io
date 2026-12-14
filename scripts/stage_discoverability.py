#!/usr/bin/env python3
"""Add public catalog markup and search metadata to the existing Pages artifact."""
import argparse
from html import escape
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://cmlab-korea.github.io"
PAGES = {
    "ko/index.html": ("중앙대학교 오지형 교수 CMLab | 창의적 비전 및 멀티미디어 연구실", "중앙대학교 첨단영상대학원 오지형 교수의 컴퓨터 비전 연구실. 영상 복원·프레임 보간, 3D/4D 비전·가우시안 스플래팅, 생성형 AI 연구와 대학원 진학 및 학부연구생 문의 안내."),
    "index.html": ("Computer Vision & AI at Chung-Ang University | CMLab", "Creative Vision and Multimedia Lab (CMLab), led by Prof. Jihyong Oh (오지형 교수) at Chung-Ang University. Research in computer vision, artificial intelligence, image and video restoration, 3D/4D modeling and generative visual AI."),
    "publications.html": ("Computer Vision Publications | CMLab", "Browse CMLab research papers in image and video restoration, motion, 3D/4D Gaussian Splatting and generative visual AI, with author, venue and public resource links."),
    "projects.html": ("Research Projects & Funding | CMLab", "Explore CMLab’s public research projects, sponsors, computing support and project periods at Chung-Ang University."),
    "people.html": ("Jihyong Oh & Research Team | CMLab", "Meet Prof. Jihyong Oh (오지형), the CMLab graduate researchers and the lab’s academic and industry research network."),
    "join.html": ("Graduate Research & Internship Enquiries | CMLab", "Learn how to contact CMLab about graduate research and undergraduate research opportunities in computer vision at Chung-Ang University."),
    "collaborate.html": ("Academic & Industry Research Partnerships | CMLab", "Explore research collaboration with CMLab in visual restoration, motion, 3D/4D scene modeling and generative visual AI."),
    "life.html": ("Lab Life & Research Events | CMLab", "See CMLab’s public lab events, conference activities and student research life."),
    "teaching.html": ("Computer Vision & AI Teaching | CMLab", "Explore publicly listed courses and teaching activities by Prof. Jihyong Oh at Chung-Ang University."),
}
DEPENDENCIES = {
    "ko/index.html": ["data/publications.json"],
    "index.html": ["data/publications.json", "data/news.json", "data/institutions.json", "data/collaborators.json"],
    "publications.html": ["data/publications.json", "data/publication-archive.json", "data/journals.json"],
    "projects.html": ["data/projects.json"],
    "people.html": ["data/people.json", "data/collaborators.json", "data/institutions.json", "data/publications.json"],
    "life.html": ["data/gallery.json"], "teaching.html": ["data/courses.json"],
}
PUBLICATION_LINKS = {"venue_url": "Publisher", "arxiv_url": "arXiv", "project_url": "Project", "code_url": "Code"}


def read_json(site, name):
    return json.loads((site / "data" / name).read_text())


def href(url):
    return escape(url, quote=True) if url and urlsplit(url).scheme in {"http", "https"} and urlsplit(url).netloc else ""


def selected_work_pools(papers):
    return ([paper for paper in papers if paper["type"] == "Preprint"][:10],
            [paper for paper in papers if paper["type"] != "Preprint"][:10])


def publication_list(papers, localized=False):
    rows = []
    for paper in papers:
        links = []
        for field, label in PUBLICATION_LINKS.items():
            url = paper.get(field)
            if href(url) and url not in paper.get("unavailable_urls", []):
                links.append(f'<a href="{href(url)}">{label}</a>')
        attrs = f' data-paper-id="{int(paper["id"])}"' if localized else ""
        summary = f'<br><span lang="ko">{escape(paper["summary_ko"])}</span>' if localized and paper.get("summary_ko") else ""
        rows.append(
            f'<li id="paper-{int(paper["id"])}"{attrs}><strong>{escape(paper["title"])}</strong>'
            f'<br>{escape(paper.get("authors", ""))}<br>'
            f'{escape(paper.get("venue_short") or paper.get("venue", ""))} · {escape(str(paper["year"]))}'
            + (" · " + " · ".join(links) if links else "") + summary + "</li>"
        )
    return "<ol>" + "\n".join(rows) + "</ol>"


def project_list(registry):
    rows = []
    for project in registry["projects"]:
        institutions = " · ".join(registry["organizations"][key]["name"]
                                  for key in project["organizations"] if key in registry["organizations"])
        topic = f'<br>{escape(project["topic"])}' if project.get("topic") else ""
        keywords = " · ".join(f'{escape(term["en"])} / {escape(term["ko"])}' for term in project.get("research_keywords", []))
        if keywords:
            topic += "<br>Research Keywords: " + keywords
        rows.append(
            f'<li id="project-{escape(project["id"].lower())}"><strong>{escape(project["id"])} · '
            f'{escape(project["title"])}</strong>{topic}<br>{escape(project["start"])}–{escape(project["end"])}'
            f' · {escape(project["support_type"])} · {escape(institutions)}</li>'
        )
    return "<ol>" + "\n".join(rows) + "</ol>"


def metadata_for(name, title, description):
    route = "/" if name == "index.html" else "/" + name.removesuffix("index.html")
    url = ORIGIN + route
    field_values = (
        ("og:type", "website"), ("og:title", title), ("og:description", description),
        ("og:url", url), ("og:site_name", "CMLab"),
        ("og:image", ORIGIN + "/assets/img/cmlab-logo.webp"),
        ("og:image:alt", "Creative Vision and Multimedia Lab logo"),
    )
    tags = [f'<link rel="canonical" href="{url}">']
    tags.extend(f'<meta property="{field}" content="{escape(value, quote=True)}">' for field, value in field_values)
    tags.append('<meta name="twitter:card" content="summary">')
    return url, "\n".join(tags)


def contents(html, title, description, tags):
    html = re.sub(r"<title>.*?</title>", lambda _: f"<title>{escape(title)}</title>", html, count=1, flags=re.S)
    html = re.sub(r'<meta\b(?=[^>]*\bname="description")[^>]*>', "", html, count=1, flags=re.I)
    return html.replace("</head>", f'<meta name="description" content="{escape(description, quote=True)}">\n{tags}\n</head>', 1)


def last_modified(root, dependencies):
    if subprocess.check_output(["git", "-C", str(root), "rev-parse", "--is-shallow-repository"], text=True).strip() == "true":
        return ""
    return subprocess.check_output(["git", "-C", str(root), "log", "-1", "--format=%cs", "--", *dependencies], text=True).strip()


def stage(site, root=ROOT):
    papers = read_json(site, "publications.json")
    projects = read_json(site, "projects.json")
    fallback = {
        "publications.html": ("Publication catalog", publication_list(papers)),
        "projects.html": ("Public project records", project_list(projects)),
    }
    sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for name, (title, description) in PAGES.items():
        page = site / name
        url, tags = metadata_for(name, title, description)
        html = contents(page.read_text(), title, description, tags)
        if name == "ko/index.html":
            initial = [paper for pool in selected_work_pools(papers) for paper in pool[:2]]
            marker = '<div class="feature-grid" id="featured-work"></div>'
            html = html.replace(marker, marker[:-6] + publication_list(initial, localized=True) + '</div>', 1)
        if name in fallback:
            label, listing = fallback[name]
            html = html.replace("</main>", f'<section class="section-wrap" id="catalog-static"><h2>{label}</h2>{listing}</section></main>', 1)
        page.write_text(html)
        entry = ET.SubElement(sitemap, "url")
        ET.SubElement(entry, "loc").text = url
        date = last_modified(root, [name, *DEPENDENCIES.get(name, [])])
        if date:
            ET.SubElement(entry, "lastmod").text = date
    ET.ElementTree(sitemap).write(site / "sitemap.xml", encoding="utf-8", xml_declaration=True)
    robots = site / "robots.txt"
    robots.write_text(robots.read_text().rstrip() + "\n\nSitemap: " + ORIGIN + "/sitemap.xml\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-dir", type=Path, required=True)
    stage(parser.parse_args().site_dir)
