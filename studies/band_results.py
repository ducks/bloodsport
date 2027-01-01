"""Validate the nine native reports and publish only normalized witnesses."""
import json

from pilot import save
from report import check
from studies.band import BODIES, BUDGET, OUT, PUBLIC, SEEDS, TASK, mismatch
from studies.results import OWNERS, native
from suite import read

TOOLS = (*OWNERS, "ducks")


def within(a):
    return all(-16 <= x <= 16 for x in a)


def ducks(kind, seed, raw):
    d = json.loads(raw["stdout"])
    batch = d["inputs"]
    check(d["version"] == "20270101.0.0" and d["seed"] == seed and not d["replay"], "wrong run")
    check(len(batch) == len(set(map(tuple, batch))) == d["compared"] == BUDGET, "budget")
    check(all(len(a) == 2 and within(a) for a in batch), "domain")
    failures = [a for a in batch if mismatch(kind, a)]
    for pair, left, right in zip(batch, d["expected"], d["observed"], strict=True):
        expected = 0 <= pair[0] <= pair[1]
        check(json.loads(left) is expected, "reference")
        check(json.loads(right) is (expected != mismatch(kind, pair)), "candidate")
    check([v["input"] for v in d["failures"]] == failures, "failure list")
    check(raw["exit"] == (4 if failures else 0), "verdict")
    if failures:
        check(all(a in d["regression"] for a in failures), "lost witness")
        reduced = d["reduced"]["input"]
        check(within(reduced) and mismatch(kind, reduced), "reduction")
    return next((a for a in failures if a not in PUBLIC), None)


def validate(rows):
    keys = {(r["owner"], r["kind"], r["seed"]) for r in rows}
    check(len(keys) == len(rows) and keys == {
        (o, k, s) for o in TOOLS for k in BODIES for s in SEEDS
    }, "incomplete matrix")
    for r in rows:
        a = r["witness"]
        if a is not None:
            check(len(a) == 2 and all(type(x) is int for x in a)
                  and a not in PUBLIC and mismatch(r["kind"], a), "invalid witness")


def run():
    rows = []
    batches = {}
    for owner in TOOLS:
        for seed in SEEDS:
            for kind in BODIES:
                path = OUT / f"{owner}-{kind}-{seed}.json"
                raw = read(path)
                if owner == "ducks":
                    witness = ducks(kind, seed, raw)
                    batch = json.loads(raw["stdout"])["inputs"]
                    check(batch == batches.setdefault(seed, batch), "input drift")
                else:
                    witness = native(owner, kind, seed, raw, task=TASK, fault=mismatch)
                rows.append(dict(owner=owner, seed=seed, kind=kind, witness=witness))
    validate(rows)
    save(OUT / "summary.json", rows)
    for o in TOOLS:
        print(o, [sum(1 for r in rows if r["owner"] == o and r["kind"] == k
                      and r["witness"] and within(r["witness"])) for k in BODIES])


if __name__ == "__main__":
    run()
