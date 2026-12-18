"""Offline public ICS projection and reconciliation. No provider credentials or network."""
import argparse
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

try:
    from .academic_registry import load, timing
except ImportError:
    from academic_registry import load, timing


def project(conferences, editions):
    events = {}
    for edition in editions.values():
        if not edition["tracking"]:
            continue
        sources = {row["id"]: row["url"] for row in edition["evidence"]}
        for row in edition["milestones"]:
            if not row["calendar"]:
                continue
            identifier = f'{edition["id"]}/{row.get("track") or "edition"}/{row["id"]}'
            start = timing(row["timing"])
            timed = isinstance(start, datetime)
            events[identifier] = {
                "title": f'{conferences[edition["conference_id"]]["abbreviation"]} {edition["year"]} · {row["title"]}',
                "start": start.isoformat(), "timed": timed, "source": sources[row["evidence"]],
                "revision": row["revision"], "revised_at": row["revised_at"],
                **({"end": timing(row["end"]).isoformat()} if "end" in row else {}), "cancelled": row["status"] == "cancelled",
            }
    return events


def reconcile(desired, managed):
    """The caller passes only events with verified ownership; omitted events stay intact."""
    for key, target in sorted(desired.items()):
        current = managed.get(key)
        if target["cancelled"]:
            if current is not None:
                yield {"action": "delete", "id": key}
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
    instant = datetime.fromisoformat(value)
    if instant.utcoffset() is None:
        raise ValueError("ICS timestamps require an explicit UTC offset")
    return instant.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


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
    parser.add_argument("--format", choices=["ics", "plan"], default="plan")
    args = parser.parse_args()
    desired = project(*load(args.data))
    if args.format == "ics":
        print(ics(desired), end="")
    else:
        print(json.dumps(list(reconcile(desired, json.loads(args.managed.read_text()) if args.managed else {})),
                         ensure_ascii=False, indent=2))
