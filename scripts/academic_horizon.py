"""Render the static baseline of the Publications academic section."""
from datetime import date, datetime, timedelta, timezone
from html import escape
from unicodedata import normalize
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

try:
    from .academic_registry import timing
    from .presentation import date_label
except ImportError:
    from academic_registry import timing
    from presentation import date_label


def statistics(edition, track):
    for row in edition["statistics"]:
        if row["track"] == track:
            yield row


def conference_rate(editions, reference):
    edition = editions.get(reference["edition_id"])
    if edition is None:
        raise ValueError("Unknown news conference edition")
    track = reference["track_id"]
    if not any(row["id"] == track for row in edition["tracks"]):
        raise ValueError("Unknown news conference track")
    return next((row for row in statistics(edition, track) if row["label"] == "Acceptance rate"), None)


KST = ZoneInfo("Asia/Seoul")


def edition_name(conferences, edition):
    return f'{conferences[edition["conference_id"]]["abbreviation"]} {edition["year"]}'


def track_name(edition, track):
    if not track:
        return "Edition-wide"
    return next((row["name"] for row in edition.get("tracks", []) if row["id"] == track),
                track.replace("-", " ").title())


def source_link(url, label):
    return (f'<a class="horizon-link" href="{escape(url, quote=True)}">'
            '<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true" focusable="false">'
            '<path d="M4 2.5h5.5V8M9.5 2.5l-7 7" fill="none" stroke="currentColor" stroke-width="1.4"/>'
            f'</svg>{escape(label)}</a>')


def evidence_label(source, fallback):
    path = urlsplit(source["url"]).path.lower().replace("-", "")
    for suffix, label in (("authorguidelines", "Author Guidelines"), ("callforpapers", "CFP"),
                          ("dates", "Dates"), ("policy", "Policy")):
        if suffix in path:
            return label
    return fallback


def related_paper(paper):
    title = paper["title"]
    prefix, colon, suffix = title.partition(":")

    def identity(value):
        return "".join(char for char in normalize("NFKC", value).lower() if char.isalnum())

    number = paper.get("catalog_number")
    badge = (f'<span class="record-number record-{escape(paper["type"].lower())}">{escape(number)}</span>'
             if number else "")
    title_html = (f'<span class="paper-nickname">{escape(prefix.strip())}</span>: {escape(suffix.strip())}'
                  if colon and identity(prefix) == identity(paper.get("short") or "") else escape(title))
    return (f'<li><a class="paper-title" href="#paper-{int(paper["id"])}">'
            f'{badge}<span>{title_html}</span></a></li>')


def policy_comparisons(conferences, editions):
    groups = {}
    for edition in editions.values():
        for policy in edition["policies"]:
            groups.setdefault((policy["topic"], policy.get("track")), []).append((edition, policy))

    def entry(edition, policy):
        evidence = next(row for row in edition["evidence"] if row["id"] == policy["evidence"])
        title = escape(edition_name(conferences, edition))
        scope = escape(track_name(edition, policy.get("track")))
        link = source_link(evidence["url"], evidence_label(evidence, "Policy"))
        return (f'<div class="horizon-policy-entry"><strong>{title}</strong> <small>{scope}</small>'
                f'<p>{escape(policy["summary"])} {link}</p>'
                f'<small>Source checked <time>{evidence["checked_on"]}</time></small></div>')

    sections = []
    for (topic, track), candidates in sorted(groups.items(), key=lambda group: (group[0][0], group[0][1] or "")):
        ordered = sorted(candidates, key=lambda item: (-item[0]["year"], item[0]["id"]))
        latest = {}
        for edition, policy in ordered:
            latest.setdefault(edition["conference_id"], (edition, policy))
        rows = []
        for edition, policy in latest.values():
            older = next((item for item in ordered if item[0]["conference_id"] == edition["conference_id"]
                          and item[0]["year"] < edition["year"]), None)
            reviews = {(review["edition_id"], review["policy_id"]): review["result"]
                       for review in policy.get("comparisons", [])}
            rows.append(entry(edition, policy))
            if older:
                previous, previous_policy = older
                status = reviews.get((previous["id"], previous_policy["id"]), "comparison pending")
                rows.extend([f'<p>Previous Edition · {status.capitalize()}</p>', entry(*older)])
            else:
                rows.append('<p>No verified previous Edition for this scope.</p>')
            peers = [item for item in latest.values() if item[0]["conference_id"] != edition["conference_id"]]
            if peers:
                assessments = []
                for peer, peer_policy in peers:
                    result = reviews.get((peer["id"], peer_policy["id"]))
                    status = {"changed": "Different", "unchanged": "Equivalent"}.get(result, "Comparison pending")
                    assessments.append(f'<li>{escape(edition_name(conferences, peer))} · {status}</li>')
                rows.append('<ul aria-label="Other conferences">' + "".join(assessments) + '</ul>')
            else:
                rows.append('<p>No verified peer-conference policy for this scope.</p>')
        sections.append(f'<details><summary>{escape(topic)}</summary>'
                        + "".join(rows) + '</details>')
    return ('<details class="horizon-policy"><summary>Compare author policies</summary>'
            + (f'<div class="horizon-policy-list">{"".join(sections)}</div>' if sections else
               '<p>Comparison unavailable. No officially verified policies have been registered for these editions.</p>')
            + '</details>')


