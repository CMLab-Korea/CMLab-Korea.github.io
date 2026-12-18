"""Google Calendar v3 transport for Academic Horizon. CLI is read-only."""
import argparse
from base64 import b32hexencode
from collections import Counter
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

try:
    from .academic_registry import load
    from .export_academic_calendar import event_window, project, reconcile
except ImportError:
    from academic_registry import load
    from export_academic_calendar import event_window, project, reconcile

ROOT = Path(__file__).resolve().parents[1]
OWNER = "cmlab-academic-horizon-v1"


class CalendarError(RuntimeError):
    """Provider failures omit request URLs and bodies containing private data."""

    def __init__(self, status):
        self.status = status
        super().__init__(f"Calendar operation stopped ({status}); obtain a fresh dry-run")


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def event_id(key):
    return b32hexencode(sha256(f"{OWNER}/{key}".encode()).digest()).decode().lower().rstrip("=")


class Transport:
    def __init__(self, token, open_url=urlopen, pause=time.sleep):
        self.token = token
        self.open_url = open_url
        self.pause = pause

    def request(self, method, path, *, query=None, payload=None, etag=None):
        url = "https://www.googleapis.com/calendar/v3/" + path
        if query:
            url += "?" + urlencode(query)
        headers = {"Authorization": "Bearer " + self.token, "Accept": "application/json"}
        body = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(payload).encode()
        if etag is not None:
            headers["If-Match"] = etag
        for attempt in range(3):
            try:
                with self.open_url(Request(url, body, headers, method=method), timeout=15) as reply:
                    raw = reply.read()
                    return json.loads(raw) if raw else None
            except HTTPError as exc:
                if method != "GET" or exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                    raise CalendarError(exc.code) from None
            except (URLError, TimeoutError):
                if method != "GET" or attempt == 2:
                    raise CalendarError("transport") from None
            self.pause(2 ** attempt)


def preview_details(data, *, preview):
    conferences, editions = load(data)
    desired = project(conferences, editions, preview=preview)
    context = {}
    for edition in editions.values():
        sources = {s["id"]: s for s in edition["evidence"]}
        for row in edition["milestones"]:
            key = f'{edition["id"]}/{row.get("track") or "edition"}/{row["id"]}'
            if key not in desired:
                continue
            evidence = sources[row["evidence"]]
            policies = [f'{p["topic"]}: {p["summary"]} ({sources[p["evidence"]]["url"]})'
                        for p in edition["policies"] if p.get("track") in (None, row.get("track"))]
            timing = row["timing"]
            official = timing.get("date") or f'{timing["local"]} ({timing["zone"]})'
            if "end" in row:
                end = row["end"]
                official += " to " + (end.get("date") or f'{end["local"]} ({end["zone"]})') + " (exclusive end)"
            context[key] = {
                "official": official + (" (AoE date label, no exact cutoff)" if timing.get("basis") else ""),
                "checked_on": evidence["checked_on"], "location": edition.get("location"),
                "url": edition.get("url") or conferences[edition["conference_id"]]["url"],
                "policies": policies,
            }
    return desired, context


def event_payload(key, event, context, duration):
    description = [f"Milestone: {key}", f"Official: {context['official']}"]
    if event["timed"]:
        start, end = event_window(event)
        end = end or start + timedelta(minutes=duration)
        dates = {"start": {"dateTime": start.isoformat()}, "end": {"dateTime": end.isoformat()}}
        description += [f"KST start: {start.astimezone(ZoneInfo('Asia/Seoul')).isoformat()}"]
        if "end" in event:
            description += [f"KST end: {end.astimezone(ZoneInfo('Asia/Seoul')).isoformat()}"]
        else:
            description += [f"{duration}-minute display duration; start is the exact cutoff."]
    else:
        end = event.get("end") or (datetime.fromisoformat(event["start"]).date() + timedelta(days=1)).isoformat()
        dates = {"start": {"date": event["start"]}, "end": {"date": end}}
    if context.get("location"):
        description.append(f"Location: {context['location']}")
    description += [f"Edition: {context['url']}", f"Evidence: {event['source']} (checked {context['checked_on']})",
                    *context["policies"], "https://cmlab-korea.github.io/publications.html#academic-horizon"]
    return {"summary": event["title"], "description": "\n".join(description), **dates}


def normalized_dates(event):
    def normalize(value):
        if "date" in value:
            return value["date"]
        parsed = datetime.fromisoformat(value["dateTime"])
        if parsed.utcoffset() is None:
            raise CalendarError("ambiguous provider time")
        return parsed.astimezone(timezone.utc).isoformat()
    return normalize(event["start"]), normalize(event["end"])


def signature(payload):
    return digest([payload.get("summary"), payload.get("description"), *normalized_dates(payload)])


