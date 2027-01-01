#!/usr/bin/env python3
"""Find public release candidates without changing acceptance."""
import argparse
import base64
from collections import Counter, defaultdict
from datetime import date
import hashlib
import html
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen
import xml.etree.ElementTree as ET

from sync_publications import ROOT, load, public_url, save
from validate_journal_metrics import journal_match, publisher_doi, serial

ORG = "CMLab-Korea"
PAGES = "https://cmlab-korea.github.io/"
GITHUB = "https://api.github.com/"
ARXIV = "https://export.arxiv.org/api/query"
ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV_ID = re.compile(r"\d{4}\.\d{4,5}(?:v[1-9]\d*)?")
URL = re.compile(r'https://[^\s<>"\x27\x60]+')
IMPLEMENTATION = re.compile(r"official (?:[\w-]+ ){0,3}implementation|(?:train|inference)\.py", re.I)
PLACEHOLDER = re.compile(
    r"(?:implementation|code)\s+(?:is\s+coming|will\s+be\s+released|coming\s+soon)"
    r"|code and preprint:\s*\**\s*coming soon", re.I,
)
EXTERNAL_FIELDS = {"Hugging Face Paper", "Checkpoint"}
PUBLIC_HOSTS = {"arxiv.org", "doi.org", "huggingface.co", "github.com", "cmlab-korea.github.io"}


def normalize(value):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value).casefold()))


def plain(value):
    value = re.sub(r"<(?:sup|script|style)\b[^>]*>.*?</(?:sup|script|style)>", " ", value, flags=re.I | re.S)
    value = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', value)
    return html.unescape(re.sub(r"<[^>]+>", " ", value))


def authors(paper):
    return [normalize(name) for name in re.split(r",\s*(?:and\s+)?|\s+and\s+", paper.get("authors", "")) if normalize(name)]


def exact(paper, title, names):
    return (normalize(paper["title"]) == normalize(title)
            and len(authors(paper)) >= 2
            and authors(paper) == [normalize(name) for name in names if name])


def identity(paper, content):
    source = " " + normalize(plain(content)) + " "
    return (len(authors(paper)) >= 2 and f' {normalize(paper["title"])} ' in source
            and all(f" {name} " in source for name in authors(paper)))


def arxiv_id(url):
    match = re.fullmatch(r"https?://(?:www\.)?arxiv\.org/(?:abs|pdf)/(" + ARXIV_ID.pattern + r")(?:\.pdf)?/?", url or "")
    return match[1] if match else None


def safe_url(url):
    parts = urlsplit(url)
    path = parts.path
    pages_host = re.fullmatch(r"[a-z0-9-]+\.github\.io", parts.netloc)
    if parts.scheme != "https" or (parts.netloc not in PUBLIC_HOSTS and not pages_host) or parts.query or parts.fragment:
        return False
    if parts.netloc == "arxiv.org":
        return arxiv_id(url) is not None
    if parts.netloc == "doi.org":
        return re.fullmatch(r"/10\.\d{4,9}/[a-zA-Z0-9._;()/:+-]+", path) is not None
    if parts.netloc == "huggingface.co":
        return bool(re.fullmatch(r"/(?:papers/" + ARXIV_ID.pattern + r"|(?:datasets/)?[\w.-]+/[\w.-]+)/?", path))
    if parts.netloc == "github.com":
        return bool(re.fullmatch(r"/CMLab-Korea/[\w.-]+/?", path)
                    or re.fullmatch(r"/[\w.-]+/[\w.-]+/blob/[\w.-]+/[\w.-]+\.html", path))
    return bool(re.fullmatch(r"/[\w.-]+/?", path)) and not path.startswith("/.")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Sources:
    def __init__(self):
        self.cache = {}
        self.link_status = {}
        self.errors = set()
        self.metrics = defaultdict(Counter)
        self.http_diagnostics = {}
        self.code_audit = {}
        self.arxiv_at = 0
        self.no_redirect = build_opener(NoRedirect())

    def get(self, url, provider):
        if url in self.cache:
            return self.cache[url]
        self.metrics[provider]["lookups"] += 1
        headers = {"User-Agent": "CMLab-Publication-Discovery/1.0 (https://cmlab-korea.github.io/)"}
        if url.startswith(GITHUB):
            headers["Accept"] = "application/vnd.github+json"
            if token := os.getenv("GH_TOKEN"):
                headers["Authorization"] = f"Bearer {token}"
        for attempt in range(2):
            if provider == "arXiv":
                time.sleep(max(0, self.arxiv_at + 3 - time.monotonic()))
                self.arxiv_at = time.monotonic()
            self.metrics[provider]["requests"] += 1
            try:
                open_url = self.no_redirect.open if url.startswith(GITHUB) or provider in {"GitHub Pages", "Publisher", "Proceedings", "DOI resolver"} else urlopen
                with open_url(Request(url, headers=headers), timeout=15) as response:
                    content = response.read(2_000_001)
                self.link_status[url] = (200, None)
                if len(content) > 2_000_000:
                    raise ValueError("response too large")
                self.cache[url] = content.decode("utf-8")
                self.metrics[provider]["responses"] += 1
                return self.cache[url]
            except HTTPError as error:
                self.link_status[url] = (error.code, error.headers.get("Location"))
                self.metrics[provider][f"http_{error.code}"] += 1
                if provider == "arXiv":
                    self.http_diagnostics[provider] = {
                        "status": error.code,
                        "content_type": error.headers.get_content_type(),
                        "retry_after_present": bool(error.headers.get("Retry-After")),
                    }
                if error.code in {301, 302, 303, 307, 308, 404, 410} or (provider == "Hugging Face" and error.code == 401):
                    break
                if attempt or error.code not in {429, 500, 502, 503, 504}:
                    self.errors.add(f"{provider}: HTTP {error.code}")
                    break
                retry = error.headers.get("Retry-After", "")
                if retry.isdigit() and int(retry) > 20:
                    self.errors.add(f"{provider}: retry deferred")
                    break
                time.sleep(int(retry) if retry.isdigit() else 3)
            except (OSError, URLError) as error:
                if not attempt and not any(word in str(error).casefold() for word in ("forbidden", "403")):
                    time.sleep(3)
                    continue
                self.errors.add(f"{provider}: unavailable")
                break
            except ValueError:
                self.errors.add(f"{provider}: invalid response")
                break
        self.metrics[provider]["unavailable"] += 1
        self.cache[url] = None
        return None

    def json(self, url, provider):
        body = self.get(url, provider)
        try:
            return json.loads(body) if body else None
        except ValueError:
            self.errors.add(f"{provider}: invalid JSON")
            return None


def candidate(paper, field, url, evidence, reason, review=False):
    if not safe_url(url) or not safe_url(evidence):
        return None
    return {"id": paper["id"], "field": field, "url": url, "evidence": evidence,
            "decision": "Review Required" if review else "Verified", "reason": reason}


