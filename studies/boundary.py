"""Retest each verifier with one previously withheld input per task."""

import contextlib
from pathlib import Path

from adapters import agnogad, invoke
from pilot import capture, probe, save
from report import check, sha, validate, verification
from suite import read, suite
from verification.export import ORIGINAL
from verification.replay_adapter import COMMAND, normalize, prepare
from worker import worker

ROOT = Path(".work/extra")
RELEASE = ROOT / ".work/ducks/tool"


def examples():
    validate(ORIGINAL)
    tasks = suite(read(ORIGINAL / "cases.json")["seed"])
    for c in read(ORIGINAL / "controls.json"):
        _, fid, kind = c["id"].split("-")
        if kind != "hard" or fid not in ("P01", "P02", "P03", "P04"):
            continue
        q = tasks[fid]
        index = q["inputs"].index(c["smallest"]["input"])
        check(index >= 3, "not withheld")
        yield (
            fid,
            dict(
                q,
                **{k: [q[k][i] for i in (0, 1, index)] for k in ("inputs", "expected")},
            ),
        )


def run():
    probe()
    rows = []
    for fid, q in examples():
        for kind in ("good", "hard"):
            port = q["ports"][kind]
            files, _ = prepare(q, port)
            for owner in ("agnogad", "srsjony", "ducks"):
                if owner == "ducks":
                    with contextlib.chdir(ROOT):
                        raw = capture(worker(COMMAND, files, "ducks"))
                    result = normalize(q, raw)
                else:
                    raw = capture(
                        agnogad(q, port)
                        if owner == "agnogad"
                        else invoke(owner, q, port)
                    )
                    result = verification(q, raw, "fixed")
                save(ROOT / f"{fid}-{kind}-{owner}.json", raw)
                row = {
                    "task": fid,
                    "candidate": kind,
                    "owner": owner,
                    "inputs": q["inputs"],
                    "outcome": result["reason"],
                    "witnesses": result["witnesses"],
                }
                print(fid, kind, owner, row["outcome"], row["witnesses"], flush=True)
                rows.append(row)
    save(ROOT / "boundary.json", {"release": sha(RELEASE), "rows": rows})


if __name__ == "__main__":
    run()
