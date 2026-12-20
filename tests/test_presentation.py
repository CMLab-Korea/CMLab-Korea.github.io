import json
from pathlib import Path
import re
import subprocess
import unittest

from scripts.presentation import date_label, date_range


class PresentationParity(unittest.TestCase):
    def test_browser_and_static_dates_match(self):
        dates = [
            ("2026", {}, "2026"), ("2026-12", {}, "Dec 2026"),
            ("2026-12-31", {}, "31 Dec 2026"),
            ("2024-02-29", {"language": "ko"}, "2024. 2. 29."),
            ("2026-12-15T11:00:00+09:00", {"zone": "KST"}, "15 Dec 2026 · 11:00 KST"),
            ("2026-12-17", {"language": "ko", "monthOnly": True}, "2026년 12월"),
            ("12.05.2025", {}, "12.05.2025"),
        ]
        ranges = [
            ("2027-06-20", "2027-06-24", "20–24 Jun 2027"),
            ("2026-12-31", "2027-01-02", "31 Dec 2026 – 2 Jan 2027"),
            ("2019-03", "2023-02", "Mar 2019 – Feb 2023"),
            ("2023-09", None, "Sep 2023 – Present"),
        ]
        expected = [row[-1] for row in dates + ranges]
        self.assertEqual([date_label(value, **{("month_only" if key == "monthOnly" else key): item
                                              for key, item in opts.items()}) for value, opts, _ in dates]
                         + [date_range(start, end) for start, end, _ in ranges], expected)
        self.assertEqual(date_range("2026-12-15T11:00+09:00", "2026-12-15T12:30+09:00", zone="KST"),
                         "15 Dec 2026 · 11:00–12:30 KST")
        result = subprocess.check_output(["node", "-e", """
            const {dateLabel, dateRange} = require('./assets/js/presentation.js');
            const [dates, ranges] = JSON.parse(process.argv[1]);
            console.log(JSON.stringify(dates.map(([date, opts]) => dateLabel(date, opts))
              .concat(ranges.map(([start, end]) => dateRange(start, end)))));
        """, json.dumps([dates, ranges])], cwd=Path(__file__).resolve().parents[1], text=True)
        self.assertEqual(json.loads(result), expected)

    def test_people_rejects_ambiguous_numeric_dates(self):
        self.assertTrue(self.people_entries())
        for entry in self.people_entries():
            visible_text = re.sub(r"<[^>]+>", "", entry)
            self.assertNotRegex(visible_text, r"\b\d{1,2}[./]\d{1,2}[./]\d{4}\b")

    def test_people_confirmed_dates_use_iso_and_preserve_order(self):
        groups = (
            {"A30": "2026-08-07", "A29": "2026-08-05", "A20": "2026-04-10",
             "A18": "2026-02-03", "A13": "2025-07-11", "A3": "2024-02-01", "A2": "2023-05-08"},
            {"M8": "2026-10-12", "M6": "2026-03-05", "M3": "2025-03-07"},
        )
        records = {}
        for entry in self.people_entries():
            record = re.search(r'class="record-number [^"]+">([AM]\d+)</span>', entry)
            if record:
                self.assertNotIn(record[1], records)
                records[record[1]] = entry
        for group in groups:
            actual = {}
            for record, entry in records.items():
                if record not in group:
                    continue
                with self.subTest(record=record):
                    iso, label = re.search(r'<time datetime="([^"]+)">([^<]+)</time>', entry).groups()
                    self.assertEqual(iso, group[record])
                    self.assertEqual(label, date_label(iso))
                    actual[record] = iso
            self.assertEqual(actual, group)
            self.assertEqual(list(actual.values()), sorted(group.values(), reverse=True))

    @staticmethod
    def people_entries():
        people = (Path(__file__).resolve().parents[1] / "people.html").read_text(encoding="utf-8")
        return re.findall(r'<article class="pi-entry">.*?</article>', people, re.DOTALL)
