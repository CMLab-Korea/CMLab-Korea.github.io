#!/usr/bin/env python3
"""Add public catalog markup and search metadata to the existing Pages artifact."""
import argparse
from html import escape
import json
from pathlib import Path
import re
import subprocess
import unicodedata
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree as ET

if __package__:
    from .presentation import date_label, date_range
    from .academic_horizon import conference_rate, horizon, statistics
    from .academic_registry import load as academic_registry
    from .validate_journal_metrics import journal_match, select_metric
else:
    from presentation import date_label, date_range
    from academic_horizon import conference_rate, horizon, statistics
    from academic_registry import load as academic_registry
    from validate_journal_metrics import journal_match, select_metric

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
    "ko/index.html": ["data/publications.json", "data/news.json", "data/journals.json"],
    "index.html": ["data/publications.json", "data/news.json", "data/journals.json", "data/institutions.json", "data/collaborators.json"],
    "publications.html": ["data/publications.json", "data/publication-archive.json", "data/journals.json", "data/conferences.json", "data/conference-editions.json"],
    "projects.html": ["data/projects.json"],
    "people.html": ["data/people.json", "data/collaborators.json", "data/institutions.json", "data/publications.json"],
    "life.html": ["data/gallery.json"], "teaching.html": ["data/courses.json"],
}
PUBLICATION_LINKS = {"venue_url": "Publisher", "arxiv_url": "arXiv", "project_url": "Project", "code_url": "Code"}


def read_json(site, name):
    return json.loads((site / "data" / name).read_text())


def href(url):
    return escape(url, quote=True) if url and urlsplit(url).scheme in {"http", "https"} and urlsplit(url).netloc else ""


def representative_papers(papers):
    """Choose a reproducible cross-section of recent Catalog areas for text exports."""
    selected = []
    for pool in selected_work_pools(papers):
        areas = set()
        for paper in pool:
            area = paper.get("area")
            if area in areas:
                continue
            selected.append(paper)
            areas.add(area)
    return selected


def paper_credit(paper):
    venue = paper.get("venue_short") or paper.get("venue", "")
    if paper["type"] in ("Conference", "Journal"):
        tags = [venue, paper["type"]]
    else:
        tags = [venue, str(paper["year"]), paper.get("status")]
    return " · ".join(dict.fromkeys(value for value in tags if value))


def selected_work_pools(papers):
    return ([paper for paper in papers if paper["type"] == "Preprint"][:10],
            [paper for paper in papers if paper["type"] != "Preprint"][:10])


def member_name_key(name):
    return "".join(c for c in unicodedata.normalize("NFKC", name).lower() if c.isalnum())


def member_homepages(people, collaborators):
    """Use the member registry for static bylines and leave ambiguous identities plain."""
    owners = {}
    profiles = {}
    for rank, person in enumerate([*people, *collaborators]):
        names = [person.get("name") or person.get("person"), person.get("author_name"),
                 *person.get("aliases", [])]
        keys = {member_name_key(name) for name in names if name} - {""}
        for key in keys:
            owners.setdefault(key, set()).add(rank)
        url = person.get("url") or ""
        parts = urlsplit(url)
        if (rank < len(people) and parts.scheme == "https" and parts.hostname
                and not (parts.username or parts.password)):
            profiles[rank] = escape(url, quote=True)
    return {key: profiles.get(next(iter(ids)), "") for key, ids in owners.items() if len(ids) == 1}