def arxiv_projects(paper, entry, release_url, sources):
    """Resolve only paper-level links declared by the matching arXiv record."""
    fields = [entry.findtext("{http://arxiv.org/schemas/atom}comment", ""),
              entry.findtext(ATOM + "summary", "")]
    links = set(URL.findall(" ".join(fields)))
    links.update(link.get("href", "") for link in entry.findall(ATOM + "link"))
    aid = arxiv_id(release_url).split("v")[0]
    for link in sorted(links):
        link = link.rstrip(").,;")
        if not safe_url(link) or not urlsplit(link).netloc.endswith(".github.io"):
            continue
        page = sources.get(link, "GitHub Pages")
        if not page:
            yield candidate(paper, "project_url", link, release_url, "arXiv-linked page could not be verified", True)
            continue
        content = " " + normalize(plain(page)) + " "
        subtitle = paper["title"].partition(": ")[2]
        backlinked = any(
            match and match.split("v")[0] == aid
            for url in URL.findall(page) if (match := arxiv_id(url.rstrip(").,;")))
        )
        verified = backlinked and (identity(paper, page) or (
            subtitle and f" {normalize(subtitle)} " in content
            and all(f" {name} " in content for name in authors(paper))
        ))
        yield candidate(paper, "project_url", link, release_url, "arXiv declaration and project identity", not verified)



def arxiv_entries(query, sources, limit=30, *, newest=False):
    params = {"search_query": query, "max_results": limit}
    if newest:
        params.update(sortBy="submittedDate", sortOrder="descending")
    if "arXiv: HTTP 403" in sources.errors:
        return []
    body = sources.get(ARXIV + "?" + urlencode(params), "arXiv")
    if not body:
        return []
    try:
        root = ET.fromstring(body)
        if root.tag != ATOM + "feed":
            raise ET.ParseError("not an Atom feed")
        entries = root.findall(ATOM + "entry")
        if any(entry.findtext(ATOM + "title", "").strip().casefold() == "error" for entry in entries):
            sources.errors.add("arXiv: API error feed")
            return []
        if hasattr(sources, "metrics"):
            sources.metrics["arXiv"]["parsed_feeds"] += 1
        return entries
    except ET.ParseError:
        sources.errors.add("arXiv: invalid Atom feed")
        return []


def from_arxiv(papers, sources):
    metrics = sources.metrics["arXiv"] if hasattr(sources, "metrics") else Counter()
    metrics["targeted_papers"] += len(papers)
    for offset in range(0, len(papers), 4):
        if "arXiv: HTTP 403" in sources.errors:
            return
        batch = papers[offset:offset + 4]
        query = " OR ".join(
            'id:' + aid.split("v")[0] if (aid := arxiv_id(paper.get("arxiv_url")))
            else 'ti:"' + " ".join(normalize(paper["title"]).split()[:5]) + '"' for paper in batch
        )
        metrics["attempted_papers"] += len(batch)
        parsed_before = metrics["parsed_feeds"]
        entries = arxiv_entries(query, sources)
        if metrics["parsed_feeds"] > parsed_before:
            metrics["searched_papers"] += len(batch)
        for entry in entries:
            url = entry.findtext(ATOM + "id", "").replace("http://", "https://")
            aid = arxiv_id(url)
            if not aid:
                continue
            title = entry.findtext(ATOM + "title", "")
            names = [author.findtext(ATOM + "name") for author in entry.findall(ATOM + "author")]
            for paper in batch:
                current = arxiv_id(paper.get("arxiv_url"))
                if normalize(paper["title"]) != normalize(title) and (not current or current.split("v")[0] != aid.split("v")[0]):
                    continue
                verified = exact(paper, title, names) and (not current or current.split("v")[0] == aid.split("v")[0])
                if not current or not verified:
                    yield candidate(paper, "arxiv_url", url, url, "arXiv title and author comparison", not verified)
                if verified:
                    if hasattr(sources, "metrics"):
                        sources.metrics["arXiv"]["matched_records"] += 1
                    yield candidate(paper, "arxiv_revision", url, url, "Official arXiv revision")
                    yield from arxiv_projects(paper, entry, url, sources)
                    hf = "https://huggingface.co/papers/" + aid.split("v")[0]
                    info = sources.json(hf.replace("/papers/", "/api/papers/"), "Hugging Face")
                    if isinstance(info, dict) and info.get("id") == aid.split("v")[0]:
                        yield candidate(paper, "Hugging Face Paper", hf, url, "Hugging Face paper with matching arXiv ID")


def new_arxiv_review(papers, people, sources):
    """Report strong affiliation-backed leads. Never create a Catalog row."""
    member_names = {normalize(person.get("author_name") or person.get("name", "")) for person in people}
    member_names.discard("")
    known_titles = {normalize(paper["title"]) for paper in papers}
    seen = {aid.split("v")[0] for paper in papers if (aid := arxiv_id(paper.get("arxiv_url")))}
    affiliation_tag = "{http://arxiv.org/schemas/atom}affiliation"
    for entry in arxiv_entries('au:"Oh Jihyong" OR au:"Jihyong Oh"', sources, 30, newest=True):
        title = " ".join(entry.findtext(ATOM + "title", "").split())
        link = entry.findtext(ATOM + "id", "").replace("http://", "https://")
        aid = arxiv_id(link)
        if not aid or not safe_url(link) or aid.split("v")[0] in seen or not title or normalize(title) in known_titles:
            continue
        people_in_entry = {normalize(a.findtext(ATOM + "name", "")):
                           normalize(a.findtext(affiliation_tag, "")) for a in entry.findall(ATOM + "author")}
        if "chung ang university" not in people_in_entry.get("jihyong oh", ""):
            continue
        if not any("chung ang university" in people_in_entry.get(name, "") for name in member_names - {"jihyong oh"}):
            continue
        seen.add(aid.split("v")[0])
        yield {"url": link, "decision": "Review Required", "reason": "Exact PI and roster author with CAU affiliation; confirm registration"}


def verify_tracking(papers, sources):
    names = {"TACO-Zero", "PerturbGS", "DOMINO"}
    original = [paper for paper in papers if paper.get("short") in names]
    held_out = [{**paper, "arxiv_url": "", "arxiv_revision": ""} for paper in original]
    proposals, _ = reconcile(held_out, list(from_arxiv(held_out, sources)))
    matches = {item["id"]: arxiv_id(item["url"]).split("v")[0] for item in proposals if item["field"] == "arxiv_url"}
    return [{"id": paper["id"], "matched": matches.get(paper["id"]) == arxiv_id(paper["arxiv_url"]).split("v")[0]}
            for paper in original]



def verify_official_releases(papers, sources):
    target = [p for p in papers if p.get("short") in {"OTTER", "TACO-Zero", "PerturbGS", "DOMINO"}]
    ids = {arxiv_id(p["arxiv_url"]).split("v")[0]: p for p in target}
    releases = {}
    for entry in arxiv_entries(" OR ".join("id:" + aid for aid in ids), sources, len(ids)):
        url = entry.findtext(ATOM + "id", "").replace("http://", "https://")
        if not (aid := arxiv_id(url)) or (base := aid.split("v")[0]) not in ids:
            continue
        names = [author.findtext(ATOM + "name") for author in entry.findall(ATOM + "author")]
        date = entry.findtext(ATOM + "published", "")[:10]
        if exact(ids[base], entry.findtext(ATOM + "title", ""), names):
            releases[base] = date if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) else None
    return [{"id": paper["id"], "matched": aid in releases, "published": releases.get(aid)}
            for aid, paper in ids.items()]



