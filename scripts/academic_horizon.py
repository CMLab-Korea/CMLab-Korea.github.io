"""Render the static baseline of the Publications academic section."""
from datetime import date, datetime, timezone
from html import escape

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


def horizon(conferences, editions, papers, today=None):
    today = today or date.today()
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

    def edition_card(edition):
        evidence = {row["id"]: row for row in edition["evidence"]}
        milestones = []
        for row in sorted(edition["milestones"], key=key):
            when = row["timing"]
            official = when.get("date") or f'{when.get("local")} ({when.get("zone")})'
            status = " · Cancelled" if row["status"] == "cancelled" else ""
            url = escape(evidence[row["evidence"]]["url"], quote=True)
            milestones.append(f'<li data-order="{key(row)}"><a href="{url}">{escape(row["title"])}</a>'
                              f' · <time datetime="{key(row)}">{escape(official)}</time>{status}</li>')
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
                         f'{row["numerator"]/row["denominator"]:.1%} ({row["method"]})'
                         f' · {escape(row["definition"])}</li>')
        for row in edition["policies"]:
            url = escape(evidence[row["evidence"]]["url"], quote=True)
            facts.append(f'<li><a href="{url}">{escape(row["topic"])}</a> · '
                         f'{escape(row.get("track") or "Edition-wide")} · {escape(row["summary"])}</li>')
        return (f'<section id="edition-{edition["id"]}"><h3>{label(edition)}</h3>'
                f'<p><a href="{escape(edition.get("url", source), quote=True)}">Official conference site</a>'
                f'{(" · " + escape(edition["location"])) if edition.get("location") else ""}</p>'
                + (f'<ol class="horizon-milestones">{"".join(milestones)}</ol>' if milestones else '<p>Official milestones pending.</p>')
                + (f'<ul class="horizon-facts">{"".join(facts)}</ul>' if facts else '')
                + (f'<h4>Related publications</h4><ul>{"".join(related)}</ul>' if related else '')
                + '</section>')

    upcoming = sorted((row for edition in active for row in edition["milestones"]
                       if row["status"] == "scheduled"
                       and (timing(row["timing"]) >= datetime.now(timezone.utc)
                            if isinstance(timing(row["timing"]), datetime)
                            else timing(row["timing"]) >= today)), key=key)
    summary = (f'Next · {escape(upcoming[0]["title"])} · {escape(key(upcoming[0]))}'
               if upcoming else 'No confirmed upcoming milestones')
    controls = ('<label class="horizon-zone" hidden>Time zone <select><option value="official">Official</option>'
                '<option value="kst">KST</option></select></label>') if active else ''
    lanes = "".join(map(edition_card, active))
    history = "".join(map(edition_card, sorted(archive, key=lambda row: -row["year"])))
    return (f'<details id="academic-horizon"><summary><strong>Academic Horizon</strong> · {summary}</summary>'
            '<p>Public conference information and deadlines.</p>' + controls
            + (f'<div class="horizon-lanes">{lanes}</div><ol class="horizon-mobile" hidden></ol>'
               if lanes else '<p>No editions are currently scheduled for tracking.</p>')
            + (f'<details><summary>Conference archive</summary>{history}</details>' if history else '')
            + '</details>')