def people_roster_fallback(html, people):
    """Keep current roster and semester notation available without JavaScript."""
    for group in ("core", "intern"):
        members = sorted((person for person in people if person["group"] == group), key=lambda person: (
            not person["degree"].startswith("Ph.D."), person["semester"],
            person.get("sort_family_ko", ""), person["name"].casefold(),
        ))
        rows = []
        for person in members:
            name = escape(person["name"])
            url = href(person.get("url"))
            label = f'<a href="{url}">{name}</a>' if url else name
            term = escape(person["semester"])
            notation = f"({term})" if group == "intern" else f"[{term}]"
            note = f' · {escape(person["note"])}' if person.get("note") else ""
            rows.append(f'<li id="member-{member_name_key(person["name"])}">{label} · '
                        f'{escape(person["degree"])} {notation}{note}</li>')
        if rows:
            pattern = rf'(<div\b[^>]*\bid="{group}-people"[^>]*></div>)'
            fallback = f'<noscript><ul aria-label="{group.title()} roster">{"".join(rows)}</ul></noscript>'
            html = re.sub(pattern, lambda match: match[1] + fallback, html, count=1)
    alumni = []
    for person in people:
        former = person["group"] == "alumni"
        history = ""
        legacy = person.get("alumni")
        if legacy:
            history = f'M.S. · {legacy["from"]} → {legacy["to"]}'
        else:
            completed = next((program for program in person.get("academic_history", [])
                              if program["degree"] == "M.S. candidate"
                              and program.get("completion_verified") is True), None)
            if completed:
                start, end = completed["admission_semester"], completed.get("end_semester")
                history = "M.S. completed · " + (f"{start} → {end}" if end else f"admitted {start}")
        if former or (person["group"] == "core" and person["degree"].startswith("Ph.D.") and history):
            name = escape(person["name"])
            url = href(person.get("url"))
            label = f'<a href="{url}">{name}</a>' if url else name
            since = legacy["phd_since"] if legacy else person["semester"]
            role = "Former member" if former else f"Ph.D. candidate at CMLab · since {since}"
            detail = f" · {escape(history)}" if history else ""
            anchor = f' id="member-{member_name_key(person["name"])}"' if former else ""
            alumni.append(f"<li{anchor}>{label}{detail} · {escape(role)}</li>")
    if alumni:
        fallback = '<noscript><ul aria-label="Alumni roster">' + "".join(alumni) + "</ul></noscript>"
        html = re.sub(r'(<div\b[^>]*\bid="alumni"[^>]*></div>)',
                      lambda match: match[1] + fallback, html, count=1)
    return html


def linked_member_byline(byline, homepages):
    chunks = re.split(r"(,\s*(?:and\s+)?|\s+and\s+)", byline, flags=re.I)
    for index, value in enumerate(chunks):
        name, marks = re.fullmatch(r"(.*?)([*†‡+]*)", value, re.S).groups()
        url = homepages.get(member_name_key(name)) if index % 2 == 0 else ""
        chunks[index] = (f'<a href="{url}" rel="noopener noreferrer">{escape(name)}</a>{escape(marks)}'
                         if url else escape(value))
    return "".join(chunks)


def publication_list(papers, registry=None, editions=None, homepages=None):
    rows = []
    for paper in papers:
        links = []
        for field, label in PUBLICATION_LINKS.items():
            url = paper.get(field)
            if href(url) and url not in paper.get("unavailable_urls", []):
                links.append(f'<a href="{href(url)}">{label}</a>')
        metric_label = ""
        if registry and paper["type"] == "Journal" and paper["status"] in ("Accepted", "Published"):
            journals = journal_match(paper, registry["journals"])
            metric = select_metric(journals[0], registry["public_edition"]) if len(journals) == 1 else None
            if metric:
                record, category = metric
                metric_label = (f' · {record["data_year"]} JCR Data / {record["release_year"]} Release'
                                f' · IF {record["jif"]:g} · {escape(category["quartile"])}'
                                f' · Top {category["s2_if_percent"]:g}%')
        edition = (editions or {}).get(paper.get("conference_edition_id"))
        if edition and (edition["tracking"] or edition["archive"]):
            links.append(f'<a class="paper-open" href="#edition-{escape(edition["id"])}" '
                         'title="Conference schedule, policies and statistics">'
                         '<svg width="14" height="14" aria-hidden="true"><use href="assets/img/news-icons.svg#conference"/>'
                         '</svg>Conference</a>')
        if edition and paper.get("conference_track_id"):
            evidence = {source["id"]: source["url"] for source in edition["evidence"]}
            for stat in statistics(edition, paper["conference_track_id"]):
                url = href(evidence[stat["evidence"]])
                metric_label += (f' · <a href="{url}">{escape(stat["label"])}</a> · '
                                 f'{stat["numerator"]}/{stat["denominator"]} '
                                 f'({stat["numerator"]/stat["denominator"]:.{1 if stat["id"] == "acceptance" else 2}%}) · '
                                 f'{escape(stat["track"])} · {stat["method"]} · {escape(stat["definition"])}')
        badge = paper_distinction(paper, edition)
        rows.append(
            f'<li id="paper-{int(paper["id"])}"><strong>{escape(paper["title"])}</strong>'
            f'<br>{linked_member_byline(paper.get("authors", ""), homepages or {})}<br>'
            f'{escape(paper_credit(paper))}{metric_label}{badge}'
            + (" · " + " · ".join(links) if links else "") + "</li>"
        )
    return "<ol>" + "\n".join(rows) + "</ol>"