def repo_records(sources):
    for page in range(1, 11):
        rows = sources.json(GITHUB + f"orgs/{ORG}/repos?type=public&per_page=100&page={page}", "GitHub")
        if not isinstance(rows, list):
            return
        yield from (repo for repo in rows if repo.get("visibility") == "public" and not repo.get("private")
                    and not repo.get("archived") and not repo.get("fork"))
        if len(rows) < 100:
            return
    sources.errors.add("GitHub: repository pagination limit reached")


def classify_code_repository(name, readme, page_match, readme_match, tree, implementation, public_code):
    if public_code:
        return "implementation"
    if (readme_match and name.casefold().startswith("awesome")
            and "curated collection" in normalize(plain(readme)) and not IMPLEMENTATION.search(plain(readme))):
        return "survey_collection"
    if readme_match and PLACEHOLDER.search(readme) and not implementation:
        return "placeholder"
    tree_checked = isinstance(tree, dict) and not tree.get("truncated") and isinstance(tree.get("tree"), list)
    if not implementation and ((page_match and tree_checked)
                               or (readme_match and "static project website" in normalize(plain(readme)))):
        return "project_page"
    return "insufficient_evidence"



def from_github(papers, sources, institutions):
    for repo in repo_records(sources):
        name = repo["name"]
        url = f"https://github.com/{ORG}/{name}"
        if not safe_url(url):
            continue
        hint = normalize(" ".join((name, repo.get("description") or "", repo.get("homepage") or "")))
        possible = [paper for paper in papers if paper.get("short")
                    and (re.search(r"(?<!\w)" + re.escape(normalize(paper["short"])) + r"(?!\w)", hint)
                         or normalize(paper["short"]).replace(" ", "") == normalize(name).replace(" ", ""))]
        if not possible:
            continue
        api = GITHUB + f"repos/{ORG}/{name}"
        readme_record = sources.json(api + "/readme", "GitHub") or {}
        try:
            readme = base64.b64decode(readme_record.get("content", "")).decode("utf-8")
        except (ValueError, TypeError):
            readme = ""
        page_url = PAGES + name + "/"
        page = sources.get(page_url, "GitHub Pages") if repo.get("has_pages") and safe_url(page_url) else None
        for paper in possible:
            page_match = bool(page and identity(paper, page))
            readme_match = identity(paper, readme)
            homepage = (repo.get("homepage") or "").rstrip("/") + "/"
            if page:
                yield candidate(paper, "project_url", page_url, page_url,
                                "Organization Pages title and authors" if page_match else "Repository name suggests a project page", not page_match)
            if readme_match:
                # A live Pages route linked by the matching public README.
                for link in set(URL.findall(readme)):
                    link = link.rstrip(").,/")
                    if not link.startswith(PAGES) or not safe_url(link):
                        continue
                    linked_page = sources.get(link + "/", "GitHub Pages")
                    if linked_page and (identity(paper, linked_page) or normalize(paper["short"]) == normalize(urlsplit(link).path.strip("/"))):
                        yield candidate(paper, "project_url", link + "/", url, "Exact title and authors in the organization README linking the live project page")
            if name.casefold().startswith("arxiv") or readme_match:
                code_files = sources.json(api + "/git/trees/HEAD?recursive=1", "GitHub") if readme_match else None
                implementation = isinstance(code_files, dict) and not code_files.get("truncated") and any(
                    item.get("type") == "blob" and re.search(r"\.(?:py|cpp|cu|ipynb|rs)$", item.get("path", ""), re.I)
                    for item in code_files.get("tree", [])
                )
                affiliated = "chung ang university" in normalize(plain(readme)) or any(
                    normalize(institutions[org]["name"]) in normalize(plain(readme))
                    for org in paper.get("organizations", []) if org in institutions
                )
                public_code = (readme_match and affiliated and implementation and IMPLEMENTATION.search(plain(readme))
                               and not PLACEHOLDER.search(readme)
                               and bool(page_match or (paper.get("project_url") and paper["project_url"].rstrip("/") in readme)
                                        or (homepage.startswith(PAGES) and homepage in readme)))
                category = classify_code_repository(name, readme, page_match, readme_match, code_files, implementation, public_code)
                audit = candidate(paper, "code_url", url, url, category, not public_code)
                if audit:
                    sources.code_audit[proposal_key(audit)] = {**audit, "classification": category}
                    if category in {"implementation", "insufficient_evidence"}:
                        yield audit
            if page_match or readme_match:
                # Source links alone are insufficient to prove artifact ownership or that a file is public.
                verified_documents = [(page or "", page_url)] if page_match else []
                if readme_match:
                    verified_documents.append((readme, url))
                for document, evidence in verified_documents:
                    yield from linked_artifacts(paper, document, evidence, sources)
                    yield from primary_arxiv_leads(paper, document, evidence, sources,
                                                   "GitHub Pages" if evidence == page_url else "GitHub")


def linked_artifacts(paper, document, evidence, sources):
    for link in sorted(set(URL.findall(document))):
        link = link.rstrip(").,")
        if link.startswith("https://huggingface.co/") and safe_url(link):
            path = urlsplit(link).path.strip("/")
            if path.startswith("papers/"):
                aid = path.removeprefix("papers/")
                info = sources.json("https://huggingface.co/api/papers/" + aid, "Hugging Face")
                if isinstance(info, dict) and info.get("id") == aid:
                    yield candidate(paper, "Hugging Face Paper", link, evidence, "Project-linked paper; verify its arXiv identity", True)
                continue
            kind = "datasets" if path.startswith("datasets/") else "models"
            identifier = path.removeprefix("datasets/") if kind == "datasets" else path
            info = sources.json(f"https://huggingface.co/api/{kind}/{identifier}", "Hugging Face")
            if isinstance(info, dict) and info.get("id") == identifier and info.get("private") is False:
                if not info.get("gated"):
                    field = "dataset_url" if kind == "datasets" else "Checkpoint"
                    yield candidate(paper, field, link, evidence, "Public artifact linked by a verified project; check authorization", True)


def known_project_source(paper, sources):
    evidence = paper.get("release_evidence", {}).get("project_url", "")
    if not safe_url(evidence) or not evidence.startswith("https://github.com/"):
        return None, None
    parts = urlsplit(evidence).path.strip("/").split("/")
    if len(parts) != 5 or parts[2] != "blob" or not parts[4].endswith(".html"):
        return None, None
    owner, repo, _, ref, filename = parts
    api = GITHUB + f"repos/{owner}/{repo}"
    metadata = sources.json(api, "GitHub")
    if not isinstance(metadata, dict) or metadata.get("visibility") != "public" or metadata.get("private"):
        return None, None
    record = sources.json(api + f"/contents/{filename}?" + urlencode({"ref": ref}), "GitHub")
    if not isinstance(record, dict) or record.get("encoding") != "base64":
        return None, None
    try:
        return base64.b64decode(record["content"]).decode("utf-8"), evidence
    except (KeyError, ValueError, TypeError):
        return None, None



