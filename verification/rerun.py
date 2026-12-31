"""Repeat only track B from the first public snapshot, adding the corrected release."""

import contextlib
import fcntl
import os
import random
from pathlib import Path as P

from adapters import agnogad, invoke
from judge import digest
from pilot import capture, fingerprint, now, probe, save
from report import BASE, check, lines, sha, validate
from suite import dump, read, suite
from verification.replay_adapter import BUILD, prepare, verify
from worker import BLOOD, IMAGE, worker

ID = "bs02-20261231"
ORIGINAL = BASE / "bs01-20261231"
ROOT = P("runs") / ID
TOOLS = ["agnogad", "srsjony", "ducks"]


def tasks():
    old = read(ORIGINAL / "plan.json")
    qs = suite(read(ORIGINAL / "cases.json")["seed"])
    order = [(fid, k) for fid in old["fixed"] for k in qs[fid]["ports"]]
    random.Random(old["shuffle"]).shuffle(order)
    check(digest(order) == old["order"], "original blind order changed")
    for n, (fid, k) in enumerate(order):
        start = n % len(TOOLS)
        for owner in TOOLS[start:] + TOOLS[:start]:
            yield fid, k, owner, "fixed", qs[fid]
        if fid in old["discovery"]:
            yield fid, k, "srsjony", "discovery", qs[fid]


def plan():
    validate(ORIGINAL)
    old = read(ORIGINAL / "plan.json")
    bins = {
        o: sha((BUILD if o == "ducks" else P(".")) / ".work" / o / "tool")
        for o in TOOLS
    }
    for o in TOOLS[:2]:
        check(bins[o] == old["tools"][o], "other verifier changed")
    check(bins["ducks"] != sha(P(".work/ducks/tool")), "unpatched binary")
    check(
        sha(BLOOD / "blood") == old["compiler"] and IMAGE == old["image"],
        "worker changed",
    )
    check(
        fingerprint(P("adapters")) == old["files"]["adapters"],
        "original adapters changed",
    )
    inv = {x["owner"]: x for x in read(ORIGINAL / "inventory.json")}
    return dict(
        id=ID,
        track="B",
        original=ORIGINAL.name,
        original_snapshot=sha(ORIGINAL / "checksums.txt"),
        protocol=1,
        blood=old["blood"],
        compiler=old["compiler"],
        image=IMAGE,
        order=[t[:4] for t in tasks()],
        tools=bins,
        pins={
            o: dict(id=inv[o]["id"], commit=inv[o]["commit"], release=inv[o]["release"])
            for o in TOOLS
        },
        files={
            f: sha(P(f))
            for f in [
                "verification/compiler.patch",
                "verification/replay_adapter.py",
                "verification/rerun.py",
                "verification/protocol.md",
                "worker.py",
                "report.py",
                "scripts/build-verifier.sh",
            ]
        },
        adapters=old["files"]["adapters"],
        inputs=old["inputs"],
        answers=old["answers"],
        attempts=1,
        shuffle=old["shuffle"],
        affiliation="We maintain ducks/rewrite-in-blood. This local build includes the attached compiler policy patch.",
    )


def run():
    os.umask(0o077)
    ROOT.mkdir(parents=True, exist_ok=True)
    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)
    lock = (ROOT / ".lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    p = plan()
    if (ROOT / "freeze.json").exists():
        check(
            digest(p)
            == read(ROOT / "freeze.json")["sha256"]
            == digest(read(ROOT / "plan.json")),
            "campaign drift",
        )
    else:
        env = probe()
        with contextlib.chdir(BUILD):
            env["versions"]["ducks"] = capture(worker("/tool --version", owner="ducks"))
        check(all(not x["exit"] for x in env["versions"].values()), "bad worker")
        check("Python 3.14.10" in env["worker"]["stdout"], "runtime changed")
        save(ROOT / "environment.json", env)
        save(ROOT / "plan.json", p)
        save(ROOT / "freeze.json", dict(utc=now(), sha256=digest(p)))
    if (ROOT / "complete.json").exists():
        check(fingerprint(logs) == read(ROOT / "complete.json")["logs"], "log drift")
        return
    journal = ROOT / "attempts.jsonl"
    done = {
        x["id"]: x["digest"]
        for x in (lines(journal) if journal.exists() else [])
        if "digest" in x
    }
    with journal.open("a") as f:
        for fid, k, o, mode, q in tasks():
            key = "-".join([mode, fid, k, o])
            path = logs / (key + ".json")
            if key in done:
                check(sha(path) == done[key], "observation drift")
                continue
            print(now(), key, flush=True)
            f.write(dump(dict(id=key, start=now())) + "\n")
            f.flush()
            port = q["ports"][k]
            if o == "ducks":
                files, build = prepare(q, port)
                raw = verify(files)
                raw.update(files=files, build=build)
            elif o == "agnogad":
                raw = capture(agnogad(q, port))
            else:
                raw = capture(invoke(o, q, port, mode == "discovery"))
            raw.update(
                id=key, port=digest(port.encode()), source=digest(q["source"].encode())
            )
            save(path, raw)
            f.write(dump(dict(id=key, end=now(), digest=sha(path))) + "\n")
            f.flush()
    save(ROOT / "complete.json", dict(utc=now(), logs=fingerprint(logs)))


if __name__ == "__main__":
    run()
