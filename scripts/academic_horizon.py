"""Render the static baseline of the Publications academic section."""
from datetime import date, datetime, timedelta, timezone
from html import escape
from zoneinfo import ZoneInfo

try:
    from .academic_registry import timing
except ImportError:
    from academic_registry import timing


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


def policy_comparisons(conferences, editions):
    groups = {}
    for edition in editions.values():
        for policy in edition["policies"]:
            groups.setdefault((policy["topic"], policy.get("track")), []).append((edition, policy))

    def entry(edition, policy):
        evidence = next(row for row in edition["evidence"] if row["id"] == policy["evidence"])
        name = conferences[edition["conference_id"]]["abbreviation"]
        return (f'<p><strong>{name} {edition["year"]}</strong> · {escape(policy["summary"])} · '
                f'<a href="{escape(evidence["url"], quote=True)}">Official policy</a>'
                f' · checked <time>{evidence["checked_on"]}</time></p>')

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
                    assessments.append(f'<li>{escape(peer["id"])} · {status}</li>')
                rows.append('<ul aria-label="Other conferences">' + "".join(assessments) + '</ul>')
            else:
                rows.append('<p>No verified peer-conference policy for this scope.</p>')
        sections.append(f'<details><summary>{escape(topic)} · {escape(track or "Edition-wide")}</summary>'
                        + "".join(rows) + '</details>')
    return ('<details class="horizon-policy"><summary>Compare author policies</summary>'
            + (f'<div class="horizon-policy-list">{"".join(sections)}</div>' if sections else
               '<p>Comparison unavailable. No officially verified policies have been registered for these editions.</p>')
            + '</details>')


def horizon(conferences, editions, papers, today=None, *, now=None):
    now = now if now is not None else datetime.now(timezone.utc)
    today = today or now.astimezone(ZoneInfo("Asia/Seoul")).date()
    active = []
    archive = []
    for edition in editions.values():
        expired = edition.get("end") and date.fromisoformat(edition["end"]) < today
        if edition["archive"] or (edition["tracking"] and expired):
            archive.append(edition)
        if edition["tracking"] and not expired:
            active.append(edition)

    def label(edition):
        return f'{conferences[edition["conference_id"]]["abbreviation"]} {edition["year"]}'

    def key(milestone):
        return timing(milestone["timing"]).isoformat()

    def official_time(when):
        return ((when["date"] + " (AoE date label)" if when.get("basis") else when["date"]) if "date" in when else f'{when["local"].replace("T", " ")} ({when["zone"]})')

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

    def window_markup(row):
        return " – ".join(f'<time datetime="{timing(when).isoformat()}">{escape(official_time(when))}</time>'
                          for when in window_parts(row))

    def edition_card(edition, past=False):
        evidence = {row["id"]: row for row in edition["evidence"]}
        milestones = []
        for row in sorted(edition["milestones"], key=key):
            if not past and not current(row):
                continue
            status = " · Cancelled" if row["status"] == "cancelled" else ""
            url = escape(evidence[row["evidence"]]["url"], quote=True)
            start = row["timing"]
            end = row.get("end")
            def civil(value):
                return value.get("date") or value["local"]
            category = ("rebuttal" if "rebuttal" in row["id"] or row["id"] == "discussion" else
                        "meeting" if end else
                        "decision" if any(word in row["id"] for word in ("review", "decision", "publication")) else "submission")
            endpoints = (f' data-end="{timing(end).isoformat()}" data-end-day="{civil(end)}"' if end else "")
            milestones.append(f'<li data-order="{key(row)}" data-day="{civil(start)}" data-kind="{category}"'
                              f'{endpoints} data-status="{row["status"]}" data-basis="{start.get("basis", "")}"><a href="{url}">{escape(row["title"])}</a>'
                              f' · {window_markup(row)}{status} · <small>Source checked {evidence[row["evidence"]]["checked_on"]}</small></li>')
        source = conferences[edition["conference_id"]]["url"]
        related = [
            f'<li><a href="#paper-{int(p["id"])}">{escape(p["title"])}</a></li>'
            for p in papers if p.get("conference_edition_id") == edition["id"]
        ]
        facts = []
        for row in edition["statistics"]:
            url = escape(evidence[row["evidence"]]["url"], quote=True)
            facts.append(f'<li><a href="{url}">{escape(row["label"])}</a> ({escape(row["track"])})'
                         f' · {row["numerator"]}/{row["denominator"]} · '
                         f'{row["numerator"]/row["denominator"]:.{1 if row["id"] == "acceptance" else 2}%} ({row["method"]})'
                         f' · {escape(row["definition"])}</li>')
        for row in edition["policies"]:
            url = escape(evidence[row["evidence"]]["url"], quote=True)
            facts.append(f'<li class="horizon-policy-fact"><a href="{url}">{escape(row["topic"])}</a> · '
                         f'{escape(row.get("track") or "Edition-wide")} · {escape(row["summary"])}</li>')
        return (f'<section id="edition-{edition["id"]}"><h3>{label(edition)}</h3>'
                f'<p class="horizon-place"><a href="{escape(edition.get("url", source), quote=True)}">Official conference site</a>'
                f'{(" · " + escape(edition["location"])) if edition.get("location") else " · Location pending"}</p>'
                + (f'<ol class="horizon-milestones">{"".join(milestones)}</ol>' if milestones else '<p>Official milestones pending.</p>')
                + (f'<details><summary>Edition details</summary>'
                   + (f'<ul class="horizon-facts">{"".join(facts)}</ul>' if facts else '')
                   + (f'<h4>Related publications</h4><ul class="horizon-papers">{"".join(related)}</ul>' if related else '')
                   + '</details>' if facts or related else '')
                + '</section>')

    def current(row):
        point = timing(row["timing"])
        end = timing(row["end"]) if "end" in row else None
        if isinstance(point, datetime):
            return end > now if end is not None else point >= now
        day = (now - timedelta(hours=12)).date() if row["timing"].get("basis") else today
        return end > day if end is not None else point >= day

    upcoming = sorted(((edition, row) for edition in active for row in edition["milestones"]
                       if row["status"] == "scheduled" and current(row)), key=lambda item: key(item[1]))
    summary = (f'Next · {escape(label(upcoming[0][0]))} · {escape(upcoming[0][1]["title"])} · {window_markup(upcoming[0][1])}'
               if upcoming else ('Official milestones pending' if active else 'No editions selected for schedule tracking'))
    controls = ('<label class="horizon-zone" hidden>Time zone <select><option value="official">Official</option>'
                '<option value="kst">KST</option></select></label>') if active else ''
    lanes = "".join(map(edition_card, active))
    history = "".join(edition_card(edition, past=True) for edition in sorted(archive, key=lambda row: -row["year"]))
    return (f'<details id="academic-horizon"><summary><strong>Academic Horizon</strong> · <span class="horizon-next">{summary}</span></summary>'
            '<p>Public conference schedules. Tracking does not indicate a CMLab submission.</p>' + controls
            + (f'<div class="horizon-chart" hidden></div><ol class="horizon-mobile" hidden></ol><div class="horizon-lanes">{lanes}</div>'
               if lanes else '<p>Schedules appear here when a tracking edition and its official dates are confirmed.</p>')
            + policy_comparisons(conferences, editions)
            + (f'<details><summary>Conference archive</summary>{history}</details>' if history else '')
            + '</details>')