def distinction_badge(label, prefix=""):
    icon = "oral" if label == "Oral" else "award"
    return (f'<span class="paper-distinction" data-distinction="{escape(label.lower())}">'
            f'<svg class="distinction-icon" aria-hidden="true"><use href="{prefix}assets/img/news-icons.svg#{icon}"/>'
            f'</svg>{escape(label)}</span>')


def distinction_evidence(paper, edition):
    label = paper.get("distinction", "")
    selection = next((stat for stat in statistics(edition, paper.get("conference_track_id"))
                      if stat["id"] == label.lower() + "-submitted"), None) if edition else None
    source = next((row for row in edition["evidence"] if row["id"] == selection["evidence"]
                   and row["status"] == "verified"), None) if selection else None
    if source:
        rate = f'{selection["numerator"] / selection["denominator"]:.2%}'
        track = next(row["name"] for row in edition["tracks"] if row["id"] == selection["track"])
        detail = (f'<p>{escape(track)} · Selection rate {rate} '
                  f'({selection["numerator"]:,}/{selection["denominator"]:,}) · {escape(selection["definition"])}</p>'
                  f'<p><a href="{href(source["url"])}">Official evidence</a> · '
                  f'Last verified {date_label(source["checked_on"])}</p>')
        return rate, detail
    historical = paper.get("historical_distinction_rate")
    if historical and historical["evidence"] == "pi_confirmed_historical":
        rate = f'{historical["percent"]:g}%'
        return rate, f'<p>Selection rate {rate}</p><p>PI-confirmed historical evidence</p>'
    return None


def paper_distinction(paper, edition, prefix=""):
    label = paper.get("distinction")
    if not label:
        return ""
    badge = distinction_badge(label, prefix)
    evidence = distinction_evidence(paper, edition)
    if not evidence:
        return badge
    _, detail = evidence
    badge = badge.replace('class="paper-distinction"', 'class="paper-distinction news-distinction"')
    return (f'<details class="news-metric-fallback"><summary>{badge}</summary>'
            f'<section class="journal-metric-popover"><h3>{escape(paper["venue_short"])} · {escape(label)}</h3>'
            f'{detail}</section></details>')


def achievement_meta(paper, edition):
    venue = escape(paper["venue_short"].replace("'", "’"))
    evidence = distinction_evidence(paper, edition)
    if not evidence:
        return f'<span class="achievement-meta">{venue}</span>'
    rate, detail = evidence
    name = escape(paper["short"], quote=True)
    return (f'<div class="achievement-meta"><span>{venue}</span>'
            f'<details class="achievement-evidence"><summary class="achievement-rate" '
            f'aria-label="{name}: {rate} selection rate. View evidence">{rate}</summary>'
            f'<section class="journal-metric-popover"><h3>{name} · {venue}</h3>{detail}</section>'
            '</details></div>')


def reviewer_cards(records):
    cards = []
    for record in records:
        label = f'{escape(record["conference"])} {record["year"]}'
        rate = ""
        evidence = record.get("verified_statistics")
        if evidence:
            display = escape(evidence["display"])
            source = href(evidence["source_url"])
            date = date_label(evidence["checked_on"])
            rate = (f'<a class="achievement-rate" href="{source}" '
                    f'aria-label="{label}: {display}. Official source, verified {escape(date)}">{display}</a>')
        cards.append(f'<li class="achievement-card"><a href="{href(record["award_url"])}">'
                     '<svg class="distinction-icon" aria-hidden="true"><use href="assets/img/news-icons.svg#award"/>'
                     f'</svg>{label}</a>{rate}</li>')
    return '<ul class="achievement-grid reviewer-achievements">' + "".join(cards) + '</ul>'


