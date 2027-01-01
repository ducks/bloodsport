"""Offline checks of the supplemental test design."""

import unittest

from studies.boundary import examples
from studies.scalars import tasks
from suite import read
from verification.export import ORIGINAL


class Supplemental(unittest.TestCase):
    def test_domains(self):
        fixtures = list(tasks())
        self.assertEqual(len(fixtures), 6)
        for q in fixtures:
            with self.subTest(q["name"]):
                self.assertEqual(len(q["inputs"]), 51)
                self.assertEqual(len(set(map(tuple, q["inputs"]))), 51)
                self.assertEqual(len(q["expected"]), 51)
                self.assertTrue(all(type(y) is int for y in q["expected"]))
                self.assertTrue(
                    all(-16 <= x <= 16 and -16 <= y <= 16 for x, y in q["inputs"])
                )
                if q["name"] in {"bucket", "wrap"}:
                    self.assertTrue(all(1 <= y <= 8 for _, y in q["inputs"]))
                    self.assertIn([-1, 2], q["inputs"][3:])

    def test_reveal_one_case(self):
        old = read(ORIGINAL / "cases.json")["fixtures"]
        obs = read(ORIGINAL / "observations.json")
        cases = dict(examples())
        self.assertEqual(set(cases), {"P01", "P02", "P03", "P04"})
        for fid, q in cases.items():
            self.assertEqual(q["inputs"][:2], old[fid]["inputs"][:2])
            self.assertEqual(q["ports"], old[fid]["ports"])
            self.assertNotIn(q["inputs"][2], old[fid]["inputs"][:3])
            for kind in ("good", "hard"):
                import json

                calls = obs[f"control-{fid}-{kind}"]
                mismatch = [
                    a
                    for a, y in zip(q["inputs"], q["expected"], strict=True)
                    if json.loads(calls[old[fid]["inputs"].index(a)]["stdout"]) != y
                ]
                self.assertEqual(mismatch, [] if kind == "good" else q["inputs"][2:])
