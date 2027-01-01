"""Check the local deadline reports and export only normalized observations."""

import json
import re
from collections import Counter

from judge import digest
from report import check, sha
from studies.discovery import (
    BODIES,
    GRID,
    LIMIT,
    MAIN,
    OUT,
    RELEASE,
    SEEDS,
    Q,
    mismatch,
    port,
)
from studies.sampling import sample
from suite import dump, read

OWNERS = (
    "agnogad",
    "cmdr-chara",
    "srsjony",
    "haalp",
    "lw-xiong",
    "nazeeh111",
    "vincentkoc",
    "QromaDigital",
)


def native(owner, kind, seed, raw, *, task=Q, fault=mismatch):
    text = raw["stdout"]
    witnesses = []
    if owner == "haalp":
        check(f"Seed {seed}," in text, "paint seed")
        detected = "1 differ," in text
        if detected:
            witnesses = [
                list(map(int, a))
                for a in re.findall(
                    re.escape(task['name']) + r'\((-?\d+), (-?\d+)\): original {"ok":true}, Blood {"ok":false}',
                    text,
                )
            ]
        else:
            check(
                "1 painted, 0 differ" in text and "128 inputs" in text, "paint control"
            )
    elif owner == "cmdr-chara":
        check(text.strip() == "PASS test 128 fuzz samples", "inspect command failure")
        detected = False
    else:
        data = json.loads(text)
        if owner == "lw-xiong":
            check(
                data["seed"] == seed
                and data["compiler"] == "0.0.26"
                and data["held_out_added"] == 128,
                "wrong gate",
            )
            detected = not data["passed"]
            matches = re.findall(
                r'case (\d+)" \{\s+assert app_' + re.escape(task['name']) + r'\((-?\d+), (-?\d+)\)',
                raw["stderr"],
            )
            inputs = {int(i): [int(x), int(y)] for i, x, y in matches}
            check(
                len(inputs) == 155 and "executed=155 " in data["tests"]["summary"],
                "missing gate rows",
            )
            for msg in data["tests"]["failures"]:
                if m := re.match(r"blood_port\.app:" + re.escape(task["name"]) + r" case (\d+) ", msg):
                    witnesses.append(inputs[int(m[1])])
        elif owner == "nazeeh111":
            detected = data["status"] == "mismatch"
            if detected:
                check(
                    data["seed"] == seed and len(data["input"]["inputs"]) == 128,
                    "verify sample",
                )
                diff = data["difference"]
                check(
                    diff["actual"] is False and diff["expected"] is True,
                    "wrong difference",
                )
                witnesses = [data["input"]["inputs"][int(diff["path"].split("/")[-1])]]
            else:
                check(
                    data["status"] == "sampled"
                    and data["sampling"]["count"] == 128
                    and data["sampling"].get("seed", 42) == seed
                    and data["verified_samples"] == 128,
                    "verification incomplete",
                )
        elif owner == "vincentkoc":
            check(
                data["seed"] == seed
                and data["total"] == 259
                and data["groups"] == {"recorded": 3, "fresh": 128, "near": 128},
                "gate counts",
            )
            detected = data["status"] == "FAIL"
            if detected:
                w = data["first_mismatch"]
                check(
                    w["actual"] is False and w["expected"] is True,
                    "unexpected direction",
                )
                witnesses = [w["args"]]
            else:
                check(
                    data["status"] == "PASS" and data["matched"] == 259, "gate failed"
                )
        elif owner == "QromaDigital":
            check(
                data["seed"] == seed
                and data["cases"] >= 128
                and data["passed"] + data["failed"] == data["cases"]
                and not data["missing"],
                "empty or partial fuzz",
            )
            detected = data["failed"] > 0
            witnesses = [
                w["args"]
                for w in data["mismatches"]
                if w["actual"] == {"ok": False} and w["expected"] == {"ok": True}
            ]
        elif owner == "srsjony":
            check(
                data["seed"] == seed
                and data["matched"] == data["total"] == 128
                and data["ok"]
                and not data["mismatches"],
                "inspect function fuzz result",
            )
            detected = False
        else:
            check(
                owner == "agnogad"
                and data["seed"] == seed
                and data["matched"] + data["failed"] == data["checked"] == 128
                and data["failed"] == len(data["failures"])
                and data["passed"] is (data["failed"] == 0),
                "inspect stdin fuzz result",
            )
            detected = not data["passed"]
            for failure in data["failures"]:
                check(
                    failure["category"] == "content"
                    and failure["original_exit_code"] == failure["port_exit_code"] == 0
                    and failure["original_output"] == "true"
                    and failure["port_output"] == "false",
                    "invalid stdin disagreement",
                )
                witnesses.append(json.loads(failure["input"]))
    check(
        raw["exit"] == int(detected) and detected == bool(witnesses),
        "verdict disagrees with witnesses",
    )
    for a in witnesses:
        check(
            len(a) == 2
            and all(type(x) == int for x in a)
            and fault(kind, a)
            and a not in task["inputs"][:3],
            "invalid witness",
        )
    valid = [a for a in witnesses if tuple(a) in GRID]
    return valid[0] if valid else witnesses[0] if witnesses else None


