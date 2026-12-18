"""Validate the public conference registry and project its approved facts."""
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

SLUG = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")


def fields(row, allowed):
    if not isinstance(row, dict) or row.keys() - set(allowed.split()):
        raise ValueError("Unexpected field in public academic registry")


def indexed(rows):
    result = {}
    for row in rows:
        key = row["id"]
        if not SLUG.fullmatch(key) or key in result:
            raise ValueError(f"Invalid or duplicate ID: {key}")
        result[key] = row
    return result


def public_url(value):
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Expected a public HTTPS source")


def timing(row):
    fields(row, "date local zone fold basis")
    if "date" in row:
        if row.keys() - {"date", "basis"} or ("basis" in row and row["basis"] != "AoE"):
            raise ValueError("Date-only milestones cannot carry time metadata")
        return date.fromisoformat(row["date"])
    if "basis" in row:
        raise ValueError("Date basis applies only to date labels")
    local = datetime.fromisoformat(row["local"])
    if local.tzinfo:
        raise ValueError("Specify local wall time and zone separately")
    zone = timezone(-timedelta(hours=12)) if row["zone"] == "AoE" else ZoneInfo(row["zone"])
    candidates = {i: local.replace(tzinfo=zone, fold=i).astimezone(timezone.utc) for i in (0, 1)}
    candidates = {i: instant for i, instant in candidates.items()
                  if instant.astimezone(zone).replace(tzinfo=None) == local}
    if not candidates or (len(set(candidates.values())) > 1 and "fold" not in row):
        raise ValueError("Nonexistent or ambiguous local time")
    return candidates[row.get("fold", 0)]


def records(path):
    result = json.loads(path.read_text())
    fields(result, "schema_version records")
    if result["schema_version"] != 1:
        raise ValueError("Unsupported registry version")
    return indexed(result["records"])


def load(data, papers=()):
    conferences = records(data / "conferences.json")
    editions = records(data / "conference-editions.json")
    for row in conferences.values():
        fields(row, "id name abbreviation aliases url")
        public_url(row["url"])
    for edition in editions.values():
        fields(edition, "id conference_id year url location end tracking archive tracks milestones policies evidence statistics")
        conference = edition["conference_id"]
        if conference not in conferences or edition["id"] != f'{conference}-{edition["year"]}':
            raise ValueError("Invalid edition identity")
        if any(type(edition[flag]) is not bool for flag in ("tracking", "archive")):
            raise ValueError("Tracking and archive require explicit booleans")
        if "url" in edition:
            public_url(edition["url"])
        if "end" in edition:
            date.fromisoformat(edition["end"])
        tracks = indexed(edition["tracks"])
        for track in tracks.values():
            fields(track, "id name")
        evidence = indexed(edition["evidence"])
        for source in evidence.values():
            fields(source, "id url kind status checked_on track definition supersedes")
            public_url(source["url"])
            date.fromisoformat(source["checked_on"])
            if source["status"] not in {"verified", "pending", "conflicting"}:
                raise ValueError("Invalid evidence status")
            if source.get("track") is not None and source["track"] not in tracks:
                raise ValueError("Unknown evidence track")
            if source.get("supersedes") is not None and source["supersedes"] not in evidence:
                raise ValueError("Unknown evidence revision")
        for group, keys in (
            ("milestones", "id title track evidence timing end status calendar preview_calendar revision revised_at"),
            ("policies", "id topic track evidence summary comparisons"),
            ("statistics", "id label track evidence numerator denominator definition method"),
        ):
            for row in indexed(edition[group]).values():
                fields(row, keys)
                source = evidence[row["evidence"]]
                if source["status"] != "verified" or source.get("track") != row.get("track"):
                    raise ValueError("Unverified or out-of-scope public fact")
                if row.get("track") is not None and row["track"] not in tracks:
                    raise ValueError("Unknown track")
                if group == "milestones":
                    start = timing(row["timing"])
                    if "end" in row:
                        end = timing(row["end"])
                        if type(end) is not type(start) or end <= start or row["timing"].get("basis") != row["end"].get("basis"):
                            raise ValueError("Milestone end must follow start at the same precision")
                    if "preview_calendar" in row and type(row["preview_calendar"]) is not bool:
                        raise ValueError("Calendar preview requires a boolean")
                    if row.get("calendar") or row.get("preview_calendar") or "revised_at" in row:
                        if datetime.fromisoformat(row["revised_at"]).utcoffset() is None:
                            raise ValueError("Calendar approval requires an offset-aware revision timestamp")
                    if row["status"] not in {"scheduled", "cancelled"} or type(row["calendar"]) is not bool or type(row["revision"]) is not int or row["revision"] < 0:
                        raise ValueError("Invalid milestone lifecycle")
                if group == "statistics":
                    n, d = row["numerator"], row["denominator"]
                    if row.get("track") is None or type(n) is not int or type(d) is not int or not 0 <= n <= d or not d or not row["definition"] or row["method"] not in {"official", "calculated"}:
                        raise ValueError("Invalid statistics cohort")
    for edition in editions.values():
        for policy in edition["policies"]:
            seen = set()
            for review in policy.get("comparisons", []):
                fields(review, "edition_id policy_id result")
                target_id = review["edition_id"], review["policy_id"]
                target = indexed(editions[target_id[0]]["policies"])[target_id[1]]
                if (target_id in seen or target_id[0] == edition["id"]
                        or target["topic"] != policy["topic"]
                        or target.get("track") != policy.get("track")
                        or review["result"] not in {"changed", "unchanged"}):
                    raise ValueError("Invalid policy comparison")
                seen.add(target_id)
    for paper in papers:
        key = paper.get("conference_edition_id")
        track = paper.get("conference_track_id")
        if key is None and track is None:
            continue
        edition = editions[key]
        conference = conferences[edition["conference_id"]]
        if (paper["type"] != "Conference" or paper["year"] != edition["year"]
                or paper["venue_short"].split("'")[0].casefold() != conference["abbreviation"].casefold()
                or (track and track not in indexed(edition["tracks"]))):
            raise ValueError(f'Invalid conference reference: paper {paper["id"]}')
    return conferences, editions


if __name__ == "__main__":
    data = Path(__file__).resolve().parents[1] / "data"
    load(data, json.loads((data / "publications.json").read_text()))
