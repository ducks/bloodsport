"""Additional local probes. Separate Python function and command workflows."""

import contextlib
import inspect
import itertools
import random
import tempfile
from pathlib import Path

from adapters import invoke
from judge import artifact, digest, score
from pilot import capture, save
from suite import dump
from suite import wrap as wrap_port
from worker import compile_port, execute, worker

ROOT = Path(".work/extra")


def distance(x: int, y: int) -> int:
    if x < y:
        return y - x
    return x - y


def larger(x: int, y: int) -> int:
    if x >= y:
        return x
    return y


def crosses_zero(x: int, y: int) -> int:
    if x < 0 and y >= 0:
        return 1
    return 0


def bucket(x: int, y: int) -> int:
    return x // y


def wrap(x: int, y: int) -> int:
    return x % y


def capped_sum(x: int, y: int) -> int:
    total = x + y
    if total > 10:
        return 10
    if total < -10:
        return -10
    return total


TASKS = [
    (distance, lambda x, y: abs(x - y)),
    (larger, max),
    (crosses_zero, lambda x, y: int(x < 0 <= y)),
    (bucket, lambda x, y: divmod(x, y)[0]),
    (wrap, lambda x, y: x - y * (x // y)),
    (capped_sum, lambda x, y: max(-10, min(10, x + y))),
]


def tasks():
    for function, oracle in TASKS:
        name = function.__name__
        src = inspect.getsource(function)
        positive = name in ("bucket", "wrap")
        inputs = [[1, 3], [5, 2], [2, 2], [-1, 2], [-16, 3], [16, 1], [0, 1]]
        if not positive:
            inputs.extend(
                [[0, 0], [-16, -16], [16, 16], [16, -16], [-16, 16], [-1, 0], [0, -1]]
            )
        pool = [
            list(p)
            for p in itertools.product(
                range(-16, 17), range(1, 9) if positive else range(-16, 17)
            )
            if list(p) not in inputs
        ]
        inputs.extend(random.Random(912).sample(pool, 51 - len(inputs)))
        expected = [oracle(*a) for a in inputs]
        assert expected == [function(*a) for a in inputs]
        yield {
            "name": name,
            "source": src,
            "sig": "(x: i64, y: i64) -> i64",
            "params": {"x": "i64", "y": "i64"},
            "inputs": inputs,
            "expected": expected,
            "trap": "x and y are integers from -16 to 16."
            + (" y is positive, at most 8." if positive else ""),
        }


def command(q):
    files = {
        "app.py": q["source"],
        "main.py": "import sys\nfrom app import "
        + q["name"]
        + "\nprint("
        + q["name"]
        + "(int(sys.argv[1]), int(sys.argv[2])))\n",
        "cases.json": dump(
            {"cases": [{"args": list(map(str, a)), "stdin": ""} for a in q["inputs"]]}
        ),
    }
    with contextlib.chdir(ROOT):
        return capture(
            worker(
                "cp /input/* .; PYTHONPATH=/tool/parsers python3 /tool/ba.py app convert main.py draft --cases cases.json",
                files,
                "cmdr-chara",
            )
        )


def translate(owner, q):
    if owner in ("vincentkoc", "lw-xiong"):
        return capture(
            invoke(owner, q)
        ), "port" if owner == "vincentkoc" else "app_" + q["name"]
    files = {
        "app.py": q["source"],
        "cases.json": dump(q["inputs"][:3]),
        "domain.txt": q["trap"],
    }
    if owner == "nazeeh111":
        return capture(
            worker(
                "cp /input/* .; python3 /tool/bin/blood-anything translate app.py draft >&2; cat draft/port/port.blood",
                files,
                owner,
            )
        ), "port_" + q["name"]
    raise ValueError(owner)


def exported_package(src, name, exe):
    # Preserve the generated C export declaration when adding our CLI entry.
    package = (
        'Package { name: "translated", version: "0.1.0", entry: "bout.main", ffi: Ffi { symbols: ["'
        + name
        + '"] } }'
    )
    record, binary = worker(
        "cd /input; blood build -o /tmp/app >&2; cat /tmp/app",
        {"src/app.blood": src, "package.blood": package},
        build=True,
    )
    if record["exit"] == 0:
        if not binary.startswith(b"\x7fELF"):
            raise ValueError("missing ELF")
        exe.write_bytes(binary)
        exe.chmod(0o700)
    return record


def run(owner, q):
    if owner == "cmdr-chara":
        raw = command(q)
        return raw, {"exit": raw["exit"], "native": raw["stdout"][:120]}
    gen, name = translate(owner, q)
    src = gen["stdout"] if not gen["exit"] else ""
    raw = {"generation": gen, "artifact": artifact(src, name)}
    if raw["artifact"] == "generated":
        spec = dict(q, params={"x": "i32", "y": "i32"}) if owner == "nazeeh111" else q
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "app"
            unit = wrap_port(spec, src, name)
            raw["build"] = (
                exported_package(unit, name, exe)
                if owner == "nazeeh111"
                else compile_port(unit, exe)
            )
            if not raw["build"]["exit"]:
                raw["calls"] = [capture(execute(exe, a)) for a in q["inputs"]]
    return raw, score(q, raw)


if __name__ == "__main__":
    import sys

    for owner in sys.argv[1:]:
        for q in tasks():
            raw, result = run(owner, q)
            save(
                ROOT / (owner + "-" + q["name"] + ".json"),
                {"raw": raw, "result": result, "fixture": digest(q)},
            )
            print(owner, q["name"], result, flush=True)
