"""Regression checks for the expanded nine-tool experiment."""
import json
import unittest
from itertools import product

from studies import band, expanded
from studies.band_results import TOOLS, within
from studies.expand_results import validate
from studies.results import native
from suite import read


class Expanded(unittest.TestCase):
    def test_frozen_design(self):
        self.assertEqual(len(set(expanded.SEEDS)), 10)
        self.assertEqual(len(TOOLS), 9)
        for kind in band.BODIES:
            self.assertEqual(band.port(kind), expanded.port(kind))
        for kind, size in {"unit": 16, "capacity": 9, "window": 15}.items():
            failed = []
            for t, limit in product(range(-16, 17), repeat=2):
                correct = 0 <= t <= limit
                candidate = correct and {
                    "unit": t != 1,
                    "capacity": limit != 8,
                    "window": t < 3 or limit > 7,
                }[kind]
                self.assertEqual(correct != candidate, expanded.mismatch(kind, [t, limit]))
                if candidate != correct:
                    failed.append([t, limit])
            self.assertEqual(len(failed), size)
            self.assertFalse(any(a in failed for a in band.PUBLIC))

    def test_stdin_witness(self):
        failure = dict(input="[3,8]", category="content", original_output="true",
                       port_output="false", original_exit_code=0, port_exit_code=0)

        def parse(**overrides):
            data = dict(seed=101, checked=128, matched=127, failed=1, passed=False,
                        failures=[dict(failure, **overrides)])
            return native("agnogad", "capacity", 101, dict(exit=1, stdout=json.dumps(data)),
                          task=band.TASK, fault=expanded.mismatch)

        self.assertEqual(parse(), [3, 8])
        for invalid in (dict(port_exit_code=2), dict(category="timeout"),
                        dict(input="[3,9]"), dict(port_output="true")):
            with self.assertRaises(ValueError):
                parse(**invalid)

    def test_observations(self):
        rows = read("studies/expanded.json")
        validate(rows)
        self.assertEqual(len(rows), 630)
        self.assertEqual(sum(r["kind"] == "good" for r in rows), 90)
        self.assertEqual(sum(expanded.original(r["kind"], r["seed"]) for r in rows), 108)
        with self.assertRaises(ValueError):
            validate(rows[:-1] + rows[:1])
        with self.assertRaises(ValueError):
            validate([dict(r, witness=None) if r["seed"] == 23 else r for r in rows])
        self.assertTrue(within([-16, 16]))
        self.assertFalse(within([0, 17]))

    def test_published_counts(self):
        from html.parser import HTMLParser
        from preview import band_page

        class Tables(HTMLParser):
            def __init__(self):
                super().__init__()
                self.rows = []
                self.cell = False

            def handle_starttag(self, tag, attrs):
                if tag == "tr":
                    self.rows.append([])
                if tag == "td":
                    self.cell = True

            def handle_endtag(self, tag):
                if tag == "td":
                    self.cell = False

            def handle_data(self, data):
                if self.cell:
                    self.rows[-1].append(data)

        parser = Tables()
        band_page(lambda url, title, body: parser.feed(body))
        cells = [r for r in parser.rows if r]
        self.assertEqual(len(cells), 18)
        observations = read("studies/expanded.json")
        for group, kinds in enumerate([("lower", "upper", "inside"),
                                       ("unit", "capacity", "window")]):
            table = cells[group * 9:(group + 1) * 9]
            self.assertEqual({row[0].split("/")[0] for row in table}, set(TOOLS))
            for label, *scores in table:
                owner = label.split("/")[0]
                for kind, score in zip(kinds, scores, strict=True):
                    hits = [r for r in observations if r["owner"] == owner
                            and r["kind"] == kind and r["witness"]
                            and max(map(abs, r["witness"])) <= 16]
                    self.assertEqual(score, f"{len(hits)}/10")