def localized_feature_card(paper):
    paper_id = int(paper["id"])
    title = escape(paper["title"])
    name = escape(paper.get("short") or paper["title"])
    fields = ("project_url", "venue_url", "arxiv_url")
    urls = {field: href(paper.get(field)) for field in fields
            if paper.get(field) not in paper.get("unavailable_urls", [])}
    project = urls.get("project_url")
    publication = urls.get("venue_url") or urls.get("arxiv_url")
    external = project or publication
    primary = external or f"/publications.html#paper-{paper_id}"
    external_attrs = ' target="_blank" rel="noopener noreferrer"'
    image = paper.get("teaser") or ""
    image_url = "/" + quote(image) if image.startswith("assets/") else href(image)
    poster = (f'<img class="feature-poster" src="{image_url}" alt="{escape(paper.get("teaser_alt") or "")}" loading="lazy">'
              if image_url else "")
    venue = escape(paper.get("venue_short") or paper["venue"])
    distinction = paper.get("distinction")
    if distinction:
        venue += " · " + distinction_badge(distinction, "/")
    summary = paper.get("summary_ko")
    description = f'<p class="feature-summary">{escape(summary)}</p>' if summary else ""
    links = "".join(f'<a class="small-link" href="{url}">{label} ↗</a>'
                    for url, label in ((publication, "공식 논문"), (project, "프로젝트")) if url)
    link_area = f'<div class="feature-links">{links}</div>' if links else ""
    return (
        f'<article class="feature-card" data-paper-id="{paper_id}">'
        f'<div class="feature-media"><span class="feature-poster feature-placeholder" aria-hidden="true">{name}</span>{poster}</div>'
        f'<h3 class="feature-name" lang="en"><a class="feature-main-link" href="{primary}"'
        f'{external_attrs if external else ""}>{name}</a></h3>'
        f'<p class="feature-venue" lang="en">{venue}</p>'
        f'<p class="feature-title" lang="en">{title}</p>{description}{link_area}</article>'
    )


def news_metric_key(part):
    if ref := part.get("conference_metric"):
        return f'c:{ref["edition_id"]}:{ref["track_id"]}:{ref.get("selection", "")}'
    if "distinction_paper" in part:
        return f'd:{part["distinction_paper"]}'
    return "j:" + part["journal_metric"]


def news_metric_markup(part, registry, journal_edition, editions, papers=None):
    if "distinction_paper" in part:
        paper = (papers or {}).get(part["distinction_paper"])
        if not paper or paper.get("distinction") not in ("Oral", "Highlight"):
            raise ValueError(f'Invalid News distinction paper: {part["distinction_paper"]}')
        return paper_distinction(paper, editions.get(paper.get("conference_edition_id")), "/")
    tier = ""
    selection = None
    if ref := part.get("conference_metric"):
        rate = conference_rate(editions, ref)
        if not rate:
            return ""
        edition = editions[ref["edition_id"]]
        stats = [stat for stat in edition["statistics"] if stat["track"] == ref["track_id"]]
        evidence = {source["id"]: source for source in edition["evidence"]}
        label = f'Acceptance {rate["numerator"] / rate["denominator"]:.1%}'
        selection = next((stat for stat in stats if stat["id"] == ref.get("selection")), None)

        details = [f'<h3>{escape(edition["id"].upper().replace("-", " "))} · {escape(ref["track_id"])}</h3>',
                   '<p>Track-specific results and their denominators</p><ul>']
        for stat in stats:
            source = evidence[stat["evidence"]]
            precision = 1 if stat["id"] == "acceptance" else 2
            details.append(f'<li><strong>{escape(stat["label"])}</strong> · '
                           f'{stat["numerator"]:,}/{stat["denominator"]:,} '
                           f'({stat["numerator"] / stat["denominator"]:.{precision}%})'
                           f'<span>{escape(stat["definition"])} · {escape(stat["method"])}</span>'
                           f'<a href="{href(source["url"])}">Official source</a> · checked {date_label(source["checked_on"])}</li>')
        details.append("</ul>")
    else:
        journal = registry.get(part["journal_metric"])
        metric = journal and select_metric(journal, journal_edition)
        if not metric:
            return ""
        record, category = metric
        label = f'JCR {category["quartile"]} · IF {record["jif"]:g} · Top {category["s2_if_percent"]:g}%'
        color = next((level for level in (1, 5, 10) if category["s2_if_percent"] <= level), None)
        tier = f' data-tier="{color}"' if color else ""
        details = [f'<h3>{escape(journal["official_name"])}</h3>',
                   f'<p class="journal-metric-edition">Current common edition · {record["data_year"]} JCR Data · '
                   f'{record["release_year"]} Release</p><p>Impact Factor · {record["jif"]:g}</p>',
                   '<h4>JCR Subject Categories</h4><ul>']
        for subject in record["categories"]:
            best = " · Best-ranked category" if subject is category else ""
            details.append(f'<li><strong>{escape(subject["name"])}</strong>'
                           f'<span>{subject["quartile"]} · Top {subject["s2_if_percent"]:g}%{best}</span></li>')
        details.extend(['</ul><p class="journal-metric-note">Top % uses the verified S2Journal IF(%) value directly. '
                        'The badge selects the category with the lowest verified S2Journal IF(%).</p>',
                        f'<p class="journal-metric-note"><a href="{href(record["source_url"])}">'
                        f'{escape(record["source"])}</a> · Last verified {date_label(record["last_verified"])}</p>'])
    selection_markup = ""
    if selection:
        source = evidence[selection["evidence"]]
        if source.get("status") == "verified":
            distinction = selection["label"].removesuffix(" selection")
            badge = distinction_badge(distinction, "/").replace(
                'class="paper-distinction"', 'class="paper-distinction news-distinction"')
            selection_markup = (f'<details class="news-metric-fallback"><summary>{badge}</summary>'
                                f'<section class="journal-metric-popover"><h3>{escape(edition["id"].upper())} · '
                                f'{escape(ref["track_id"])} · {escape(distinction)}</h3>'
                                f'<p>Selection rate {selection["numerator"]/selection["denominator"]:.2%} · '
                                f'{selection["numerator"]:,}/{selection["denominator"]:,} · '
                                f'{escape(selection["definition"])}</p><p><a href="{href(source["url"])}">'
                                f'Official evidence</a> · Last verified {date_label(source["checked_on"])}</p></section></details>')
    return ('<details class="news-metric-fallback"><summary class="journal-metric-badge news-metric-badge"'
            f'{tier}>{escape(label)}</summary><section class="journal-metric-popover">'
            + "".join(details) + '</section></details>' + selection_markup)


