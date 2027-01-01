"""Local deadline probes. The generator and the replay verifier have distinct roles."""

import contextlib
import itertools
import json
import tempfile
from pathlib import Path

from adapters import captures
from judge import digest
from pilot import capture, save
from report import check, sha, validate
from studies.boundary import RELEASE, ROOT
from suite import dump, read
from verification.export import ORIGINAL
from verification.replay_adapter import COMMAND, MAIN, target
from worker import compile_port, worker

OUT = ROOT / "discovery"
SEEDS = (17, 42, 912)
LIMIT = 128
BODIES = {
    "good": "t <= limit",
    "strict": "t < limit",
    "zero": "t <= limit && (t != 0 || limit != 0)",
    "seven": "t <= limit && (t != 7 || limit != 7)",
}
Q = read(ORIGINAL / "cases.json")["fixtures"]["P01"]
GRID = list(itertools.product(range(-16, 17), repeat=2))


def port(kind):
    body = Q["ports"]["good"].replace("t <= limit", BODIES[kind])
    check(BODIES[kind] in body, "candidate")
    return body


def mismatch(kind, a):
    t, limit = a
    return t == limit and (
        kind == "strict" or kind == "zero" and t == 0 or kind == "seven" and t == 7
    )


def replay(batch, source, observed, unit, task=Q, driver=None, root=ROOT):
    # Combine captures in batches of at most 128, the release's schema limit.
    files = {}
    cases = []
    for i, (pair, left, right) in enumerate(zip(batch, source, observed, strict=True)):
        row = captures(
            dict(
                task,
                inputs=[pair],
                expected=[json.loads(left)],
                observed=[json.loads(right)],
            )
        )
        case = json.loads(row["artifacts/contracts.json"])["cases"][0]
        case["id"] = f"row{i}"
        cases.append(case)
        for key, value in row.items():
            if "row0" in key:
                files[key.replace("row0", case["id"])] = value
            elif i == 0:
                files[key] = value
    contracts = json.loads(files["artifacts/contracts.json"])
    files["artifacts/contracts.json"] = dump(dict(contracts, cases=cases))
    files.update({"candidate": unit, "app.py": task["source"], "run.py": driver or DRIVER})
    for path, field in [
        ("artifacts/review.json", {"files": ["app.py", "run.py"]}),
        ("captures/fixed/tools.json", {"source": ["python3", "run.py"]}),
    ]:
        files[path] = dump(dict(json.loads(files[path]), **field))
    with contextlib.chdir(root):
        return capture(worker(COMMAND, files, "ducks"))


DRIVER = 'import json,sys,app\nprint(json.dumps(app.within_deadline(*json.load(sys.stdin))),end="")'


def ground_truth():
    validate(ORIGINAL)
    OUT.mkdir(exist_ok=True)
    source = capture(
        worker(
            "cd /input; python3 -c 'import json,app; print(json.dumps([app.within_deadline(*a) for a in json.load(open(\"pairs\"))]))'",
            {"app.py": Q["source"], "pairs": dump(GRID)},
        )
    )
    check(source["exit"] == 0, "source execution")
    expected = json.loads(source["stdout"])
    check(dump(expected) == dump([x <= y for x, y in GRID]), "oracle")
    for kind in BODIES:
        unit = port(kind) + MAIN.replace("ARGS", "a[0], a[1]")
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / "test"
            info = compile_port(unit, exe)
            check(info["exit"] == 0, info["stderr"][:300])
            values = [target(exe, dump(a)) for a in GRID]
        check(
            all(
                v == dump(y != mismatch(kind, a))
                for a, v, y in zip(GRID, values, expected, strict=True)
            ),
            "unexpected behavior",
        )
        failures = []
        for start in range(0, len(GRID), LIMIT):
            part = slice(start, start + LIMIT)
            raw = replay(
                GRID[part], [dump(v) for v in expected[part]], values[part], unit
            )
            save(OUT / f"replay-{kind}-{start}.json", raw)
            result = json.loads(raw["stdout"])["data"]
            ids = [int(x["case"].removeprefix("row")) for x in result["failures"]]
            check(
                result["total"] == len(GRID[part])
                and result["matched"] == result["total"] - len(ids)
                and raw["exit"] == (4 if ids else 0),
                "invalid replay",
            )
            failures.extend(GRID[part][i] for i in ids)
        check(
            sorted(failures) == [a for a in GRID if mismatch(kind, a)], "replay verdict"
        )
        save(
            OUT / f"grid-{kind}.json",
            {
                "inputs": GRID,
                "expected": expected,
                "observed": values,
                "failures": failures,
                "tool": sha(RELEASE),
                "unit": digest(unit.encode()),
            },
        )
        print(kind, len(GRID), len(failures), flush=True)


if __name__ == "__main__":
    ground_truth()
