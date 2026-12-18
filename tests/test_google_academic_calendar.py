import io
import json
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from scripts.google_academic_calendar import (CalendarAdapter, CalendarError, Transport,
    approval_digest, event_id, event_payload, preview_details, signature)

ROOT = Path(__file__).resolve().parents[1] / "data"
NOW = datetime.fromisoformat("2026-12-18T00:00:00+00:00")
KEY = "iclr-2027/main/conference"


class MockCalendar:
    def __init__(self, rows=(), older=None):
        self.rows = list(rows)
        self.older = older
        self.calls = []

    def request(self, method, path, **options):
        self.calls.append((method, path, options))
        if method != "GET":
            return None
        if path.startswith("users/"):
            return {"id": "private-test", "accessRole": "owner", "timeZone": "Asia/Seoul"}
        if path.endswith("/events"):
            if options["query"].get("pageToken") == "next":
                return {"items": self.rows}
            return {"items": [], "nextPageToken": "next"}
        if self.older:
            return self.older
        raise CalendarError(404)


class CalendarAdapterTests(unittest.TestCase):
    def setUp(self):
        events, details = preview_details(ROOT, preview=True)
        self.desired, self.context = {KEY: events[KEY]}, {KEY: details[KEY]}

    def test_provider_pagination_and_manual_legacy_conflict(self):
        t = MockCalendar([dict(id="unowned", summary="ICLR’27 annual meeting",
                               start={"date": "2027-04-26"}, end={"date": "2027-05-01"})])
        ops = CalendarAdapter(t, "private-test").plan(self.desired, self.context, NOW)
        self.assertEqual([r["action"] for r in ops], ["conflict"])
        self.assertNotIn("unowned", json.dumps(ops))
        self.assertTrue(all(method == "GET" for method, _, _ in t.calls))

    def test_create_and_idempotent_read_normalizes_provider_dates(self):
        t = MockCalendar()
        adapter = CalendarAdapter(t, "private-test")
        op, = adapter.plan(self.desired, self.context, NOW)
        self.assertEqual(op["action"], "create")
        payload = op["payload"]
        self.assertRegex(payload["id"], r"^[0-9a-v]{52}$")
        self.assertEqual(payload["id"], event_id(KEY))
        self.assertEqual(payload["end"], {"date": "2027-04-29"})
        self.assertEqual(payload["reminders"], {"useDefault": True})
        t.rows = [dict(payload, etag="v1")]
        self.assertEqual(adapter.plan(self.desired, self.context, NOW), [])
        t.rows[0]["summary"] = "Manually changed title"
        self.assertEqual(adapter.plan(self.desired, self.context, NOW)[0]["action"], "conflict")

    def test_past_managed_lookup_prevents_create_and_write_gate(self):
        p = event_payload(KEY, dict(self.desired[KEY], start="2026-01-01", end="2026-01-02"), self.context[KEY], 1)
        p.update(id=event_id(KEY), etag="past",
                 extendedProperties={"private": {"cmlabOwner": "cmlab-academic-horizon-v1", "cmlabMilestone": KEY,
                                                   "cmlabSignature": signature(p), "cmlabRevision": "0"}})
        t = MockCalendar(older=p)
        adapter = CalendarAdapter(t, "private-test")
        self.assertEqual(adapter.plan(self.desired, self.context, NOW), [])
        with self.assertRaises(CalendarError):
            adapter.apply(ROOT, None)
        self.assertFalse(any(method != "GET" for method, _, _ in t.calls))

    def test_revision_update_cancellation_and_precondition(self):
        t = MockCalendar()
        adapter = CalendarAdapter(t, "private-test")
        payload = adapter.plan(self.desired, self.context, NOW)[0]["payload"]
        t.rows = [dict(payload, etag='"v1"')]
        changed = {KEY: dict(self.desired[KEY], revision=1, end="2027-04-30")}
        operation, = adapter.plan(changed, self.context, NOW)
        self.assertEqual((operation["action"], operation["etag"]), ("update", '"v1"'))
        self.assertNotIn("reminders", operation["payload"])
        cancelled, = adapter.plan({KEY: dict(changed[KEY], cancelled=True)}, self.context, NOW)
        self.assertEqual((cancelled["action"], cancelled["etag"]), ("delete", '"v1"'))
        self.assertNotEqual(approval_digest(ROOT, "private-test", [operation]),
                            approval_digest(ROOT, "other-target", [operation]))

    def test_explicit_approved_plan_mutates_only_future_managed_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            shutil.copy(ROOT / "conferences.json", data)
            editions = json.loads((ROOT / "conference-editions.json").read_text())
            target = next(e for e in editions["records"] if e["id"] == "iclr-2027")
            next(m for m in target["milestones"] if m["id"] == "conference")["calendar"] = True
            (data / "conference-editions.json").write_text(json.dumps(editions))
            transport = MockCalendar()
            adapter = CalendarAdapter(transport, "private-test")
            with patch("scripts.google_academic_calendar.datetime", wraps=datetime) as clock:
                clock.now.return_value = NOW
                with self.assertRaisesRegex(CalendarError, "snapshot drift"):
                    adapter.apply(data, "wrong-digest", enable_writes=True, target_and_acl_reviewed=True)
                desired, context = preview_details(data, preview=False)
                actions = adapter.plan(desired, context, NOW)
                approved = approval_digest(data, "private-test", actions)
                self.assertEqual(adapter.apply(data, approved, enable_writes=True,
                                               target_and_acl_reviewed=True), [KEY])
            writes = [call for call in transport.calls if call[0] != "GET"]
            self.assertEqual(len(writes), 1)
            self.assertEqual(writes[0][0], "POST")
            self.assertEqual(writes[0][2]["query"], {"sendUpdates": "none"})

    def test_transport_is_conditional_and_read_retries_only(self):
        requests = []

        def open_url(request, timeout):
            requests.append(request)
            if len(requests) == 1:
                raise HTTPError(request.full_url, 429, "", {}, None)
            if request.method == "PATCH":
                raise HTTPError(request.full_url, 412, "", {}, None)
            return io.BytesIO(b'{"items": []}')

        transport = Transport("fake", open_url, lambda _: None)
        self.assertEqual(transport.request("GET", "calendars/test/events"), {"items": []})
        with self.assertRaisesRegex(CalendarError, "412"):
            transport.request("PATCH", "calendars/test/events/id", payload={"summary": "test"}, etag='"v1"')
        self.assertEqual(len(requests), 3)
        self.assertEqual(requests[-1].get_header("If-match"), '"v1"')