def news_metric_templates(items, journals, editions, papers):
    registry = {journal["journal_id"]: journal for journal in journals["journals"]}
    templates = {}
    for item in items:
        headline = item.get("headline")
        for part in headline if isinstance(headline, list) else ():
            if isinstance(part, dict) and any(key in part for key in ("journal_metric", "conference_metric", "distinction_paper")):
                key = news_metric_key(part)
                if key not in templates:
                    markup = news_metric_markup(part, registry, journals["public_edition"], editions, papers)
                    if markup:
                        templates[key] = f'<template data-news-metric="{escape(key, quote=True)}">{markup}</template>'
    return "".join(templates.values())


def recent_updates(items, journals, *, language, editions=None, papers=None):
    field = "headline_ko" if language == "ko" else "headline"
    registry = {journal["journal_id"]: journal for journal in journals["journals"]}
    rows = []
    entries = sorted(items, key=lambda entry: entry["date"], reverse=True)
    for entry in (entry for entry in entries if entry.get(field)):
        parts = entry[field] if isinstance(entry[field], list) else [entry[field]]
        headline = []
        for part in parts:
            if isinstance(part, str):
                headline.append(escape(part))
            elif any(key in part for key in ("conference_metric", "journal_metric", "distinction_paper")):
                headline.append(news_metric_markup(part, registry, journals.get("public_edition"), editions or {}, papers))
            else:
                label = distinction_badge(part["distinction"], "/" if language == "ko" else "") if part.get("distinction") else escape(part["text"])
                link = href(part.get("url"))
                headline.append(f'<a href="{link}">{label}</a>' if link else label if part.get("distinction") else f'<strong>{label}</strong>')
        date = escape(entry["date"])
        category = escape("논문" if language == "ko" and entry["category"] == "Publication" else entry["category"])
        display_date = date_label(entry["date"], language=language, month_only=True)
        rows.append(f'<li class="news-item"><time datetime="{date}">{display_date}</time>'
                    f'<span class="news-category">{category}</span>'
                    f'<div class="news-headline">{"".join(headline)}</div></li>')
        if len(rows) == 10:
            break
    return '<ul class="news-year-list">' + "".join(rows) + '</ul>' if rows else ""


