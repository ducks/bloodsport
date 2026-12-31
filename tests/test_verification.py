import unittest
from verification.export import DEST, audit, derive, checksums
from verification.rerun import ROOT
from verification.replay_adapter import normalize
from suite import dump
from tempfile import TemporaryDirectory
from pathlib import Path


class Replay(unittest.TestCase):
    def test_never_infer_rejection_from_exit(self):
        q = {"inputs": [[1], [2], [3]]}
        s = {"matched": 2, "total": 3, "failures": [{"case": "row1"}]}
        r = {"stdout": dump({"data": s}), "exit": 4}
        self.assertEqual(normalize(q, r)["witnesses"], [[2]])
        for changed in [
            dict(r, exit=0),
            dict(r, exit=3),
            dict(r, stdout=""),
            dict(r, stdout="{}"),
        ]:
            self.assertEqual(normalize(q, changed)["reason"], "tool-error")

    def test_replay_outcomes(self):
        rows = audit(DEST)
        fixed = [r for r in rows if r["mode"] == "fixed"]
        self.assertEqual(len(fixed), 36)
        for r in fixed:
            self.assertEqual(
                r["reason"], "rejected" if r["stratum"] == "easy" else "agreement"
            )
            self.assertEqual(r["tested"], 3)
        for fid in ("P01", "P02", "P03", "P04"):
            witnesses = [
                r["witnesses"]
                for r in fixed
                if r["fixture"] == fid and r["stratum"] == "easy"
            ]
            self.assertEqual(len(witnesses), 3)
            self.assertEqual(witnesses, [witnesses[0]] * 3)

    def test_private_replay(self):
        if not (ROOT / "complete.json").exists():
            self.skipTest("private logs absent")
        with TemporaryDirectory() as tmp:
            derive(Path(tmp))
            self.assertEqual(checksums(Path(tmp)), checksums(DEST))
