"""Recompute the exploratory results from private local observations."""

import json

from judge import digest, score
from report import check, sha, verification
from studies.boundary import RELEASE, examples
from studies.scalars import ROOT, tasks
from suite import read, same
from verification.replay_adapter import normalize


def scalars():
    rows = []
    for owner in ("vincentkoc", "lw-xiong", "nazeeh111", "cmdr-chara"):
        for q in tasks():
            name = q["name"]
            log = read(ROOT / f"{owner}-{name}.json")
            check(digest(q) == log["fixture"], "changed inputs")
            raw = log["raw"]
            if owner == "cmdr-chara":
                if raw["exit"] == 0:
                    check(
                        json.loads(raw["stdout"]) == {"status": "PASS", "matched": 51},
                        "native mismatch",
                    )
                    result = "native-pass"
                elif "unsupported i64 operator" in raw["stderr"]:
                    result = "unsupported"
                else:
                    result = "tool-error"
            else:
                actual = score(q, raw)
                check(same(actual, log["result"]), "score drift")
                result = actual["reason"]
            rows.append({"owner": owner, "task": name, "result": result})
    for folder in (ROOT, ROOT.with_name("extra-native")):
        log = read(folder / "paint.json")
        check(log["exit"] == 0, "paint2blood error")
        lines = iter(log["stdout"].splitlines())
        for q in tasks():
            values = [json.loads(next(lines)) for _ in q["inputs"]]
            expected = [{"ok": y} for y in q["expected"]]
            rows.append(
                {
                    "owner": "haalp",
                    "compiler": "0.0.23" if folder == ROOT else "0.0.26",
                    "task": q["name"],
                    "result": "pass" if same(values, expected) else "mismatch",
                }
            )
        check(next(lines, None) is None, "surplus paint replies")
    return rows


def boundary():
    saved = read(ROOT / "boundary.json")
    check(saved["release"] == sha(RELEASE), "wrong verifier binary")
    rows = []
    for fid, q in examples():
        for kind in ("good", "hard"):
            for owner in ("agnogad", "srsjony", "ducks"):
                raw = read(ROOT / f"{fid}-{kind}-{owner}.json")
                value = (
                    normalize(q, raw)
                    if owner == "ducks"
                    else verification(q, raw, "fixed")
                )
                rows.append(
                    {
                        "task": fid,
                        "candidate": kind,
                        "owner": owner,
                        "inputs": q["inputs"],
                        "outcome": value["reason"],
                        "witnesses": value["witnesses"],
                    }
                )
    check(same(rows, saved["rows"]), "verifier replay drift")
    return rows


if __name__ == "__main__":
    from collections import Counter

    results = scalars()
    print(
        Counter((r["owner"], r.get("compiler", "0.0.23"), r["result"]) for r in results)
    )
    print(Counter((r["owner"], r["candidate"], r["outcome"]) for r in boundary()))