def from_known_pages(papers, sources):
    for paper in papers:
        url = paper.get("project_url") or ""
        if url in paper.get("unavailable_urls", ()) or not safe_url(url) or not urlsplit(url).netloc.endswith(".github.io"):
            continue
        page = sources.get(url, "GitHub Pages")
        if not page:
            document, evidence = known_project_source(paper, sources)
            if document:
                yield from primary_arxiv_leads(paper, document, evidence, sources, "GitHub", trusted_project=True)
        if page and identity(paper, page):
            yield from linked_artifacts(paper, page, url, sources)
            yield from primary_arxiv_leads(paper, page, url, sources, "GitHub Pages")
        if not page or paper.get("arxiv_url"):
            continue
        ids = sorted({aid.split("v")[0] for link in URL.findall(page)
                      if (aid := arxiv_id(link.rstrip(").,;")))})
        # Limit cross-references on pages that also cite other papers.
        if 0 < len(ids) <= 3:
            for entry in arxiv_entries(" OR ".join("id:" + aid for aid in ids), sources, 3):
                release = entry.findtext(ATOM + "id", "").replace("http://", "https://")
                names = [author.findtext(ATOM + "name") for author in entry.findall(ATOM + "author")]
                if arxiv_id(release) and exact(paper, entry.findtext(ATOM + "title", ""), names):
                    yield candidate(paper, "arxiv_url", release, url, "Existing project backlink and verified arXiv title and authors")


def from_crossref(papers, sources):
    for paper in papers:
        if paper.get("venue_url"):
            continue
        params = {"query.bibliographic": paper["title"], "rows": 3,
                  "select": "title,author,DOI,type,publisher,URL"}
        data = sources.json("https://api.crossref.org/works?" + urlencode(params), "Crossref")
        if data is None and any(message.startswith("Crossref:") for message in sources.errors):
            return
        if not isinstance(data, dict):
            continue
        for item in data.get("message", {}).get("items", []):
            if item.get("type") not in {"journal-article", "proceedings-article"}:
                continue
            names = [f'{author.get("given", "")} {author.get("family", "")}' for author in item.get("author", [])]
            if any(exact(paper, title, names) for title in item.get("title", [])):
                url = "https://doi.org/" + item.get("DOI", "")
                yield candidate(paper, "venue_url", url, url, "Crossref publisher record; verify the official publication and approval", True)


PUBLISHER_HOSTS = {
    "www.sciencedirect.com", "ieeexplore.ieee.org", "dl.acm.org",
    "link.springer.com", "www.nature.com", "ojs.aaai.org",
    "openaccess.thecvf.com", "proceedings.neurips.cc", "proceedings.mlr.press",
}


def publisher_url(value):
    parts = urlsplit(value or "")
    if parts.scheme == "https" and parts.netloc == "linkinghub.elsevier.com":
        match = re.fullmatch(r"/retrieve/pii/([A-Z0-9]+)", parts.path)
        if match:
            return "https://www.sciencedirect.com/science/article/pii/" + match[1]
    if parts.scheme == "https" and parts.netloc in PUBLISHER_HOSTS and parts.path not in {"", "/"}:
        return parts._replace(query="", fragment="").geturl()
    return ""


def publisher_targets(papers):
    interim = {"journal_preproof", "in_press", "early_access"}
    for paper in papers:
        if paper["type"] not in {"Journal", "Conference"} or paper["status"] not in {"Accepted", "Published"}:
            continue
        stage = paper.get("publisher_release", {}).get("stage")
        if paper["status"] == "Published" and paper.get("venue_url") and stage not in interim:
            if paper["type"] == "Conference":
                continue  # Official proceedings may have no DOI.
            has_doi = publisher_doi(paper.get("doi")) or publisher_doi(paper["venue_url"])
            locator = paper.get("article_number") or paper.get("pages")
            if has_doi and locator and (stage == "version_of_record" or paper.get("volume")):
                continue  # An explicit version of record can be volume-less.
        yield paper


class CitationMeta(HTMLParser):
    def __init__(self, page):
        super().__init__(convert_charrefs=True)
        self.values = defaultdict(list)
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        if tag != "meta":
            return
        data = dict(attrs)
        name, value = data.get("name"), data.get("content")
        if name and value:
            self.values[name.casefold()].append(value.strip())

    def first(self, field):
        return next(iter(self.values[field]), "")


def publisher_identity(paper, journals, conferences, editions):
    if paper["type"] == "Journal":
        matches = journal_match(paper, journals)
        if len(matches) != 1:
            return None
        journal = matches[0]
        return ({normalize(n) for n in [journal["official_name"], *journal["aliases"]]},
                {serial(journal[k]) for k in ("issn", "eissn")} - {""}, None)
    edition = editions.get(paper.get("conference_edition_id"))
    if not (edition and edition["year"] == paper["year"]):
        return None
    venue = conferences.get(edition["conference_id"])
    if not venue:
        return None
    names = [venue["name"], venue["abbreviation"], paper["venue"]]
    if edition["conference_id"] == "cvpr":
        names.append("IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)")
    return ({normalize(n) for n in names}, set(), edition)


def venue_year_match(name, names, year, event_year=None):
    words = normalize(name).split()
    years = {word for word in words if re.fullmatch(r"(?:19|20)\d{2}", word)}
    stripped = " ".join(word for word in words if word not in years)
    return stripped in names and (years == {str(year)} or not years and event_year == year)


def crossref_publisher_match(paper, row, venue):
    names, identifiers, edition = venue
    expected_type = "proceedings-article" if edition else "journal-article"
    if row.get("type") != expected_type or not publisher_doi(row.get("DOI")):
        return False
    if row.get("relation", {}).get("is-preprint-of"):
        return False
    title = next(iter(row.get("title", [])), "")
    subtitle = next(iter(row.get("subtitle", [])), "")
    byline = [f'{a.get("given", "")} {a.get("family", "")}' for a in row.get("author", [])]
    if not exact(paper, " ".join([title, subtitle]), byline):
        return False
    containers = row.get("container-title", [])
    if not edition:
        registered = {serial(n) for n in row.get("ISSN", [])}
        return any(normalize(n) in names for n in containers) and (not registered or bool(registered & identifiers))
    event = row.get("event", {})
    start = (event.get("start", {}).get("date-parts") or [[]])[0]
    return any(venue_year_match(n, names, edition["year"], next(iter(start), None))
               for n in [event.get("name", ""), *containers])


def full_date(value):
    try:
        return date.fromisoformat(value.replace("/", "-")).isoformat()
    except ValueError:
        return ""


