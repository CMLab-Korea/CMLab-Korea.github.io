import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from scripts.academic_horizon import horizon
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
                    "source": "https://example.invalid/", "revision": 0, "cancelled": False}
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