def horizon(conferences, editions, papers, today=None, *, now=None):
    now = now if now is not None else datetime.now(timezone.utc)
    today = today or now.astimezone(KST).date()
    active = []
    archive = []
    for edition in editions.values():
        expired = edition.get("end") and date.fromisoformat(edition["end"]) < today
        if edition["archive"] or (edition["tracking"] and expired):
            archive.append(edition)
        if edition["tracking"] and not expired:
            active.append(edition)

    def key(milestone):
        return timing(milestone["timing"]).isoformat()

    def official_time(when):
        if "date" in when:
            return date_label(when["date"]) + (" (AoE date label)" if when.get("basis") else "")
        return date_label(when["local"], zone=when["zone"])

    def window_parts(row):
        start = row["timing"]
        if "end" not in row:
            return [start]
        end = row["end"]
        if "date" in end:
            # Registry and ICS use an exclusive date-only end.
            end = dict(end, date=(timing(end) - timedelta(days=1)).isoformat())
            if end == start:
                return [start]
        return [start, end]

    def window_markup(row, use_kst=False):
        def time_markup(when):
            value = timing(when)
            official = official_time(when)
            display = date_label(value.astimezone(KST).isoformat(), zone="KST") if (
                use_kst and isinstance(value, datetime)) else official
            provenance = (f' data-official="{escape(official, quote=True)}"'
                          if use_kst and isinstance(value, datetime) else "")
            return f'<time datetime="{value.isoformat()}"{provenance}>{escape(display)}</time>'

        return " – ".join(map(time_markup, window_parts(row)))

    def civil(value):
        return value.get("date") or value["local"]

    def edition_card(edition, past=False):
        evidence = {row["id"]: row for row in edition["evidence"]}
        milestones = []
        preview = []
        for row in sorted(edition["milestones"], key=key):
            if not past and not current(row):
                continue
            status = " · Cancelled" if row["status"] == "cancelled" else ""
            url = escape(evidence[row["evidence"]]["url"], quote=True)
            start = row["timing"]
            end = row.get("end")
            category = ("rebuttal" if "rebuttal" in row["id"] or row["id"] == "discussion" else
                        "meeting" if end else
                        "decision" if any(word in row["id"] for word in ("review", "decision", "publication")) else "submission")
            endpoints = (f' data-end="{timing(end).isoformat()}" data-end-day="{civil(end)}"' if end else "")
            if not past and row["status"] == "scheduled" and len(preview) < 3:
                preview.append(f'<li><a href="{url}">{escape(row["title"])}</a>'
                               f'<span class="horizon-milestone-date">{window_markup(row, use_kst=True)}</span></li>')
            milestones.append(f'<li data-order="{key(row)}" data-day="{civil(start)}" data-kind="{category}"'
                              f'{endpoints} data-status="{row["status"]}" data-basis="{start.get("basis", "")}"><a href="{url}">{escape(row["title"])}</a>'
                              f'<span class="horizon-milestone-date">{window_markup(row, use_kst=True)}{status}</span>'
                              f'<small>Source checked {evidence[row["evidence"]]["checked_on"]}</small></li>')
        programme = [row for row in edition["milestones"] if row["id"] in {"main", "conference", "workshops"}
                     or row["id"].startswith("program-")]
        date_range = ""
        if programme:
            first = min(civil(row["timing"])[:10] for row in programme)
            last = max(civil(window_parts(row)[-1])[:10] for row in programme)
            date_range = f'<time datetime="{first}">{date_label(first)}</time>'
            if first != last:
                date_range += f' – <time datetime="{last}">{date_label(last)}</time>'
        sites = [row["title"] for row in programme if row["id"].startswith("program-")]
        location = edition.get("location") or " · ".join(sites)
        related = [related_paper(p) for p in papers if p.get("conference_edition_id") == edition["id"]]
        facts = []
        for row in edition["statistics"]:
            source = evidence[row["evidence"]]
            percent = f'{row["numerator"]/row["denominator"]:.{1 if row["id"] == "acceptance" else 2}%}'
            facts.append(f'<li class="horizon-stat"><details><summary><span class="journal-metric-badge">{escape(row["label"])} · {percent}</span></summary>'
                         f'<div>{escape(track_name(edition, row["track"]))} · {row["numerator"]:,}/{row["denominator"]:,} · '
                         f'{escape(row["method"])} · {escape(row["definition"])} '
                         f'{source_link(source["url"], "Official statistics")}</div></details></li>')
        policies = []
        for row in edition["policies"]:
            source = evidence[row["evidence"]]
            link = source_link(source["url"], evidence_label(source, "Policy"))
            policies.append(f'<li class="horizon-policy-fact"><strong>{escape(row["topic"])}</strong> · '
                         f'{escape(track_name(edition, row.get("track")))}<p>{escape(row["summary"])} {link}</p></li>')
        source = edition.get("url") or conferences[edition["conference_id"]]["url"]
        links = {source: "Official Site"}
        for item in evidence.values():
            if item.get("status") == "verified":
                name = evidence_label(item, "")
                if name:
                    links.setdefault(item["url"], name)
        resources = "".join(source_link(url, name) for url, name in links.items())
        edition_id = escape(edition["id"])
        name = escape(edition_name(conferences, edition))
        group = ' name="horizon-active-edition"' if not past else ""
        schedule = f'<ol class="horizon-milestones">{"".join(milestones)}</ol>' if milestones else ""
        if not past and schedule:
            schedule = (f'<ol class="horizon-milestones horizon-preview">{"".join(preview)}</ol>' if preview else "") + (
                f'<details class="horizon-more"><summary>Full schedule and sources</summary>{schedule}</details>')
        policy_details = ""
        if policies:
            topic = escape(edition["policies"][0]["topic"])
            lead = escape(edition["policies"][0]["summary"])
            policy_details = (f'<div class="horizon-policy-preview"><p><strong>{topic}</strong> · {lead}</p>'
                              f'<details class="horizon-more"><summary>Author policy details</summary>'
                              f'<ul class="horizon-facts">{"".join(policies)}</ul></details></div>')
        return (f'<section class="horizon-edition" id="edition-{edition_id}"><details{group}>'
                f'<summary><span class="horizon-edition-title">{name}</span><span class="horizon-edition-meta">{escape(location)}'
                f'{" · " if location and date_range else ""}{date_range}</span>'
                '<span class="horizon-edition-action">Edition details</span></summary>'
                f'<div class="horizon-edition-body"><p class="horizon-place">{resources}</p>'
                + (f'<p class="horizon-venue">{escape(location)}</p>' if location else '')
                + (f'<a class="horizon-back" href="#horizon-chart">↑ Timeline</a>' if not past else '')
                + schedule + policy_details
                + (f'<ul class="horizon-facts">{"".join(facts)}</ul>' if facts else '')
                + (f'<h4>Related publications</h4><ul class="horizon-papers">{"".join(related)}</ul>' if related else '')
                + '</div></details></section>')

    def current(row):
        point = timing(row["timing"])
        end = timing(row["end"]) if "end" in row else None
        if isinstance(point, datetime):
            return end > now if end is not None else point >= now
        day = (now - timedelta(hours=12)).date() if row["timing"].get("basis") else today
        return end > day if end is not None else point >= day

    upcoming = sorted(((edition, row) for edition in active for row in edition["milestones"]
                       if row["status"] == "scheduled" and current(row)), key=lambda item: key(item[1]))
    summary = "Official milestones pending" if active else "No editions selected for schedule tracking"
    if upcoming:
        edition, row = upcoming[0]
        summary = (f'<span class="horizon-next-date">{window_markup(row, use_kst=True)}</span>'
                   f'<span class="horizon-next-label">{escape(edition_name(conferences, edition))} · {escape(row["title"])}</span>')
        if "local" in row["timing"]:
            summary += f'<span class="horizon-next-official">Official · {window_markup(row)}</span>'
    controls = ('<label class="horizon-zone" hidden>Time zone <select><option value="kst" selected>KST</option>'
                '<option value="official">Official</option></select></label>') if active else ''
    lanes = "".join(map(edition_card, active))
    history = "".join(edition_card(edition, past=True) for edition in sorted(archive, key=lambda row: -row["year"]))
    return ('<details id="academic-horizon"><summary><strong>Academic Horizon</strong>'
            f'<span class="horizon-next">{summary}</span></summary>' + controls
            + (f'<div class="horizon-chart" id="horizon-chart" hidden></div><ol class="horizon-mobile" hidden></ol>'
               f'<div class="horizon-lanes">{lanes}</div>'
               if lanes else '<p>Schedules appear here when a tracking edition and its official dates are confirmed.</p>')
            + policy_comparisons(conferences, editions)
            + (f'<details class="horizon-archive"><summary>Conference archive</summary><div class="horizon-editions">{history}</div></details>' if history else '')
            + '</details>')
