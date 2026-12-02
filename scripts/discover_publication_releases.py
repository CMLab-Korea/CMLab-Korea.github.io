#!/usr/bin/env python3
"""Find public release candidates without changing acceptance or existing links."""
import argparse
import base64
from collections import defaultdict
import hashlib
import html
import json
import os
from pathlib import Path
import re
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen
import xml.etree.ElementTree as ET

from sync_publications import ROOT, load, save, update_catalog

ORG = "CMLab-Korea"
PAGES = "https://cmlab-korea.github.io/"
GITHUB = "https://api.github.com/"
ARXIV = "https://export.arxiv.org/api/query"
ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV_ID = re.compile(r"\d{4}\.\d{4,5}(?:v[1-9]\d*)?")
URL = re.compile(r'https://[^\s<>"\x27\x60]+')
IMPLEMENTATION = re.compile(r"official (?:[\w-]+ ){0,3}implementation|(?:train|inference)\.py", re.I)
PLACEHOLDER = re.compile(r"(?:implementation|code)\s+(?:is\s+coming|will\s+be\s+released|coming\s+soon)", re.I)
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
        return bool(re.fullmatch(r"/CMLab-Korea/[\w.-]+/?", path))
    return bool(re.fullmatch(r"/[\w.-]+/?", path)) and not path.startswith("/.")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Sources:
    def __init__(self):
        self.cache = {}
        self.errors = set()
        self.arxiv_at = 0
        self.no_redirect = build_opener(NoRedirect())

    def get(self, url, provider):
        if url in self.cache:
            return self.cache[url]
        headers = {"User-Agent": "CMLab-Publication-Discovery/1.0 (https://cmlab-korea.github.io/)"}
        if url.startswith(GITHUB):
            headers["Accept"] = "application/vnd.github+json"
            if token := os.getenv("GH_TOKEN"):
                headers["Authorization"] = f"Bearer {token}"
        for attempt in range(2):
            if provider == "arXiv":
                time.sleep(max(0, self.arxiv_at + 3 - time.monotonic()))
                self.arxiv_at = time.monotonic()
            try:
                open_url = self.no_redirect.open if url.startswith(GITHUB) or provider == "GitHub Pages" else urlopen
                with open_url(Request(url, headers=headers), timeout=15) as response:
                    content = response.read(2_000_001)
                if len(content) > 2_000_000:
                    raise ValueError("response too large")
                self.cache[url] = content.decode("utf-8")
                return self.cache[url]
            except HTTPError as error:
                if error.code == 404 or (provider == "Hugging Face" and error.code == 401):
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
    body = sources.get(ARXIV + "?" + urlencode(params), "arXiv")
    if not body:
        return []
    try:
        return ET.fromstring(body).findall(ATOM + "entry")
    except ET.ParseError:
        sources.errors.add("arXiv: invalid Atom feed")
        return []


def from_arxiv(papers, sources):
    for offset in range(0, len(papers), 4):
        batch = papers[offset:offset + 4]
        query = " OR ".join(
            'id:' + aid.split("v")[0] if (aid := arxiv_id(paper.get("arxiv_url")))
            else 'ti:"' + " ".join(normalize(paper["title"]).split()[:5]) + '"' for paper in batch
        )
        entries = arxiv_entries(query, sources)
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
                yield candidate(paper, "code_url", url, url, "Organization repository and implementation check", not public_code)
            if page_match or readme_match:
                # Source links alone are insufficient to prove artifact ownership or that a file is public.
                verified_documents = [(page or "", page_url)] if page_match else []
                if readme_match:
                    verified_documents.append((readme, url))
                for document, evidence in verified_documents:
                    yield from linked_artifacts(paper, document, evidence, sources)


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


def from_known_pages(papers, sources):
    for paper in papers:
        url = paper.get("project_url") or ""
        if url in paper.get("unavailable_urls", ()) or not safe_url(url) or not urlsplit(url).netloc.endswith(".github.io"):
            continue
        if (page := sources.get(url, "GitHub Pages")) and identity(paper, page):
            yield from linked_artifacts(paper, page, url, sources)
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


def reconcile(papers, candidates):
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
        if field in EXTERNAL_FIELDS:
            paper.setdefault("additional_links", []).append({"label": field, "url": url})
        else:
            paper[field] = url
        paper.setdefault("release_evidence", {})[field] = item["evidence"]
    preprints, published = update_catalog(papers, load(root / "data/news.json"))
    changed = preprints + published
    if changed != load(path):
        save(path, changed)


def proposal_key(item):
    return hashlib.sha256(json.dumps((item["id"], item["field"], item["url"])).encode()).hexdigest()[:20]


def unseen_proposals(proposals, seen):
    return [item for item in proposals if proposal_key(item) not in seen]


def release_fingerprint(proposals):
    changes = sorted((item["id"], item["field"], item["url"]) for item in proposals)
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
    sources = Sources()
    if args.verify_tracking:
        if args.apply:
            parser.error("--verify-tracking is read-only")
        results = verify_tracking(papers, sources)
        official = verify_official_releases(papers, sources)
        report = {"proposals": [], "review_required": [], "new_publication_review": [],
                  "provider_errors": sorted(sources.errors), "tracking_verification": results, "official_verification": official}
        save(args.report, report)
        print(json.dumps({"tracking_verification": results, "provider_errors": sorted(sources.errors)}))
        return
    proposals, review = reconcile(papers, [
        *from_github(active, sources, institutions),
        *from_known_pages(active, sources),
        *from_arxiv(active, sources),
        *from_crossref(active, sources),
    ])
    if args.seen:
        proposals = unseen_proposals(proposals, set(args.seen.read_text().splitlines()))
    for item in proposals:
        item["key"] = proposal_key(item)
    fingerprint = release_fingerprint(proposals)
    new_review = list(new_arxiv_review(papers, load(args.site_dir / "data/people.json"), sources))
    report = {"proposals": proposals, "review_required": review, "new_publication_review": new_review,
              "provider_errors": sorted(sources.errors), "fingerprint": fingerprint}
    save(args.report, report)
    if args.apply and proposals:
        apply(args.site_dir, proposals)
    print(f"{len(proposals)} verified proposals; {len(review)} review candidates; {len(new_review)} new-paper leads; {len(sources.errors)} provider errors")


if __name__ == "__main__":
    main()
