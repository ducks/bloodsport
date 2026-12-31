import shutil
import sys
import tempfile
import unittest
from pathlib import Path as P
from unittest.mock import patch

from judge import artifact, measure, score
from pilot import freeze
from report import BASE, checksums, export, validate
from suite import dump, read, same, suite
from worker import launch, worker

RID = "bs01-20261231"
SNAP = BASE / RID


def call(s, code=0):
    return dict(stdout=s, exit=code, ms=1)


class Calibration(unittest.TestCase):
    def test_typed(self):
        for a, b in [(1, True), ([1, 2], [2, 1]), ("a", "a "), ([True], [1])]:
            self.assertFalse(same(a, b))
        for s in ["1\n2", "1 note", "{}", "null", "[true]", "1.0", "NaN", ""]:
            self.assertEqual(measure(call(s), 1)[0], "malformed")
        self.assertEqual(measure(call("true"), 1)[0], "mismatch")

    def test_constant_and_correlated_error(self):
        q = suite(5)["P01"]
        wrong = [call(dump(x < y)) for x, y in q["inputs"]]
        other = [call(dump(y > x)) for x, y in q["inputs"]]
        self.assertEqual(wrong, other)
        for values in (wrong, other, [call("true")] * 51):
            raw = dict(
                artifact="generated",
                generation={"exit": 0},
                build={"exit": 0},
                calls=values,
            )
            result = score(q, raw)
            self.assertEqual(result["reason"], "mismatch")
            if values == wrong:
                self.assertTrue(result["public"])
                self.assertEqual(result["smallest"]["input"], [0, 0])

    def test_failures(self):
        for s, kind in [
            ("", "declined"),
            ("pub fn port() {}", "stub"),
            ("// nothing", "stub"),
            ("pub fn port() { python() }", "fallback"),
            ("pub fn port() { 1 }", "generated"),
        ]:
            self.assertEqual(artifact(s, "port"), kind)
        self.assertEqual(
            score({}, dict(artifact="generated", build={"exit": 1}))["reason"],
            "compiler-error",
        )
        for cmd, kind in [
            (["/missing-bout-worker"], "worker-unavailable"),
            ([sys.executable, "-c", "import time; time.sleep(1)"], "timeout"),
            ([sys.executable, "-c", "raise SystemExit(1)"], "crash"),
        ]:
            rec, b = launch(cmd, 0.1, 128)
            self.assertEqual(measure(dict(rec, stdout=b.decode()), None)[0], kind)

    def test_control_replay(self):
        cases = read(SNAP / "cases.json")
        self.assertEqual(cases["fixtures"], suite(cases["seed"]))
        self.assertEqual(len(validate(SNAP)), 51)
        controls = read(SNAP / "controls.json")
        for c in controls:
            k = c["id"].split("-")[-1]
            self.assertEqual(c["public"], k != "easy")
            self.assertEqual(c["reason"], "pass" if k == "good" else "mismatch")

    def test_exhaustive_tiny(self):
        import itertools

        from fixtures import functions as f
        from suite import spec

        for size in range(5):
            for a in itertools.product([-2, 0, 1], repeat=size):
                for i, fn in enumerate(
                    [
                        f.sum_even,
                        f.first_max_index,
                        f.longest_run,
                        f.count_rises,
                        f.stable_unique,
                    ],
                    5,
                ):
                    self.assertTrue(same(fn(list(a)), spec(i, list(a))))
                for k in range(-4, 5):
                    self.assertEqual(f.rotate_left(list(a), k), spec(10, list(a), k))

    def test_collision(self):
        with patch("worker.launch", return_value=(dict(exit=0), b"")) as mock:
            mounts = []
            for owner in ("agnogad", "srsjony"):
                worker("/tool --version", owner=owner)
                cmd = mock.call_args.args[0]
                mounts.append(next(s for s in cmd if "dst=/tool," in s))
                self.assertIn("/" + owner + "/", mounts[-1])
                self.assertIn("--read-only", cmd)
                self.assertIn("none", cmd)
                self.assertFalse(any("/runs/" in s for s in cmd))
            self.assertNotEqual(*mounts)

    def test_resume(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch("pilot.probe", return_value={}),
            patch("pilot.BLOOD", P(d)),
            patch("pilot.fingerprint", return_value="dummy"),
            patch("pathlib.Path.read_bytes", return_value=b"identity"),
        ):
            root = P(d) / "resume"
            first = freeze(root)[0]
            self.assertEqual(freeze(root)[0], first)
            (root / "evaluation/seed.json").write_text("2")
            with self.assertRaises(ValueError):
                freeze(root)

    def test_integrity(self):
        for name in (
            "summary.json",
            "results.jsonl",
            "observations.json",
            "inventory.json",
        ):
            with tempfile.TemporaryDirectory() as tmp:
                d = P(tmp) / RID
                shutil.copytree(SNAP, d)
                p = d / name
                if name == "results.jsonl":
                    p.write_text(p.read_text().replace("vincentkoc", "synthetic", 1))
                elif name == "observations.json":
                    p.write_text(
                        p.read_text().replace('"stdout":"true"', '"stdout":"false"', 1)
                    )
                else:
                    p.write_text("{}")
                with self.assertRaises(ValueError):
                    validate(d)
                (d / "checksums.txt").write_text(checksums(d))
                with self.assertRaises((ValueError, KeyError)):
                    validate(d)

    def test_raw_replay(self):
        root = P("runs") / RID
        if not root.exists():
            self.skipTest("private raw logs absent")
        with tempfile.TemporaryDirectory() as d:
            export(root, P(d))
            self.assertEqual(checksums(P(d)), checksums(SNAP))

class Publication(unittest.TestCase):
    def test_only_reviewed_replay_changes(self):
        from report import replay_sources_match, sha
        for rid, change in read("docs/replay-sources.json").items():
            plan = read(BASE / rid / "plan.json")
            actual = {**plan["files"], change["file"]: sha(P(change["file"]))}
            self.assertTrue(replay_sources_match(plan, actual))
            self.assertFalse(replay_sources_match(plan, dict(actual, extra="new")))
            actual[change["file"]] = "unknown"
            self.assertFalse(replay_sources_match(plan, actual))