def verify_capture(raw, batch, kind):
    data = json.loads(raw["stdout"])["data"]
    observed = [int(x["case"].removeprefix("row")) for x in data["failures"]]
    expected = [i for i, a in enumerate(batch) if mismatch(kind, a)]
    check(
        sorted(observed) == expected
        and data["total"] == len(batch)
        and data["matched"] == len(batch) - len(expected)
        and raw["exit"] == (4 if expected else 0),
        "capture verdict drift",
    )
    return [batch[i] for i in expected]


def collect():
    rows = []
    for kind in BODIES:
        data = read(OUT / f"grid-{kind}.json")
        check(
            data["tool"] == sha(RELEASE)
            and data["unit"]
            == digest((port(kind) + MAIN.replace("ARGS", "a[0], a[1]")).encode()),
            "wrong replay identity",
        )
        check(
            dump(data["inputs"]) == dump(GRID)
            and dump(data["expected"]) == dump([x <= y for x, y in GRID]),
            "wrong grid",
        )
        check(
            data["observed"]
            == [dump((x <= y) != mismatch(kind, (x, y))) for x, y in GRID],
            "wrong port output",
        )
        actual = []
        for i in range(0, len(GRID), LIMIT):
            actual.extend(
                verify_capture(
                    read(OUT / f"replay-{kind}-{i}.json"), GRID[i : i + LIMIT], kind
                )
            )
        check(dump(actual) == dump(data["failures"]), "grid witness drift")
        for seed in SEEDS:
            for owner in OWNERS:
                raw = read(OUT / f"{owner}-{kind}-{seed}.json")
                witness = native(owner, kind, seed, raw)
                rows.append(
                    {"owner": owner, "kind": kind, "seed": seed, "witness": witness}
                )
            for policy in ("uniform", "neighbors"):
                batch = sample(policy, seed)
                failures = verify_capture(
                    read(OUT / f"{policy}-{kind}-{seed}.json"), batch, kind
                )
                rows.append(
                    {
                        "owner": "ducks/" + policy,
                        "kind": kind,
                        "seed": seed,
                        "witness": failures[0] if failures else None,
                    }
                )
    return rows


def traces():
    for owner in ("cmdr-chara", "agnogad"):
        for seed in SEEDS:
            r = read(OUT / f"trace-{owner}-{seed}.json")
            check(native(owner, "good", seed, r) is None, "trace control")
            lines = r["stderr"].split("TRACE\n")[1].splitlines()
            pairs = {tuple(json.loads(s)) for s in lines}
            fresh = pairs.intersection(GRID).difference(map(tuple, Q["inputs"][:3]))
            yield {
                "owner": owner,
                "seed": seed,
                "valid_calls": len(lines),
                "fresh": sorted(fresh),
            }


if __name__ == "__main__":
    rows = collect()
    for owner in dict.fromkeys(r["owner"] for r in rows):
        print(
            owner,
            Counter(r["kind"] for r in rows if r["owner"] == owner and r["witness"]),
        )
    print(list(traces()))
    (OUT / "summary.json").write_text(
        dump({"rows": rows, "traces": list(traces())}) + "\n"
    )