def publisher_changes(paper, page, url, venue, doi=""):
    """Return an atomic proposal only from matching official article metadata."""
    meta = CitationMeta(page)
    names, _, edition = venue
    title = meta.first("citation_title")
    if not exact(paper, title, meta.values["citation_author"]):
        return None
    observed_doi = publisher_doi(meta.first("citation_doi"))
    if doi and observed_doi != doi:
        return None
    doi = observed_doi
    existing_doi = publisher_doi(paper.get("doi")) or publisher_doi(paper.get("venue_url"))
    if existing_doi and doi and existing_doi != doi:
        return None

    if edition:
        publication_date = meta.first("citation_publication_date") or meta.first("citation_date")
        year_match = re.match(r"^(\d{4})(?:[/-]|$)", publication_date)
        event_year = int(year_match[1]) if year_match else None
        venue_name = meta.first("citation_conference_title")
        # CVF pages often omit citation_conference_title; their official edition URL identifies the proceedings.
        cvf_edition = (edition["conference_id"] in {"cvpr", "iccv"}
                       and urlsplit(url).netloc == "openaccess.thecvf.com"
                       and urlsplit(url).path.startswith(f"/content/{edition['id'].replace('-', '').upper()}/html/"))
        if not cvf_edition and not venue_year_match(venue_name, names, edition["year"], event_year):
            return None
        stage = "proceedings"
    else:
        if normalize(meta.first("citation_journal_title")) not in names:
            return None
        label = normalize(meta.first("citation_publication_stage") or meta.first("citation_article_type"))
        stage = {"journal pre proof": "journal_preproof", "article in press": "in_press",
                 "early access": "early_access", "version of record": "version_of_record"}.get(label)

    changes = {}
    if not paper.get("venue_url"):
        changes["venue_url"] = url
    if doi and not paper.get("doi"):
        changes["doi"] = doi
    release = dict(paper.get("publisher_release", {}))
    stage_order = {"journal_preproof": 1, "in_press": 1, "early_access": 2,
                   "version_of_record": 3, "proceedings": 3}
    if stage and stage_order[stage] > stage_order.get(release.get("stage"), 0):
        release["stage"] = stage
    if online := full_date(meta.first("citation_online_date")):
        release.setdefault("available_online", online)

    final_date = full_date(meta.first("citation_publication_date"))
    if stage == "version_of_record" and final_date:
        if paper["status"] == "Accepted":
            changes.update(status="Published", year=int(final_date[:4]))
        for source, field in (("citation_volume", "volume"), ("citation_issue", "issue"),
                              ("citation_article_number", "article_number")):
            if meta.first(source) and not paper.get(field):
                changes[field] = meta.first(source)
        if not paper.get("pages"):
            first, last = meta.first("citation_firstpage"), meta.first("citation_lastpage")
            pages = meta.first("citation_pages") or (f"{first}–{last}" if first and last else "")
            if pages:
                changes["pages"] = pages
    elif stage == "proceedings" and paper["status"] == "Accepted":
        changes["status"] = "Published"
    if release != paper.get("publisher_release", {}):
        changes["publisher_release"] = release
    return changes


def cvf_pages(paper, edition, sources):
    if not edition or edition["conference_id"] not in {"cvpr", "iccv"} or (
            paper.get("conference_track_id") not in {None, "main"}
            or "findings" in paper["venue"].casefold()):
        return []
    event = edition["id"].replace("-", "").upper()
    index = f"https://openaccess.thecvf.com/{event}?day=all"
    document = sources.get(index, "Proceedings") or ""
    return [urljoin(index, path) for path, title in re.findall(
        r'<a\b[^>]*\bhref=["\x27]([^"\x27]+)["\x27][^>]*>(.*?)</a>', document, re.I | re.S)
        if normalize(plain(title)) == normalize(paper["title"])
        and urlsplit(urljoin(index, path)).path.startswith(f"/content/{event}/html/")
        and publisher_url(urljoin(index, path))]


def openreview_proceedings(paper, edition, sources):
    if not edition or paper.get("venue_url") or paper.get("conference_track_id") not in {None, "main"}:
        return []
    domain = {"iclr": "ICLR.cc", "neurips": "NeurIPS.cc"}.get(edition["conference_id"])
    if not domain or any(label in paper["venue"].casefold() for label in ("workshop", "findings")):
        return []
    group = f"{domain}/{edition['year']}/Conference"
    query = "https://api2.openreview.net/notes/search?" + urlencode({
        "term": paper["title"], "group": group, "limit": 5,
    })
    matches = []
    for note in (sources.json(query, "OpenReview Proceedings") or {}).get("notes", []):
        content = note.get("content", {})
        venue = content.get("venueid", {}).get("value")
        names = content.get("authors", {}).get("value", [])
        title = content.get("title", {}).get("value", "")
        note_id = note.get("forum") or ""
        if venue != group or not exact(paper, title, names) or not re.fullmatch(r"[A-Za-z0-9_-]+", note_id):
            continue
        label = normalize(content.get("venue", {}).get("value", ""))
        if not label.startswith(f"{edition['conference_id']} {edition['year']}"):
            continue
        url = "https://openreview.net/forum?id=" + note_id
        # A public accepted forum is durable official evidence, but may precede the proceedings.
        changes = {"venue_url": url}
        matches.append({"id": paper["id"], "field": "publisher_release", "url": url, "evidence": url,
                        "changes": changes, "decision": "Verified",
                        "reason": "Public OpenReview proceedings group, title and ordered byline verified"})
    return matches


def from_publishers(papers, sources, journals, conferences, editions):
    proposals, review = [], []
    stats = sources.metrics["Publisher tracking"]
    targets = list(publisher_targets(papers))
    stats["targeted_papers"] = len(targets)
    stats["excluded_complete_or_out_of_scope"] = len(papers) - len(targets)
    doi_owners = defaultdict(set)
    for paper in papers:
        for value in (paper.get("doi"), paper.get("venue_url")):
            if doi := publisher_doi(value):
                doi_owners[doi].add(paper["id"])
    crossref_blocked = False
    for paper in targets:
        venue = publisher_identity(paper, journals, conferences, editions)
        if venue is None:
            stats["excluded_missing_registry_identity"] += 1
            continue
        doi = publisher_doi(paper.get("doi")) or publisher_doi(paper.get("venue_url"))
        direct = publisher_url(paper.get("venue_url"))
        leads = {(direct, "")} if direct else set()
        online_dates = {}
        stats["searched_papers"] += 1
        if not crossref_blocked:
            query = "https://api.crossref.org/works" + (
                "/" + doi if doi else "?" + urlencode({"query.bibliographic": paper["title"], "rows": 3}))
            payload = sources.json(query, "Crossref")
            if payload is None:
                crossref_blocked = any(error.startswith("Crossref:") for error in sources.errors)
                stats["crossref_unavailable"] += 1
            message = (payload or {}).get("message", {})
            rows = [message] if doi else message.get("items", [])
            matches = [row for row in rows if crossref_publisher_match(paper, row, venue)]
            stats["crossref_exact_matches"] += len(matches)
            if payload and not matches:
                stats["crossref_no_exact_match"] += 1
            for row in matches:
                found = publisher_doi(row["DOI"])
                url = publisher_url(row.get("resource", {}).get("primary", {}).get("URL"))
                if not url and not (doi_owners[found] - {paper["id"]}) and (not doi or doi == found):
                    resolver = "https://doi.org/" + found
                    sources.get(resolver, "DOI resolver")
                    status, location = sources.link_status.get(resolver, (None, None))
                    if status in {301, 302, 303, 307, 308}:
                        url = publisher_url(location)
                date_parts = (row.get("published-online", {}).get("date-parts") or [[]])[0]
                if len(date_parts) == 3 and all(type(value) is int for value in date_parts):
                    online_dates[found] = full_date(f"{date_parts[0]:04d}-{date_parts[1]:02d}-{date_parts[2]:02d}")
                if url and not (doi_owners[found] - {paper["id"]}) and (not doi or doi == found):
                    leads.discard((url, ""))
                    leads.add((url, found))
                else:
                    evidence = "https://doi.org/" + found
                    review.append(candidate(paper, "venue_url", evidence, evidence,
                                            "Publisher DOI conflicts with an existing catalog identifier"
                                            if (doi_owners[found] - {paper["id"]}) or (doi and doi != found)
                                            else "Crossref match needs an independently verified official record", True))
        if not direct:
            leads.update((url, "") for url in cvf_pages(paper, venue[2], sources))
        verified = openreview_proceedings(paper, venue[2], sources)
        stats["official_matches"] += len(verified)
        for url, found in sorted(leads):
            if url in paper.get("unavailable_urls", ()):
                continue
            document = sources.get(url, "Publisher")
            changes = publisher_changes(paper, document, url, venue, found) if document else None
            if changes is None or (doi_owners[changes.get("doi", "")] - {paper["id"]}):
                stats["official_unverified" if document else "official_unavailable"] += 1
                review.append({"id": paper["id"], "field": "publisher_release", "url": url, "evidence": url,
                               "decision": "Review Required", "reason": "Official record unavailable or identity incomplete"})
            else:
                stats["official_matches"] += 1
                release = changes.get("publisher_release", paper.get("publisher_release", {}))
                if found and online_dates.get(found) and not release.get("available_online"):
                    changes["publisher_release"] = {**release, "available_online": online_dates[found]}
                if changes:
                    verified.append({"id": paper["id"], "field": "publisher_release", "url": url,
                                     "evidence": url, "changes": changes, "decision": "Verified",
                                     "reason": "Official title, ordered byline and venue verified"})
        # Multiple distinct official proposals may indicate a track or edition conflict.
        variants = {json.dumps(item["changes"], sort_keys=True) for item in verified}
        if len(variants) == 1:
            chosen = verified[0]
            proposals.append(chosen)
        elif verified:
            review.extend({**item, "decision": "Review Required", "reason": "Conflicting official records"}
                          for item in verified)
    incoming = Counter(item["changes"]["doi"] for item in proposals if "doi" in item["changes"])
    if any(count > 1 for count in incoming.values()):
        unique = []
        for item in proposals:
            if incoming[item["changes"].get("doi")] > 1:
                review.append({**item, "decision": "Review Required", "reason": "DOI proposed for multiple publications"})
            else:
                unique.append(item)
        proposals = unique
    stats["proposals"] = len(proposals)
    stats["review_required"] = len(review)
    return proposals, review