def shared_footer(site):
    home = (site / "index.html").read_text()
    footer = home[home.index('<footer class="footer">'):home.index("</footer>") + len("</footer>")]
    footer = footer.replace('class="footer-korean"', 'class="footer-korean" aria-current="page"')
    return re.sub(r'((?:href|src)=")(?!(?:/|#|[a-z]+:))', r'\1/', footer)


def additional_outputs(html, records, homepages=None):
    groups = {}
    for record in records:
        identifier = escape(record["id"])
        anchor = f' id="{escape(record["anchor"], quote=True)}"' if record.get("anchor") else ""
        date = record.get("date")
        detail = (f'<time class="archive-date" datetime="{escape(date, quote=True)}">{date_label(date)}</time>'
                  if date else "")
        if record.get("title"):
            detail += (f'<h4 class="archive-paper-title">{escape(record["title"])}</h4>'
                       f'<p>{linked_member_byline(record["authors"], homepages or {})}</p><p class="archive-venue">{escape(record["venue"])}</p>')
        else:
            detail += f'<p>{escape(record["text"])}</p>'
        detail += "".join(f'<a class="archive-link" href="{href(link["url"])}">{escape(link["label"])}</a>'
                          for link in record.get("links", []) if href(link["url"]))
        groups.setdefault(identifier[0], []).append(
            f'<li class="archive-record"{anchor}><span class="record-number record-{identifier[0].lower()}">'
            f'{identifier}</span><div>{detail}</div></li>')
    for key, rows in groups.items():
        opening = f'<ul class="archive-records" data-records="{key}">'
        html = html.replace(opening + '</ul>', opening + "".join(rows) + '</ul>', 1)
    return html.replace('aria-labelledby="archive-heading" hidden', 'aria-labelledby="archive-heading"', 1) if groups else html


