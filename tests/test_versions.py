"""Independent oracles for the two release experiments."""

import unittest
from itertools import product

from studies.tasks import BUDGET, SEEDS, TASKS
from suite import read

FAULT = {
    "stock": lambda x, y: x + y == 50,
    "opposite": lambda x, y: x == 0 or y == 0,
    "radius": lambda x, y: x*x + y*y == 25,
    "booking": lambda x, y: (x, y) == (13, 21),
    "strict": lambda x, y: x == y,
    "zero": lambda x, y: x == y == 0,
    "seven": lambda x, y: x == y == 7,
}


class Versions(unittest.TestCase):
    def validate_rows(self, rows):
        domains = {t[0]: t[1] for t in TASKS}
        samples = {}
        for r in rows:
            name = r["task"]
            lo, hi = domains.get(name, (-16, 16))
            batch = r["inputs"]
            self.assertEqual(len(batch), BUDGET)
            self.assertEqual(len(set(map(tuple, batch))), BUDGET)
            for x, y in batch:
                self.assertTrue(lo <= x <= hi and lo <= y <= hi)
            key = (r["seed"], lo, hi)
            self.assertEqual(batch, samples.setdefault(key, batch))
            failures = [a for a in batch if r["faulty"] and FAULT[name](*a)]
            self.assertEqual(r["failures"], failures)
            if failures:
                reduced = r["reduced"]
                self.assertTrue(all(lo <= v <= hi for v in reduced))
                self.assertTrue(FAULT[name](*reduced))
                self.assertLessEqual(sum(map(abs, reduced)), sum(map(abs, failures[0])))
            else:
                self.assertIsNone(r["reduced"])

    def test_fresh(self):
        rows = read("studies/versions.json")
        self.assertCountEqual(
            [(r["task"], r["seed"], r["faulty"]) for r in rows],
            product([t[0] for t in TASKS], SEEDS, [False, True]),
        )
        self.validate_rows(rows)

    def test_revisited(self):
        rows = read("studies/revisit.json")
        self.assertCountEqual(
            [(r["task"], r["seed"]) for r in rows],
            product(["control", "strict", "zero", "seven"], SEEDS),
        )
        for r in rows:
            self.assertEqual(r["faulty"], r["task"] != "control")
        self.validate_rows(rows)
