import json
from collections import Counter
from pathlib import Path
import unittest

from scripts.stage_discoverability import people_roster_fallback

ROOT = Path(__file__).resolve().parents[1]
EMPTY = ('<div class="people-grid" id="core-people"></div><div id="intern-people"></div>'
         '<div id="alumni" class="alumni-grid"></div>')
NEW_CORE = {"Yujin Jeong", "Moonseung Choi"}
NEW_PHD = {"Sukhun Ko", "Weeyoung Kwon"}


class SpringRosterTest(unittest.TestCase):
    def setUp(self):
        self.after = json.loads((ROOT / "data/people.json").read_text())
        self.before = []
        for person in self.after:
            old = dict(person)
            if old["name"] in NEW_CORE:
                old.update(group="intern", degree="Research intern")
            if old["name"] in NEW_PHD:
                old.update(degree="M.S. candidate", semester="25-1")
                del old["academic_history"]
            self.before.append(old)

    def test_current_roster_fixture_preserves_expected_admission_notation(self):
        self.assertEqual(Counter(p["group"] for p in self.before), {"core": 8, "intern": 3})
        before = people_roster_fallback(EMPTY, self.before)
        self.assertIn("Yujin Jeong · Research intern (27-1)", before)
        self.assertIn("Moonseung Choi · Research intern (27-1)", before)
        self.assertIn("Sukhun Ko</a> · M.S. candidate [25-1]", before)
        self.assertIn("Weeyoung Kwon</a> · M.S. candidate [25-1]", before)

    def test_candidate_roster_after_manual_release(self):
        self.assertEqual(Counter(p["group"] for p in self.after), {"core": 10, "intern": 1})
        by_name = {p["name"]: p for p in self.after}
        self.assertEqual(len(by_name), len(self.after))
        for name in NEW_CORE | NEW_PHD:
            p = by_name[name]
            self.assertEqual((p["group"], p["semester"]), ("core", "27-1"))
            self.assertNotEqual(p["degree"], "Research intern")
        for name in NEW_CORE:
            self.assertEqual(by_name[name]["degree"], "M.S. candidate")
        for name in NEW_PHD:
            p = by_name[name]
            self.assertEqual(p["degree"], "Ph.D. candidate")
            self.assertEqual(p["academic_history"], [{"degree": "M.S. candidate", "admission_semester": "25-1"}])
            self.assertNotIn("alumni", p)
        self.assertEqual((by_name["Eunseong Cho"]["group"], by_name["Eunseong Cho"]["semester"]), ("intern", "27-2"))
        self.assertEqual([p["name"] for p in self.after if p.get("note") == "Lab Manager"], ["Seungho Choi"])

    def test_static_roster_sort_links_and_single_current_role(self):
        html = people_roster_fallback(EMPTY, self.after)
        self.assertEqual(html.count("<li id="), 11)
        self.assertEqual(html.count("Lab Manager"), 1)
        self.assertIn("Eunseong Cho · Research intern (27-2)", html)
        self.assertIn('href="https://rohchanghyun.github.io/changhyun-profile/"', html)
        self.assertLess(html.index('id="member-sukhunko"'), html.index('id="member-weeyoungkwon"'))
        self.assertLess(html.index('id="member-weeyoungkwon"'), html.index('id="member-seokhyunyoun"'))
        for name in NEW_CORE | NEW_PHD:
            person = next(p for p in self.after if p["name"] == name)
            self.assertIn(f'{person["degree"]} [27-1]', html)

    def test_unverified_programs_do_not_create_alumni_and_legacy_cards_are_retained(self):
        html = people_roster_fallback(EMPTY, self.after)
        alumni = html.split('aria-label="Alumni roster"', 1)[1]
        self.assertNotIn("Sukhun Ko", alumni)
        self.assertNotIn("Weeyoung Kwon", alumni)
        for name in ("Dahyeon Kye", "Jeahun Sung", "Changhyun Roh"):
            self.assertEqual(alumni.count(name), 1)
        self.assertIn("M.S. · 24-1 → 25-2", alumni)
        self.assertIn("M.S. · 24-1 → 26-1", alumni)
        self.assertIn("https://rohchanghyun.github.io/changhyun-profile/", alumni)

    def test_verified_completion_syncs_once_and_does_not_invent_an_end(self):
        records = []
        for person in self.after:
            if person["name"] in {"Sukhun Ko", "Dahyeon Kye"}:
                person = {**person, "academic_history": [{"degree": "M.S. candidate",
                          "admission_semester": "25-1", "completion_verified": True}]}
            elif person["name"] == "Weeyoung Kwon":
                person = {**person, "group": "alumni"}
            records.append(person)
        alumni = people_roster_fallback(EMPTY, records).split('aria-label="Alumni roster"', 1)[1]
        self.assertIn("M.S. completed · admitted 25-1 · Ph.D. candidate at CMLab · since 27-1", alumni)
        self.assertEqual(alumni.count("Dahyeon Kye"), 1)
        self.assertEqual(alumni.count("Sukhun Ko"), 1)
        self.assertIn('id="member-weeyoungkwon"', alumni)
        self.assertIn("Former member", alumni)
        self.assertNotIn("25-1 →", alumni)
