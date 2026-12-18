"""Offline public ICS projection and reconciliation. No provider credentials or network."""
import argparse
import json
import re
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    from .academic_registry import load, timing
except ImportError:
    from academic_registry import load, timing


CALENDAR_ZONE = ZoneInfo("Asia/Seoul")


def project(conferences, editions, *, preview=False):
    events = {}
    for edition in editions.values():
        if not edition["tracking"]:
            continue
        sources = {row["id"]: row for row in edition["evidence"]}
        for row in edition["milestones"]:
            if not (row["calendar"] or (preview and row.get("preview_calendar"))):
                continue
            source = sources.get(row["evidence"])
            if not source or source["status"] != "verified" or source.get("track") != row.get("track"):
                continue
            identifier = f'{edition["id"]}/{row.get("track") or "edition"}/{row["id"]}'
            start = timing(row["timing"])
            timed = isinstance(start, datetime)
            events[identifier] = {
                "title": f'[{conferences[edition["conference_id"]]["abbreviation"]} {edition["year"]}] {row["title"]}',
                "start": start.isoformat(), "timed": timed, "source": source["url"],
                "revision": row["revision"], "revised_at": row["revised_at"],
                **({"basis": row["timing"]["basis"]} if "basis" in row["timing"] else {}),
                **({"end": timing(row["end"]).isoformat()} if "end" in row else {}), "cancelled": row["status"] == "cancelled",
            }
    return events


def aware_instant(value):
    if value.utcoffset() is None:
        raise ValueError("Calendar instants require an explicit UTC offset")
    return value.astimezone(timezone.utc)


def event_window(event):
    """Return UTC start and exclusive end; a point deadline has no end."""
    if event["timed"]:
        start = aware_instant(datetime.fromisoformat(event["start"]))
        end = aware_instant(datetime.fromisoformat(event["end"])) if "end" in event else None
        return start, end
    day = date.fromisoformat(event["start"])
    end_day = date.fromisoformat(event["end"]) if "end" in event else day + timedelta(days=1)
    zone = timezone(-timedelta(hours=12)) if event.get("basis") == "AoE" else CALENDAR_ZONE
    return (datetime.combine(day, time.min, zone).astimezone(timezone.utc),
            datetime.combine(end_day, time.min, zone).astimezone(timezone.utc))


def is_current(event, now):
    start, end = event_window(event)
    return end > now if end is not None else start >= now


def calendar_title(event):
    return tuple(re.findall(r"[^\W_]+", event["title"].casefold()))


def calendar_days(event):
    start, end = event_window({**event, "basis": None} if not event["timed"] else event)
    last = end - timedelta(microseconds=1) if end is not None else start
    return start.astimezone(CALENDAR_ZONE).date(), last.astimezone(CALENDAR_ZONE).date()


def manual_conflict(target, manual):
    """Flag matching titles or venue-labeled legacy events on overlapping dates."""
    start, end = calendar_days(target)
    title = calendar_title(target)
    venue = re.match(r"^\[([a-z]+) [0-9]{4}\]", target["title"], re.IGNORECASE)
    for event in manual:
        other_title = calendar_title(event)
        same_venue = venue and re.search(
            rf"(?<![a-z]){re.escape(venue[1])}(?:['’]?[0-9]{{2,4}})?(?![a-z0-9])",
            event["title"], re.IGNORECASE)
        if other_title == title or same_venue:
            other_start, other_end = calendar_days(event)
            if start <= other_end and other_start <= end:
                return True
    return False


def reconcile(desired, managed, *, manual=(), now=None):
    """Plan changes only within the live window and for verified managed rows."""
    now = aware_instant(now if now is not None else datetime.now(timezone.utc))
    manual = tuple(event for event in manual if not event.get("cancelled") and is_current(event, now))
    for key, target in sorted(desired.items()):
        current = managed.get(key)
        if not is_current(target, now) or (current is not None and not is_current(current, now)):
            continue
        if target["cancelled"]:
            if current is not None:
                yield {"action": "delete", "id": key}
        elif current is None and manual_conflict(target, manual):
            yield {"action": "conflict", "id": key, "reason": "potential manual duplicate"}
        elif current != target:
            yield {"action": "create" if current is None else "update", "id": key, "event": target}


def ics_escape(value):
    return value.replace("\\", "\\\\").replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n").replace(";", "\\;").replace(",", "\\,")


def fold(line):
    used = 0
    result = ""
    for character in line:
        size = len(character.encode("utf-8"))
        if used + size > 75:
            result += "\r\n "
            used = 1
        result += character
        used += size
    return result


def utc_ics(value):
    return aware_instant(datetime.fromisoformat(value)).strftime("%Y%m%dT%H%M%SZ")


def ics(events):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//CMLab//Academic Horizon//EN"]
    for key, event in sorted(events.items()):
        if event["cancelled"]:
            continue
        stamp = utc_ics(event["revised_at"])
        lines += ["BEGIN:VEVENT", f"UID:{key}@cmlab-korea.github.io", f"DTSTAMP:{stamp}",
                  f'SEQUENCE:{event["revision"]}', f'SUMMARY:{ics_escape(event["title"])}',
                  f'URL:{event["source"]}']
        if event["timed"]:
            lines.append(f'DTSTART:{utc_ics(event["start"])}')
            if "end" in event:
                lines.append(f'DTEND:{utc_ics(event["end"])}')
        else:
            start = date.fromisoformat(event["start"])
            end = date.fromisoformat(event["end"]) if "end" in event else start + timedelta(days=1)
            lines += [start.strftime("DTSTART;VALUE=DATE:%Y%m%d"),
                      end.strftime("DTEND;VALUE=DATE:%Y%m%d")]
        lines.append("END:VEVENT")
    return "\r\n".join(map(fold, [*lines, "END:VCALENDAR"])) + "\r\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path(__file__).resolve().parents[1] / "data")
    parser.add_argument("--managed", type=Path, help="Local mock snapshot of verified managed events only")
    parser.add_argument("--manual", type=Path, help="Private mock snapshot of unowned events for conflict detection")
    parser.add_argument("--preview", action="store_true", help="Include PI review candidates in the offline plan only")
    parser.add_argument("--format", choices=["ics", "plan"], default="plan")
    args = parser.parse_args()
    if args.preview and args.format != "plan":
        parser.error("Preview candidates are for dry-run plans only")
    desired = project(*load(args.data), preview=args.preview)
    now = datetime.now(timezone.utc)
    if args.format == "ics":
        if args.managed or args.manual:
            parser.error("Use plan format to compare against Calendar snapshots")
        print(ics({key: event for key, event in desired.items() if is_current(event, now)}), end="")
    else:
        managed = json.loads(args.managed.read_text()) if args.managed else {}
        manual = json.loads(args.manual.read_text()) if args.manual else []
        print(json.dumps(list(reconcile(desired, managed, manual=manual, now=now)),
                         ensure_ascii=False, indent=2))
