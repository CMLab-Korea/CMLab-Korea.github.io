import json
import tempfile
import unittest
from copy import deepcopy
from datetime import date, datetime
from pathlib import Path

from scripts.academic_horizon import horizon, policy_comparisons
from scripts.academic_registry import load, timing
from scripts.export_academic_calendar import ics, is_current, project, reconcile

ROOT = Path(__file__).resolve().parents[1]


class AcademicHorizonTests(unittest.TestCase):
    def test_catalog_references_and_default_public_projection(self):
        data = ROOT / "data"
        papers = json.loads((data / "publications.json").read_text())
        conferences, editions = load(data, papers)
        self.assertTrue(all(p.get("conference_edition_id") for p in papers if p["type"] == "Conference"))
        findings = next(p for p in papers if "Findings" in p["venue"])
        self.assertEqual(findings["conference_track_id"], "findings")
        markup = horizon(conferences, editions, papers, now=datetime.fromisoformat("2026-12-18T00:00:00Z"))
        self.assertIn('<details id="academic-horizon">', markup)
        self.assertIn('22 Jan 2027 · 07:00 KST</time>', markup)
        self.assertIn('class="horizon-next-label">SIGGRAPH 2027 · Technical Papers Submission Form Deadline', markup)
        self.assertIn('value="kst" selected', markup)
        self.assertNotIn("Tracking does not indicate", markup)
        self.assertIn("Sydney main site · Paris and Atlanta satellites", markup)
        paper = next(row for row in papers if row["short"] == "MotionGrounder")
        self.assertIn(f'href="#paper-{paper["id"]}"><span class="record-number record-conference">'
                      f'{paper["catalog_number"]}</span><span><span class="paper-nickname">MotionGrounder</span>', markup)
        self.assertIn('data-order="2027-04-26" data-day="2027-04-26" data-kind="meeting" '
                      'data-end="2027-04-29" data-end-day="2027-04-29"', markup)
        self.assertEqual(project(conferences, editions), {})
        self.assertEqual({e["id"] for e in editions.values() if e["tracking"]},
                         {"siggraph-2027", "cvpr-2027", "iccv-2027", "iclr-2027"})
        self.assertEqual(sum(e["archive"] for e in editions.values()), 12)
        candidates = project(conferences, editions, preview=True)
        self.assertEqual(len(candidates), 20)
        deadline = candidates["siggraph-2027/technical-papers/form"]
        self.assertEqual(deadline["start"], "2027-01-21T22:00:00+00:00")
        rebuttal = candidates["cvpr-2027/main/rebuttal"]
        self.assertEqual((rebuttal["start"], rebuttal["end"], rebuttal["basis"]),
                         ("2027-01-25", "2027-02-02", "AoE"))
        self.assertFalse(rebuttal["timed"])
        popover = editions[findings["conference_edition_id"]]["statistics"]
        self.assertFalse(any(stat["track"] == "findings" for stat in popover))

    def test_timezone_and_date_precision(self):
        self.assertEqual(timing({"local": "2027-02-01T23:59", "zone": "AoE"}).isoformat(),
                         "2027-02-02T11:59:00+00:00")
        self.assertEqual(timing({"local": "2027-02-02T20:59", "zone": "Asia/Seoul"}).isoformat(),
                         "2027-02-02T11:59:00+00:00")
        self.assertEqual(timing({"date": "2027-02-03"}), date(2027, 2, 3))
        for local in ("2027-03-14T02:30", "2027-11-07T01:30"):
            with self.assertRaises(ValueError):
                timing({"local": local, "zone": "America/New_York"})
        self.assertEqual(timing({"local": "2027-11-07T01:30", "zone": "America/New_York", "fold": 1}).hour, 6)

    def test_mock_reconciliation_is_idempotent_preserves_manual_events_and_updates(self):
        key = "test-2027/main/abstract"
        original = {"title": "Test", "start": "2027-01-02", "timed": False,
                    "source": "https://example.invalid/", "revision": 0, "revised_at": "2026-12-17T09:00:00+09:00", "cancelled": False}
        now = datetime.fromisoformat("2027-01-01T12:00:00+09:00")
        manual = [{"title": "Personal appointment", "start": "2027-01-02", "timed": False}]
        original_manual = deepcopy(manual)
        managed = {}

        def apply(plan):
            for operation in plan:
                if operation["action"] == "delete":
                    del managed[operation["id"]]
                else:
                    managed[operation["id"]] = operation["event"]

        for expected, desired in [
            ("create", original),
            ("update", dict(original, start="2027-01-03", revision=1)),
            ("delete", dict(original, cancelled=True, revision=2)),
        ]:
            plan = list(reconcile({key: desired}, managed, manual=manual, now=now))
            self.assertEqual([item["action"] for item in plan], [expected])
            apply(plan)
            self.assertEqual(list(reconcile({key: desired}, managed, manual=manual, now=now)), [])
        self.assertEqual(manual, original_manual)
        self.assertEqual(list(reconcile({}, {key: original}, now=now)), [])
        self.assertIn("DTEND;VALUE=DATE:20270103\r\n", ics({key: original}))

    def test_future_only_point_and_interval_boundaries(self):
        now = datetime.fromisoformat("2027-02-02T20:59:00+09:00")
        point = dict(title="Event", timed=True, cancelled=False)
        desired = {
            "past": dict(point, start="2027-02-02T11:58:59Z"),
            "exact": dict(point, start="2027-02-02T11:59:00Z"),
            "future": dict(point, start="2027-02-02T11:59:01Z"),
            "ongoing": dict(point, start="2027-02-01T11:00:00Z", end="2027-02-02T12:00:00Z"),
            "ended": dict(point, start="2027-02-01T11:00:00Z", end="2027-02-02T11:59:00Z"),
        }
        self.assertEqual([row["id"] for row in reconcile(desired, {}, now=now)],
                         ["exact", "future", "ongoing"])
        aoe = timing({"local": "2027-02-01T23:59", "zone": "AoE"})
        self.assertTrue(is_current(dict(point, start=aoe.isoformat()), now))
        with self.assertRaisesRegex(ValueError, "explicit UTC offset"):
            list(reconcile(desired, {}, now=now.replace(tzinfo=None)))

    def test_date_only_expires_at_exclusive_seoul_midnight(self):
        single = dict(start="2027-02-01", timed=False, cancelled=False)
        span = dict(single, end="2027-02-03")
        midnight = datetime.fromisoformat("2027-02-01T15:00:00Z")
        self.assertTrue(is_current(single, datetime.fromisoformat("2027-02-01T14:59:59Z")))
        self.assertFalse(is_current(single, midnight))
        self.assertTrue(is_current(span, midnight))
        self.assertFalse(is_current(span, datetime.fromisoformat("2027-02-02T15:00:00Z")))

    def test_past_managed_events_stay_untouched_even_on_cancel_or_reschedule(self):
        past = dict(title="Previous", start="2027-02-01", timed=False, cancelled=False)
        now = datetime.fromisoformat("2027-02-02T00:00:00+09:00")
        desired = {"old": dict(past, cancelled=True),
                   "moved": dict(past, start="2027-03-01"),
                   "backfill": past}
        managed = {"old": past, "moved": past, "unlisted": past}
        original_managed = deepcopy(managed)
        self.assertEqual(list(reconcile(desired, managed, now=now)), [])
        self.assertEqual(managed, original_managed)

    def test_future_manual_overlap_is_conflict_and_repeatable(self):
        target = dict(title="CVPR 2027 · Paper submission", start="2027-02-02T11:00:00Z",
                      timed=True, cancelled=False)
        manual = [dict(title="[CVPR 2027] Paper submission", start="2027-02-02", timed=False)]
        manual.extend(dict(title=f"Manual entry {i}", start="2027-02-02", timed=False) for i in range(64))
        original_manual = deepcopy(manual)
        inputs = dict(manual=manual, now=datetime.fromisoformat("2027-02-01T00:00:00+09:00"))
        desired = {"candidate": target}
        expected = [{"action": "conflict", "id": "candidate", "reason": "potential manual duplicate"}]
        self.assertEqual(list(reconcile(desired, {}, **inputs)), expected)
        self.assertEqual(list(reconcile(desired, {}, **inputs)), expected)
        self.assertEqual(list(reconcile(desired, desired, **inputs)), [])
        self.assertEqual(manual, original_manual)

    def test_project_requires_approved_milestone_and_verified_scoped_source(self):
        source = dict(id="source", status="verified", url="https://example.invalid/", track="main")
        milestone = dict(id="paper", title="Submission", track="main", calendar=True, evidence="source",
                         timing={"date": "2027-02-01"}, revision=0, revised_at="2027-01-01T00:00:00Z",
                         status="scheduled")
        venue = {"test": {"abbreviation": "Test"}}
        edition = dict(id="test-2027", conference_id="test", year=2027, tracking=True,
                       evidence=[source], milestones=[milestone])
        self.assertEqual(list(project(venue, {"test-2027": edition})), ["test-2027/main/paper"])
        for change in ({"tracking": False}, {"milestones": [dict(milestone, calendar=False)]},
                       {"evidence": [dict(source, status="unverified")]},
                       {"evidence": [dict(source, track="workshop")]}):
            self.assertEqual(project(venue, {"test-2027": dict(edition, **change)}), {})

    def test_ics_timed_offset_revision_and_end_are_independent(self):
        event = dict(title="Test", start="2027-02-02T20:59:00+09:00",
                     end="2027-02-02T21:59:00+09:00", timed=True,
                     source="https://example.invalid/", revision=1,
                     revised_at="2026-12-17T09:00:00+09:00", cancelled=False)
        output = ics({"edition/main/paper": event})
        self.assertEqual(output, ics({"edition/main/paper": event}))
        for line in ("DTSTART:20270202T115900Z", "DTEND:20270202T125900Z",
                     "DTSTAMP:20261217T000000Z"):
            self.assertIn(line + "\r\n", output)
        with self.assertRaisesRegex(ValueError, "explicit UTC offset"):
            ics({"event": dict(event, start="2027-02-02T20:59:00")})

    def test_policy_comparison_needs_editorial_evidence(self):
        conferences = {"a": {"abbreviation": "A"}, "b": {"abbreviation": "B"}}
        evidence = {"id": "source", "url": "https://example.invalid/", "checked_on": "2026-12-17"}
        policy = {"id": "blind", "topic": "Anonymity", "summary": "Double-blind", "evidence": "source"}
        editions = {
            f"{venue}-{year}": dict(id=f"{venue}-{year}", conference_id=venue, year=year,
                                    policies=[dict(policy)], evidence=[evidence])
            for venue, year in (("a", 2026), ("a", 2025), ("b", 2026))
        }
        output = policy_comparisons(conferences, editions)
        self.assertIn("Previous Edition · Comparison pending", output)
        self.assertIn("B 2026 · Comparison pending", output)
        self.assertIn("Source checked <time>2026-12-17</time>", output)
        editions["a-2026"]["policies"][0]["comparisons"] = [
            {"edition_id": "a-2025", "policy_id": "blind", "result": "unchanged"}
        ]
        self.assertIn("Previous Edition · Unchanged", policy_comparisons(conferences, editions))
        self.assertIn("Comparison unavailable", policy_comparisons(conferences, {}))

    def test_ranges_keep_civil_precision_and_archive_expired_editions(self):
        conferences = {"test": {"abbreviation": "Test", "url": "https://example.invalid/"}}
        milestone = dict(id="conference", title="Fixture dates", status="scheduled", evidence="source",
                         timing={"date": "2027-04-26"}, end={"date": "2027-04-29"})
        edition = dict(id="test-2027", conference_id="test", year=2027, tracking=True,
                       archive=False, end="2027-04-28", milestones=[milestone], statistics=[],
                       policies=[], evidence=[dict(id="source", url="https://example.invalid/", checked_on="2026-12-18")])
        active = horizon(conferences, {"test-2027": edition}, [], today=date(2027, 4, 25))
        self.assertIn('<time datetime="2027-04-26">26 Apr 2027</time> – '
                      '<time datetime="2027-04-28">28 Apr 2027</time>', active)
        archived = horizon(conferences, {"test-2027": edition}, [], today=date(2027, 4, 30))
        self.assertIn("Conference archive", archived)
        self.assertNotIn('class="horizon-lanes"', archived)

    def test_public_schema_rejects_private_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder)
            for filename in ("conferences.json", "conference-editions.json"):
                (data / filename).write_bytes((ROOT / "data" / filename).read_bytes())
            path = data / "conference-editions.json"
            payload = json.loads(path.read_text())
            payload["records"][0]["calendar_id"] = "private"
            path.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError, "Unexpected field"):
                load(data)