def id_from_doi(doi):
    match = re.fullmatch(r"(?:https://doi\.org/)?10\.48550/arxiv\.(" + ARXIV_ID.pattern + r")", doi or "", re.I)
    return match[1].split("v")[0] if match else None


def valid_secondary_rows(data, rows, provider):
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        return False
    if provider == "DataCite":
        meta = data.get("meta")
        if not isinstance(meta, dict) or type(meta.get("total")) is not int:
            return False
        total = meta["total"]
        if total < len(rows) or (total > 0 and not rows):
            return False
        for row in rows:
            record = row.get("attributes")
            if not isinstance(record, dict) or not isinstance(record.get("doi"), str):
                return False
            for field in ("titles", "creators"):
                entries = record.get(field)
                if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
                    return False
            if not all(isinstance(title.get("title"), str) for title in record["titles"]):
                return False
            if not all(all(isinstance(author.get(field, ""), str) for field in ("givenName", "familyName", "name"))
                       for author in record["creators"]):
                return False
        return True
    return all(isinstance(row.get("display_name"), str) and isinstance(row.get("authorships"), list)
               and all(isinstance(entry, dict) and isinstance(entry.get("author"), dict)
                       and isinstance(entry["author"].get("display_name"), str) for entry in row["authorships"])
               for row in rows)



def from_secondary(papers, sources, provider):
    """Title lookup only. OpenAlex is a lead; DataCite can corroborate an arXiv deposit."""
    targets = [paper for paper in papers if not paper.get("arxiv_url")]
    metrics = sources.metrics[provider]
    metrics["targeted_papers"] += len(targets)
    for paper in targets:
        metrics["attempted_papers"] += 1
        title = paper["title"]
        if provider == "DataCite":
            query = "prefix:10.48550 AND titles.title:" + json.dumps(title, ensure_ascii=False)
            url = "https://api.datacite.org/dois?" + urlencode({"query": query, "page[size]": 5})
        else:
            url = "https://api.openalex.org/works?" + urlencode({"search": title, "per-page": 5})
        data = sources.json(url, provider)
        if not isinstance(data, dict):
            if any(message.startswith(provider + ":") for message in sources.errors):
                return
            continue
        rows = data.get("data" if provider == "DataCite" else "results")
        if not valid_secondary_rows(data, rows, provider):
            sources.errors.add(f"{provider}: invalid search response")
            continue
        metrics["parsed_searches"] += 1
        metrics["searched_papers"] += 1
        if not rows:
            metrics["empty_searches"] += 1
        for item in rows:
            if provider == "DataCite":
                record = item.get("attributes", {})
                titles = [item.get("title", "") for item in record.get("titles", [])]
                names = [f'{a["givenName"]} {a["familyName"]}' if a.get("givenName") and a.get("familyName")
                         else a.get("name", "") for a in record.get("creators", [])]
                doi = record.get("doi")
                publisher = record.get("publisher", "")
                deposit = isinstance(publisher, str) and publisher.casefold() == "arxiv"
                deposit = deposit and record.get("state") == "findable"
            else:
                titles = [item.get("display_name") or ""]
                names = [entry.get("author", {}).get("display_name", "") for entry in item.get("authorships", [])]
                doi = item.get("doi")
                deposit = False
            if not (aid := id_from_doi(doi)) or not any(exact(paper, value, names) for value in titles):
                continue
            sources.metrics[provider]["matched_records"] += 1
            evidence = "https://doi.org/10.48550/arXiv." + aid
            yield candidate(paper, "arxiv_url", "https://arxiv.org/abs/" + aid, evidence,
                            f"{provider} exact title and ordered authors; " +
                            ("findable arXiv deposit" if deposit else "verify official metadata"), not deposit)


def primary_arxiv_leads(paper, document, evidence, sources, provider, *, trusted_project=False):
    """Require paper-level citation metadata or a single explicit arXiv reference."""
    if paper.get("arxiv_url"):
        return
    matches = identity(paper, document)
    if trusted_project and not matches:
        subtitle = paper["title"].partition(": ")[2]
        text = " " + normalize(plain(document)) + " "
        matches = bool(subtitle and f" {normalize(subtitle)} " in text and len(authors(paper)) >= 2
                       and all(f" {name} " in text for name in authors(paper)))
    if not matches:
        return
    links = {aid.split("v")[0] for url in URL.findall(document)
             if (aid := arxiv_id(url.rstrip(").,;")))}
    if len(links) != 1:
        return
    aid = next(iter(links))
    sources.metrics[provider]["matched_records"] += 1
    yield candidate(paper, "arxiv_url", "https://arxiv.org/abs/" + aid, evidence,
                    "Official page or organization README ties the title and authors to one arXiv record", True)


