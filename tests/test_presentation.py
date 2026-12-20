import json
from pathlib import Path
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