def project_list(registry):
    def heading_key(value):
        return "".join(c for c in unicodedata.normalize("NFKC", value).lower() if c.isalnum())

    roles = {"L": "PI / Research Lead", "U": "Unit Lead", "P": "Participating Researcher"}
    rows = []
    for project in registry["projects"]:
        institutions = " · ".join(registry["organizations"][key]["name"]
                                  for key in project["organizations"] if key in registry["organizations"])
        title = project["title"]
        seen = {heading_key(title)}
        headings = []
        for value in (project.get("topic"), project.get("lectures")):
            if value and heading_key(value) not in seen:
                headings.append(f'<p class="project-topic">{escape(value)}</p>')
                seen.add(heading_key(value))
        # Match the browser rule for a repeated title with a year or campus qualifier.
        unqualified = re.sub(r"^\d{4}년(?:도)?\s+", "", title)
        seen.add(heading_key(re.sub(r"\s+\([^()]+\)$", "", unqualified)))
        programs = []
        for program in project.get("programs", []):
            if heading_key(program) not in seen:
                programs.append(escape(program))
                seen.add(heading_key(program))
        if programs:
            headings.append(f'<p class="project-program">{" · ".join(programs)}</p>')
        topic = ""
        if program_url := href(project.get("url")):
            topic += f'<br><a href="{program_url}">Program</a>'
        keywords = " · ".join(f'{escape(term["en"])} / {escape(term["ko"])}' for term in project.get("research_keywords", []))
        if keywords:
            topic += "<br>Research Keywords: " + keywords
        rows.append(
            f'<li id="project-{escape(project["id"].lower())}"><p class="project-meta">'
            f'{escape(project["id"])} · {escape(roles[project["role"]])} · '
            f'{escape(date_range(project["start"], project["end"]))}</p>'
            f'<div class="project-headings"><h3 class="project-title" lang="ko">{escape(title)}</h3>'
            f'{"".join(headings)}</div>{escape(project["support_type"])} · {escape(institutions)}{topic}</li>'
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


def semantic_markup(url, title, description, name, papers):
    home = ORIGIN + "/"
    laboratory, university, person, website = (home + "#" + key for key in ("cmlab", "cau", "jihyong-oh", "website"))
    graph = [
        {"@type": "Organization", "@id": laboratory, "name": "Creative Vision and Multimedia Lab",
         "alternateName": ["CMLab", "창의적 비전 및 멀티미디어 연구실"], "url": home, "parentOrganization": {"@id": university},
         "sameAs": ["https://github.com/CMLab-Korea"]},
        {"@type": "EducationalOrganization", "@id": university, "name": "Chung-Ang University",
         "alternateName": "중앙대학교"},
        {"@type": "Person", "@id": person, "name": "Jihyong Oh", "alternateName": "오지형",
         "jobTitle": "Assistant Professor", "url": home + "people.html#principal-investigator",
         "affiliation": [{"@id": university}, {"@id": laboratory}],
         "sameAs": ["https://scholar.google.com/citations?user=D5yPXMsAAAAJ",
                    "https://www.linkedin.com/in/jihyong-oh-ba0414148/"]},
        {"@type": "WebSite", "@id": website, "name": "CMLab", "url": home, "publisher": {"@id": laboratory}},
        {"@type": "CollectionPage" if name == "publications.html" else "WebPage", "@id": url + "#page",
         "url": url, "name": title, "description": description, "isPartOf": {"@id": website},
         "inLanguage": "ko" if name.startswith("ko/") else "en",
         "about": {"@id": person if name == "people.html" else laboratory}},
    ]
    if name == "publications.html":
        for paper in papers:
            work = {"@type": "ScholarlyArticle", "@id": f'{url}#paper-{paper["id"]}',
                    "headline": paper["title"], "mainEntityOfPage": {"@id": url + "#page"}}
            authors = re.split(r",\s*(?:and\s+)?|\s+and\s+", paper.get("authors", ""), flags=re.I)
            work["author"] = [{"@type": "Person", "name": author.strip().rstrip("*†‡+").rstrip()}
                              for author in authors if author.strip()]
            work["creativeWorkStatus"] = paper["status"]
            if paper["type"] != "Preprint" and paper.get("venue"):
                work["isPartOf"] = {"@type": "CreativeWork", "name": paper["venue"]}
            references = list(dict.fromkeys(paper[key] for key in ("arxiv_url", "venue_url")
                if href(paper.get(key)) and paper[key] not in paper.get("unavailable_urls", [])))
            doi = re.search(r"https://doi\.org/(10\.\d{4,9}/[^\s)]+)",
                            " ".join([paper.get("venue_url") or "", paper.get("source_venue") or ""]))
            if paper.get("doi") or (paper.get("status") == "Published" and doi):
                work["identifier"] = {"@type": "PropertyValue", "propertyID": "DOI",
                                      "value": paper.get("doi") or doi[1].rstrip(".,")}
            if references:
                work["sameAs"] = references
            graph.append(work)
    payload = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)
    return '<script type="application/ld+json">' + payload.replace("<", "\\u003c") + '</script>'


def stage_lab_profile(site, papers):
    home = ORIGIN + "/"
    paths = ["# CMLab", "> Computer vision and multimedia AI at Chung-Ang University. PI: Prof. Jihyong Oh (오지형).", "", "## Official pages"]
    for label, route in (("Research directions", "#what-we-explore"), ("Publication Catalog", "publications.html"),
                         ("Projects", "projects.html"), ("PI and research network", "people.html"),
                         ("Application instructions", "join.html"), ("Research partnerships", "collaborate.html"),
                         ("한국어 연구실 소개", "ko/")):
        paths.append(f"- [{label}]({home + route})")
    paths.extend(["", "## Selected public papers"])
    for paper in representative_papers(papers):
        paths.append(f'- [{paper["title"]}]({home}publications.html#paper-{paper["id"]})')
    (site / "llms.txt").write_text("\n".join(paths) + "\n")


def contents(html, title, description, tags):
    html = re.sub(r"<title>.*?</title>", lambda _: f"<title>{escape(title)}</title>", html, count=1, flags=re.S)
    html = re.sub(r'<meta\b(?=[^>]*\bname="description")[^>]*>', "", html, count=1, flags=re.I)
    return html.replace("</head>", f'<meta name="description" content="{escape(description, quote=True)}">\n{tags}\n</head>', 1)


def last_modified(root, dependencies):
    if subprocess.check_output(["git", "-C", str(root), "rev-parse", "--is-shallow-repository"], text=True).strip() == "true":
        return ""
    return subprocess.check_output(["git", "-C", str(root), "log", "-1", "--format=%cs", "--", *dependencies], text=True).strip()