def new_organization_review(papers, people, sources):
    known = {normalize(p["title"]) for p in papers}
    known_aliases = {normalize(p["short"]) for p in papers if p.get("short")}
    members = {normalize(p.get("author_name") or p["name"]) for p in people}
    for repo in repo_records(sources):
        name = repo["name"]
        if not repo.get("has_pages") or not re.fullmatch(r"[A-Za-z0-9_-]+", name) or normalize(name) in known_aliases:
            continue
        url = PAGES + name + "/"
        page = sources.get(url, "GitHub Pages")
        if not page:
            continue
        byline = re.search(r"""<div[^>]+class=["']authors["'][^>]*>(.*?)</div>""", page, re.I | re.S)
        heading = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.I | re.S)
        subtitle = re.search(r"""<p[^>]+class=["']subtitle["'][^>]*>(.*?)</p>""", page, re.I | re.S)
        if not byline or not heading:
            continue
        names = " " + normalize(plain(byline[1])) + " "
        title = " ".join(plain(heading[1] + (" " + subtitle[1] if subtitle else "")).split())
        if normalize(title) in known or len(normalize(title).split()) < 4 or " jihyong oh " not in names:
            continue
        if not any(f" {name} " in names for name in members - {""}):
            continue
        if "chung ang university" not in normalize(plain(page)):
            continue
        known.add(normalize(title))
        sources.metrics["GitHub Pages"]["matched_new_leads"] += 1
        yield {"url": url, "decision": "Review Required", "reason": "Organization Pages with PI, a roster author and CAU"}


def discovery_health(sources):
    arxiv = sources.metrics["arXiv"]
    if (arxiv["targeted_papers"] and arxiv["searched_papers"] == arxiv["targeted_papers"]
            and not sources.errors):
        return "SUCCESS"
    if (arxiv["searched_papers"] or sources.metrics["DataCite"]["searched_papers"]
            or any(sources.metrics[source]["matched_records"] for source in ("GitHub Pages", "GitHub", "OpenAlex"))):
        return "DEGRADED"
    return "BLOCKED"


def catalog_outcome(health, proposals, review, new_review):
    if review or new_review:
        return "REVIEW_REQUIRED"
    if proposals:
        return "CHANGES"
    return "NO_CHANGES" if health == "SUCCESS" else "INCOMPLETE"


def deduplicate_review(items):
    return list({(item.get("id"), item.get("field"), item["url"].rstrip("/")): item for item in items}.values())



def ordered_project_identity(paper, document):
    if not document or not identity(paper, document):
        return False
    source = " " + normalize(plain(document)) + " "
    order = [source.find(f" {name} ") for name in authors(paper)]
    aid = arxiv_id(paper.get("arxiv_url"))
    return (order == sorted(set(order)) and bool(aid) and
            any((match := arxiv_id(link.rstrip(").,;"))) and
                match.split("v")[0] == aid.split("v")[0] for link in URL.findall(document)))


def organization_repo(url):
    parts = urlsplit(url)
    if parts.netloc == "github.com" and re.fullmatch(r"/CMLab-Korea/[\w.-]+/?", parts.path):
        return parts.path.strip("/").split("/")[-1]
    if parts.netloc == "cmlab-korea.github.io" and re.fullmatch(r"/[\w.-]+/?", parts.path):
        return parts.path.strip("/")
    return None


def confirmed_repository_rename(old, new, sources):
    old_name, new_name = organization_repo(old), organization_repo(new)
    if not old_name or not new_name or old_name.casefold() == new_name.casefold():
        return False
    api = GITHUB + f"repos/{ORG}/"
    target = sources.json(api + new_name, "GitHub")
    former = sources.json(api + old_name, "GitHub")
    if (not isinstance(target, dict) or target.get("visibility") != "public"
            or target.get("full_name") != f"{ORG}/{new_name}" or not isinstance(target.get("id"), int)):
        return False
    if isinstance(former, dict):
        return former.get("id") == target["id"]
    status, location = sources.link_status.get(api + old_name, (None, None))
    allowed = {api + new_name, GITHUB + f"repositories/{target['id']}"}
    return status in {301, 308} and bool(location) and urljoin(api + old_name, location) in allowed


def verify_link_move(paper, item, sources):
    field = item["field"]
    old, new = paper.get(field), item["url"]
    if not old or not safe_url(old) or old.rstrip("/") == new.rstrip("/") or field not in {"project_url", "code_url"}:
        return False
    if field == "code_url":
        # The existing implementation audit already verified this candidate's README and code.
        new_name = organization_repo(new)
        if not new_name or not confirmed_repository_rename(old, new, sources):
            return False
        record = sources.json(GITHUB + f"repos/{ORG}/{new_name}/readme", "GitHub") or {}
        try:
            readme = base64.b64decode(record.get("content", "")).decode("utf-8")
        except (TypeError, ValueError):
            return False
        return ordered_project_identity(paper, readme)
    if not all(urlsplit(url).netloc.endswith(".github.io") for url in (old, new)):
        return False
    if not ordered_project_identity(paper, sources.get(new, "GitHub Pages")):
        return False
    sources.get(old, "GitHub Pages")
    status, location = sources.link_status.get(old, (None, None))
    if status in {301, 308} and location and urljoin(old, location).rstrip("/") == new.rstrip("/"):
        return True
    return status in {404, 410} and confirmed_repository_rename(old, new, sources)


def reconcile(papers, candidates, sources=None):
    by_id = {paper["id"]: paper for paper in papers}
    groups = defaultdict(dict)
    for item in candidates:
        if not item:
            continue
        paper = by_id[item["id"]]
        field, url = item["field"], item["url"]
        if url in paper.get("unavailable_urls", ()) or url.rstrip("/") == str(paper.get(field, "")).rstrip("/"):
            continue
        if field in EXTERNAL_FIELDS and any(link["url"] == url for link in paper.get("additional_links", ())):
            continue
        if field == "arxiv_revision":
            old = arxiv_id(paper.get(field)) or arxiv_id(paper.get("arxiv_url"))
            new = arxiv_id(url)
            if not new:
                continue
            old_base, _, old_rev = (old or "").partition("v")
            new_base, _, new_rev = new.partition("v")
            if not new_rev or (old and (old_base != new_base or int(old_rev or "1") >= int(new_rev))):
                continue
        elif paper.get(field):
            if sources and item["decision"] == "Verified" and verify_link_move(paper, item, sources):
                item = {**item, "reason": "Verified official URL move", "replaces": paper[field]}
            else:
                item = {**item, "decision": "Review Required", "reason": "Existing catalog URL retained"}
        key = url.rstrip("/")
        group = groups[item["id"], field]
        if key not in group or item["decision"] == "Verified":
            group[key] = item
    proposals, review = [], []
    owners = defaultdict(set)

    def ownership_key(url):
        aid = arxiv_id(url)
        return aid.split("v")[0] if aid else url.rstrip("/")
    for paper in papers:
        for field in ("project_url", "code_url", "arxiv_url"):
            if url := paper.get(field):
                owners[ownership_key(url)].add(paper["id"])
    for (paper_id, field), options in groups.items():
        for url in options:
            if field in {"project_url", "code_url", "arxiv_url"}:
                owners[ownership_key(url)].add(paper_id)
    for (paper_id, _), options in sorted(groups.items()):
        trusted = [item for item in options.values() if item["decision"] == "Verified"]
        for url, item in sorted(options.items()):
            if item in trusted and len(trusted) == 1 and not (owners[ownership_key(url)] - {paper_id}):
                proposals.append(item)
            else:
                review.append({**item, "decision": "Review Required"})
    return proposals, review


