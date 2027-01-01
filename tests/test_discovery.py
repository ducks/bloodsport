"""Offline regression tests for the exploratory deadline experiment."""

import json
import unittest
from pathlib import Path

from studies.discovery import BODIES, GRID, LIMIT, SEEDS, Q, mismatch, port
from studies.results import OWNERS, native, verify_capture
from studies.sampling import sample
from suite import read


class Discovery(unittest.TestCase):
    def test_controls(self):
        self.assertEqual(port("good"), Q["ports"]["good"])
        self.assertEqual(port("strict"), Q["ports"]["hard"])
        for kind, count in zip(BODIES, (0, 33, 1, 1), strict=True):
            self.assertEqual(sum(mismatch(kind, a) for a in GRID), count)
            self.assertFalse(any(mismatch(kind, a) for a in Q["inputs"][:3]))

    def test_equal_budgets(self):
        for seed in SEEDS:
            for policy in ("uniform", "neighbors"):
                batch = sample(policy, seed)
                self.assertEqual(len(batch), LIMIT)
                self.assertEqual(len(set(batch)), LIMIT)
                self.assertFalse(set(batch).difference(GRID))
                self.assertFalse(set(batch).intersection(map(tuple, Q["inputs"][:3])))
                if policy == "neighbors":
                    self.assertTrue(all((n, n) in batch for n in range(-16, 17)))

    def test_invalid_reports(self):
        with self.assertRaises(ValueError):
            native(
                "QromaDigital",
                "strict",
                17,
                {"exit": 0, "stdout": json.dumps({"seed": 17, "cases": 0})},
            )
        with self.assertRaises(ValueError):
            native(
                "cmdr-chara",
                "zero",
                17,
                {"exit": 1, "stdout": "PASS test 128 fuzz samples"},
            )
        wrong = {"total": 2, "matched": 1, "failures": [{"case": "row0"}]}
        with self.assertRaises(ValueError):
            verify_capture(
                {"exit": 4, "stdout": json.dumps({"data": wrong})},
                [(1, 2), (0, 0)],
                "zero",
            )

    def test_observations(self):
        data = read(Path("studies/deadline.json"))
        owners = (*OWNERS, "ducks/uniform", "ducks/neighbors")
        rows = data["rows"]
        keys = {(row["owner"], row["kind"], row["seed"]) for row in rows}
        self.assertEqual(len(keys), len(rows))
        self.assertEqual(
            keys, {(o, k, s) for o in owners for k in BODIES for s in SEEDS}
        )
        for row in rows:
            a = row["witness"]
            if a is not None:
                self.assertTrue(mismatch(row["kind"], a))
            if row["owner"].startswith("ducks/"):
                batch = sample(row["owner"].split("/")[1], row["seed"])
                self.assertEqual(
                    a, next((list(p) for p in batch if mismatch(row["kind"], p)), None)
                )