def publication_counts(papers, research_output):
    conferences = sum(p["type"] == "Conference" for p in papers)
    journals = sum(p["type"] == "Journal" for p in papers)
    return {"conference": conferences, "journal": journals, "total": conferences + journals,
            "preprint": sum(p["type"] == "Preprint" for p in papers),
            "manuscripts": research_output["manuscripts_in_preparation"]}


def stage(site, root=ROOT):
    papers = read_json(site, "publications.json")
    by_id = {paper["id"]: paper for paper in papers}
    projects = read_json(site, "projects.json")
    news = read_json(site, "news.json")
    journals = read_json(site, "journals.json")
    data = site / "data"
    venues = academic_registry(data, papers) if any(
        (data / name).exists() for name in ("conferences.json", "conference-editions.json")
    ) else ({}, {})
    counts = publication_counts(papers, read_json(site, "research-output.json"))
    people = read_json(site, "people.json") if (data / "people.json").is_file() else []
    collaborators = read_json(site, "collaborators.json") if (data / "collaborators.json").is_file() else []
    homepages = member_homepages(people, collaborators)
    fallback = {
        "publications.html": ("Publication catalog", publication_list(papers, journals, venues[1], homepages)),
        "projects.html": ("Public project records", project_list(projects)),
    }
    sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for name, (title, description) in PAGES.items():
        page = site / name
        url, tags = metadata_for(name, title, description)
        html = contents(page.read_text(), title, description, tags + "\n" + semantic_markup(url, title, description, name, papers))
        if name in {"index.html", "ko/index.html", "publications.html"}:
            html = re.sub(r'(<(?:strong|span) data-stat="([a-z_]+)">)[^<]*(</(?:strong|span)>)',
                          lambda match: f"{match[1]}{counts[match[2]]}{match[3]}"
                          if match[2] in counts else match[0], html)
        if name == "ko/index.html":
            initial = [paper for pool in selected_work_pools(papers) for paper in pool[:2]]
            marker = '<div class="feature-grid" id="featured-work"></div>'
            html = html.replace(marker, marker[:-6] + '\n'.join(map(localized_feature_card, initial)) + '</div>', 1)
            html = html.replace('<!-- common-footer -->', shared_footer(site), 1)
        if name == "index.html":
            placeholder = '<p class="muted">Loading research news…</p>'
            updates = recent_updates(news, journals, language="en", editions=venues[1], papers=by_id)
            html = html.replace(placeholder, updates or placeholder, 1)
            html = html.replace("</main>", news_metric_templates(news, journals, venues[1], by_id) + "</main>", 1)
        if name == "life.html" and (data / "gallery.json").is_file():
            rows = []
            for event in read_json(site, "gallery.json"):
                date = event["date"]
                label = date_range(date, event.get("end_date") or date)
                rows.append(f'<li><h3>{escape(event["title"])}</h3>'
                            f'<p><time datetime="{escape(date, quote=True)}">{label}</time>'
                            f' · {escape(event["location"])}</p></li>')
            html = html.replace('<div id="gallery-events"></div>',
                                '<div id="gallery-events"></div><noscript><ul>' +
                                "".join(rows) + '</ul></noscript>', 1)
        if name == "people.html":
            html = people_roster_fallback(html, people)
            def selected_achievement(match):
                paper = by_id.get(int(match[1]))
                return achievement_meta(paper, venues[1].get(paper.get("conference_edition_id"))) if paper else ""
            html = re.sub(r'<span data-achievement-paper="(\d+)"></span>', selected_achievement, html)
            if (data / "reviewer-awards.json").is_file():
                html = html.replace("<!-- reviewer-achievement-cards -->",
                                    reviewer_cards(read_json(site, "reviewer-awards.json")))
        if name == "publications.html":
            html = html.replace('<!-- academic-horizon -->', horizon(*venues, papers), 1)
            if (data / 'publication-archive.json').is_file():
                html = additional_outputs(html, read_json(site, 'publication-archive.json'), homepages)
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
    stage_lab_profile(site, papers)
    robots = site / "robots.txt"
    robots.write_text(robots.read_text().rstrip() + "\n\nSitemap: " + ORIGIN + "/sitemap.xml\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-dir", type=Path, required=True)
    site = parser.parse_args().site_dir
    stage(site)
    from index_site_media import check_active_site_links
    check_active_site_links(site)