def apply(root, proposals):
    path = root / "data/publications.json"
    papers = load(path)
    by_id = {paper["id"]: paper for paper in papers}
    for item in proposals:
        paper = by_id[item["id"]]
        field, url = item["field"], item["url"]
        if field == "publisher_release" and "changes" in item:
            paper.update(item["changes"])
            paper.setdefault("release_evidence", {})[field] = item["evidence"]
            continue
        if field in EXTERNAL_FIELDS:
            paper.setdefault("additional_links", []).append({"label": field, "url": url})
        else:
            paper[field] = url
        paper.setdefault("release_evidence", {})[field] = item["evidence"]
        if paper["type"] == "Preprint" and field in {"arxiv_url", "project_url"}:
            if public_url(url) and url not in paper.get("unavailable_urls", ()):
                paper["venue_short"] = "Preprint"
    if papers != load(path):
        save(path, papers)


def proposal_identity(item):
    key = (item["id"], item["field"], item["url"])
    if "changes" in item:
        return (*key, json.dumps(item["changes"], sort_keys=True))
    return key


def proposal_key(item):
    return hashlib.sha256(json.dumps(proposal_identity(item)).encode()).hexdigest()[:20]


def unseen_proposals(proposals, seen):
    return [item for item in proposals if proposal_key(item) not in seen]


def release_fingerprint(proposals):
    changes = sorted(proposal_identity(item) for item in proposals)
    return hashlib.sha256(json.dumps(changes).encode()).hexdigest()[:20]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-dir", type=Path, default=ROOT)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--verify-tracking", action="store_true")
    parser.add_argument("--seen", type=Path, help="Previously proposed candidate fingerprints")
    args = parser.parse_args()
    papers = load(args.site_dir / "data/publications.json")
    active = [paper for paper in papers if paper["type"] == "Preprint"]
    institutions = load(args.site_dir / "data/institutions.json")
    people = load(args.site_dir / "data/people.json")
    sources = Sources()
    journals = load(args.site_dir / "data/journals.json")["journals"]
    conferences = {row["id"]: row for row in load(args.site_dir / "data/conferences.json")["records"]}
    editions = {row["id"]: row for row in load(args.site_dir / "data/conference-editions.json")["records"]}
    if args.verify_tracking:
        if args.apply:
            parser.error("--verify-tracking is read-only")
        results = verify_tracking(papers, sources)
        official = verify_official_releases(papers, sources)
        names = {"TACO-Zero", "PerturbGS", "DOMINO"}
        held_out = [{**p, "arxiv_url": "", "arxiv_revision": ""} for p in papers if p.get("short") in names]
        fallback = []
        for provider in ("DataCite", "OpenAlex"):
            fallback.extend(item for item in from_secondary(held_out, sources, provider) if item)
        fallback.extend(item for item in from_known_pages(held_out, sources) if item and item["field"] == "arxiv_url")
        new_input = [p for p in papers if p.get("short") != "OTTER"]
        leads = deduplicate_review([*new_arxiv_review(new_input, people, sources),
                                    *new_organization_review(new_input, people, sources)])
        expected = {p["id"]: arxiv_id(p["arxiv_url"]).split("v")[0] for p in papers if p.get("short") in names}
        fallback_results = [{"id": i["id"], "source": i["reason"], "decision": i["decision"]}
                            for i in fallback if arxiv_id(i["url"]).split("v")[0] == expected[i["id"]]]
        report = {"proposals": [], "review_required": deduplicate_review(fallback), "new_publication_review": leads,
                  "provider_errors": sorted(sources.errors), "tracking_verification": results,
                  "official_verification": official, "fallback_verification": fallback_results,
                  "otter_found": any(i["url"].rstrip("/") in {PAGES + "OTTER", "https://arxiv.org/abs/2611.40957"} for i in leads),
                  "health": discovery_health(sources), "sources": sources.metrics, "http": sources.http_diagnostics}
        seal = next((p for p in papers if p["id"] == 34), None)
        if seal:
            hidden = {k: v for k, v in seal.items() if k not in
                      {"venue_url", "doi", "publisher_release", "release_evidence"}}
            found, pending = from_publishers([hidden], sources, journals, conferences, editions)
            report["publisher_held_out"] = {"id": 34, "found": found, "review_required": pending}
            report.update(provider_errors=sorted(sources.errors), health=discovery_health(sources))
        save(args.report, report)
        return
    active_ids = {paper['id'] for paper in active}
    by_id = {paper['id']: paper for paper in papers}
    # Reuse the organization scan for published papers with an existing managed link.
    managed = active + [paper for paper in papers if paper["type"] != "Preprint"
                        and any(organization_repo(paper.get(field) or "") for field in ("project_url", "code_url"))]
    organization_candidates = [item for item in from_github(managed, sources, institutions)
                               if item and (item["id"] in active_ids or item["field"] in {"project_url", "code_url"}
                                            and by_id[item["id"]].get(item["field"]))]
    candidates = [*from_arxiv(active, sources), *organization_candidates,
                  *from_known_pages(active, sources), *from_crossref(active, sources)]
    if not sources.metrics["arXiv"]["parsed_feeds"] or any(e.startswith("arXiv:") for e in sources.errors):
        candidates.extend(from_secondary(active, sources, "DataCite"))
    proposals, review = reconcile(papers, candidates, sources)
    publisher_proposals, publisher_review = from_publishers(papers, sources, journals, conferences, editions)
    proposals.extend(publisher_proposals)
    review.extend(item for item in publisher_review if item)
    sources.metrics["Preprint tracking"].update(targeted_papers=len(active),
        searched_papers=sources.metrics["arXiv"]["searched_papers"],
        matched_records=sources.metrics["arXiv"]["matched_records"],
        candidates=sum(bool(item) for item in candidates if item and item["id"] in active_ids))
    if args.seen:
        proposals = unseen_proposals(proposals, set(args.seen.read_text().splitlines()))
    for item in proposals:
        item["key"] = proposal_key(item)
    fingerprint = release_fingerprint(proposals)
    new_review = deduplicate_review([*new_arxiv_review(papers, people, sources),
                                     *new_organization_review(papers, people, sources)])
    report = {"proposals": proposals, "review_required": review, "new_publication_review": new_review,
              "provider_errors": sorted(sources.errors), "fingerprint": fingerprint}
    health = discovery_health(sources)
    report.update(health=health, outcome=catalog_outcome(health, proposals, review, new_review),
                  code_audit=list(sources.code_audit.values()),
                  sources=sources.metrics, http=sources.http_diagnostics)
    save(args.report, report)
    if args.apply and proposals and health != "BLOCKED":
        apply(args.site_dir, proposals)
    print(f"{len(proposals)} verified proposals; {len(review)} review candidates; {len(new_review)} new-paper leads; {len(sources.errors)} provider errors")


if __name__ == "__main__":
    main()
