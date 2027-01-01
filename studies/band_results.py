"""Validate the nine native reports and publish only normalized witnesses."""
import json

from pilot import save
from report import check
from studies import band
from studies.band import BODIES, BUDGET, PUBLIC, SEEDS, TASK, mismatch
from studies.results import OWNERS, native
from suite import read

TOOLS = (*OWNERS, "ducks")


def within(a):
    return all(-16 <= x <= 16 for x in a)


def ducks(kind, seed, raw, fault=mismatch):
    d = json.loads(raw["stdout"])
    batch = d["inputs"]
    check(d["version"] == "20270101.0.0" and d["seed"] == seed and not d["replay"], "wrong run")
    check(len(batch) == len(set(map(tuple, batch))) == d["compared"] == BUDGET, "budget")
    check(all(len(a) == 2 and within(a) for a in batch), "domain")
    failures = [a for a in batch if fault(kind, a)]
    for pair, left, right in zip(batch, d["expected"], d["observed"], strict=True):
        expected = 0 <= pair[0] <= pair[1]
        check(json.loads(left) is expected, "reference")
        check(json.loads(right) is (expected != fault(kind, pair)), "candidate")
    check([v["input"] for v in d["failures"]] == failures, "failure list")
    check(raw["exit"] == (4 if failures else 0), "verdict")
    if failures:
        check(all(a in d["regression"] for a in failures), "lost witness")
        reduced = d["reduced"]["input"]
        check(within(reduced) and fault(kind, reduced), "reduction")
    return next((a for a in failures if a not in PUBLIC), None)


def validate(rows, bodies=BODIES, seeds=SEEDS, fault=mismatch):
    keys = {(r["owner"], r["kind"], r["seed"]) for r in rows}
    check(len(keys) == len(rows) and keys == {
        (o, k, s) for o in TOOLS for k in bodies for s in seeds
    }, "incomplete matrix")
    for r in rows:
        a = r["witness"]
        if a is not None:
            check(len(a) == 2 and all(type(x) is int for x in a)
                  and a not in PUBLIC and fault(r["kind"], a), "invalid witness")


def run(study=band, previous=()):
    rows = list(previous)
    prior = {(r["owner"], r["kind"], r["seed"]) for r in previous}
    batches = {}
    for owner in TOOLS:
        for seed in study.SEEDS:
            for kind in study.BODIES:
                if (owner, kind, seed) in prior:
                    continue
                path = study.OUT / f"{owner}-{kind}-{seed}.json"
                raw = read(path)
                if owner == "ducks":
                    witness = ducks(kind, seed, raw, study.mismatch)
                    batch = json.loads(raw["stdout"])["inputs"]
                    check(batch == batches.setdefault(seed, batch), "input drift")
                else:
                    witness = native(owner, kind, seed, raw, task=TASK, fault=study.mismatch)
                rows.append(dict(owner=owner, seed=seed, kind=kind, witness=witness))
    validate(rows, study.BODIES, study.SEEDS, study.mismatch)
    save(study.OUT / "summary.json", rows)
    for o in TOOLS:
        print(o, [sum(1 for r in rows if r["owner"] == o and r["kind"] == k
                      and r["witness"] and within(r["witness"])) for k in study.BODIES])


if __name__ == "__main__":
    run()
