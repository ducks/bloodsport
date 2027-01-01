import unittest
from itertools import product

from studies.band import BODIES, PUBLIC, TASK, mismatch
from studies.band_results import validate
from suite import read


class Band(unittest.TestCase):
    def test_candidate_faults(self):
        grid = list(product(range(-16, 17), repeat=2))
        self.assertEqual(TASK["expected"], [0 <= t <= limit for t, limit in PUBLIC])
        for kind, size in zip(BODIES, [0, 17, 17, 1], strict=True):
            self.assertEqual(sum(mismatch(kind, a) for a in grid), size)
            self.assertFalse(any(mismatch(kind, pair) for pair in PUBLIC))
            for t, limit in grid:
                correct = 0 <= t <= limit
                candidate = {
                    "good": correct,
                    "lower": 0 < t <= limit,
                    "upper": 0 <= t < limit,
                    "inside": correct and (t, limit) != (4, 11),
                }[kind]
                self.assertEqual(correct != candidate, mismatch(kind, [t, limit]))

    def test_full_matrix(self):
        rows = read("studies/band.json")
        validate(rows)
        with self.assertRaises(ValueError):
            validate(rows[:-1])
        with self.assertRaises(ValueError):
            validate(rows + rows[:1])
        with self.assertRaises(ValueError):
            validate([dict(rows[0], witness=PUBLIC[0]), *rows[1:]])
