import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from scripts.academic_horizon import horizon, policy_comparisons
from scripts.academic_registry import load, timing
from scripts.export_academic_calendar import ics, project, reconcile

ROOT = Path(__file__).resolve().parents[1]


class AcademicHorizonTests(unittest.TestCase):
    def test_catalog_references_and_default_public_projection(self):
        data = ROOT / "data"
        papers = json.loads((data / "publications.json").read_text())
        conferences, editions = load(data, papers)
        self.assertTrue(all(p.get("conference_edition_id") for p in papers if p["type"] == "Conference"))
        findings = next(p for p in papers if "Findings" in p["venue"])
        self.assertEqual(findings["conference_track_id"], "findings")
        self.assertIn('<details id="academic-horizon">', horizon(conferences, editions, papers))
        self.assertEqual(project(conferences, editions), {})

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
        manual = {"manual-id": {"title": "Personal appointment"}}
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
            plan = list(reconcile({key: desired}, managed))
            self.assertEqual([item["action"] for item in plan], [expected])
            apply(plan)
            self.assertEqual(list(reconcile({key: desired}, managed)), [])
        self.assertEqual(manual, {"manual-id": {"title": "Personal appointment"}})
        self.assertEqual(list(reconcile({}, {key: original})), [])
        self.assertIn("DTEND;VALUE=DATE:20270103\r\n", ics({key: original}))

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
        self.assertIn("b-2026 · Comparison pending", output)
        self.assertIn("checked <time>2026-12-17</time>", output)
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
                       policies=[], evidence=[dict(id="source", url="https://example.invalid/")])
        active = horizon(conferences, {"test-2027": edition}, [], today=date(2027, 4, 25))
        self.assertIn('<time datetime="2027-04-26">2027-04-26</time> – '
                      '<time datetime="2027-04-28">2027-04-28</time>', active)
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