class CalendarAdapter:
    def __init__(self, transport, calendar_id, duration=1):
        if not calendar_id or calendar_id == "primary" or duration < 1:
            raise CalendarError("explicit secondary target and positive duration required")
        self.transport = transport
        self.target = calendar_id
        self.duration = duration
        self.path = "calendars/" + quote(calendar_id, safe="") + "/events"

    def snapshot(self, now, desired):
        target = self.transport.request("GET", "users/me/calendarList/" + quote(self.target, safe=""))
        if (target.get("id") != self.target or target.get("accessRole") != "owner"
                or target.get("timeZone") != "Asia/Seoul" or target.get("primary")):
            raise CalendarError("target ownership or timezone")
        last = max((end or start for start, end in map(event_window, desired.values())), default=now)
        query = {"maxResults": 2500, "singleEvents": "true", "showDeleted": "false",
                 "timeMin": (now - timedelta(days=2)).isoformat(),
                 "timeMax": (max(now, last) + timedelta(days=2)).isoformat()}
        events, tokens = [], set()
        while True:
            page = self.transport.request("GET", self.path, query=query)
            events.extend(page["items"])
            token = page.get("nextPageToken")
            if not token:
                break
            if token in tokens:
                raise CalendarError("repeated page token")
            tokens.add(token)
            query["pageToken"] = token
        ids = {event["id"] for event in events}
        for key in desired:
            identifier = event_id(key)
            if identifier not in ids:
                try:
                    events.append(self.transport.request("GET", self.path + "/" + identifier))
                except CalendarError as error:
                    if error.status not in (404, 410):
                        raise
        return events

    def plan(self, desired, context, now):
        managed, manual, provider, protected = {}, [], {}, set()
        identifiers = {event_id(key): key for key in desired}
        for event in self.snapshot(now, desired):
            if event.get("status") == "cancelled":
                if event["id"] in identifiers:
                    protected.add(identifiers[event["id"]])
                continue
            props = event.get("extendedProperties", {}).get("private", {})
            key = props.get("cmlabMilestone")
            if (key in desired and props.get("cmlabOwner") == OWNER
                    and event.get("id") == event_id(key) and not event.get("recurringEventId")
                    and event.get("etag") and props.get("cmlabSignature") == signature(event)):
                if key in provider:
                    raise CalendarError("duplicate ownership marker")
                provider[key] = event
                payload = event_payload(key, desired[key], context[key], self.duration)
                if signature(payload) == signature(event) and props.get("cmlabRevision") == str(desired[key]["revision"]):
                    managed[key] = desired[key]
                else:
                    start, end = normalized_dates(event)
                    managed[key] = {"start": start, "timed": "dateTime" in event["start"]}
                    if props.get("cmlabPoint") != "1":
                        managed[key]["end"] = end
                    if props.get("cmlabBasis") == "AoE":
                        managed[key]["basis"] = "AoE"
            else:
                if key in desired or event.get("id") in identifiers:
                    protected.add(identifiers.get(event["id"], key))
                if "start" in event and "end" in event:
                    start, end = normalized_dates(event)
                    manual.append({"title": event.get("summary") or "", "start": start, "end": end,
                                   "timed": "dateTime" in event["start"]})
        actions = list(reconcile(desired, managed, manual=manual, now=now))
        for row in actions:
            key = row["id"]
            current = provider.get(key)
            if key in protected or (current and int(current["extendedProperties"]["private"].get("cmlabRevision", "-1")) > desired[key]["revision"]):
                row.clear()
                row.update(action="conflict", id=key, reason="ownership, provider edits or revision mismatch")
                continue
            if current:
                row["etag"] = current["etag"]
            if row["action"] in ("create", "update"):
                payload = event_payload(key, desired[key], context[key], self.duration)
                private = dict(current.get("extendedProperties", {}).get("private", {})) if current else {}
                private.update(cmlabOwner=OWNER, cmlabMilestone=key, cmlabSignature=signature(payload),
                               cmlabRevision=str(desired[key]["revision"]),
                               cmlabPoint="1" if desired[key]["timed"] and "end" not in desired[key] else "0",
                               cmlabBasis=desired[key].get("basis", ""))
                payload["extendedProperties"] = {"private": private}
                if not current:
                    payload.update(id=event_id(key), reminders={"useDefault": True})
                row["payload"] = payload
        return actions

    def apply(self, data, approved_digest, *, enable_writes=False, target_and_acl_reviewed=False):
        """Future private runner only. No write command, cron or OAuth flow is exposed."""
        if not enable_writes or not target_and_acl_reviewed or not approved_digest:
            raise CalendarError("missing explicit write and target approval")
        desired, context = preview_details(data, preview=False)
        actions = self.plan(desired, context, datetime.now(timezone.utc))
        if approved_digest != approval_digest(data, self.target, actions) or any(r["action"] == "conflict" for r in actions):
            raise CalendarError("approved snapshot drift")
        completed = []
        for row in actions:
            action, key = row["action"], row["id"]
            # A conflict, timeout or partial batch stops here. Re-read before attempting further writes.
            try:
                self.transport.request({"create": "POST", "update": "PATCH", "delete": "DELETE"}[action],
                                       self.path if action == "create" else self.path + "/" + event_id(key),
                                       query={"sendUpdates": "none"}, payload=row.get("payload"), etag=row.get("etag"))
            except CalendarError as error:
                error.completed = tuple(completed)
                raise
            completed.append(key)
        return completed


def approval_digest(data, target, actions):
    versions = [sha256((data / name).read_bytes()).hexdigest()
                for name in ("conferences.json", "conference-editions.json")]
    return digest([target, versions, actions])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--live-read", action="store_true", help="Use an already authorized private read-only token")
    args = parser.parse_args()
    desired, context = preview_details(args.data, preview=True)
    now = datetime.now(timezone.utc)
    if args.live_read:
        adapter = CalendarAdapter(Transport(os.environ["CMLAB_CALENDAR_READ_TOKEN"]),
                                  os.environ["CMLAB_CALENDAR_ID"])
        actions = adapter.plan(desired, context, now)
    else:
        actions = list(reconcile(desired, {}, now=now))
    print(json.dumps({"mode": "live-read" if args.live_read else "offline-preview",
                      "counts": Counter(row["action"] for row in actions),
                      "milestones": [{**{k: row[k] for k in ("id", "action")},
                                      "candidate": desired[row["id"]], "source": context[row["id"]]}
                                     for row in actions]}, ensure_ascii=False, indent=2))
