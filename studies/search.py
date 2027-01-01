"""Each native generator gets the same deadline predicate and no failing examples."""

import contextlib
import sys

from pilot import capture, save
from studies.discovery import BODIES, LIMIT, OUT, ROOT, SEEDS, Q, port
from suite import dump
from verification.replay_adapter import MAIN
from worker import worker

SCRIPTS = {
    "vincentkoc": (
        """mkdir trial; cd trial
cp /input/app.py .
node /tool/bin/blood-anything.mjs bridge app.py within_deadline out --cases /input/examples.json --port /input/candidate >&2
node /tool/bin/blood-anything.mjs record out >&2
set +e
node /tool/bin/blood-anything.mjs gate out --seed SEED --count COUNT --json""",
        "out/port.blood",
    ),
    "cmdr-chara": (
        """mkdir -p trial/.blood-anything trial/src; cd trial
cp /input/*.py /input/package.blood .
cp /input/plan.json .blood-anything/
cp /input/candidate src/main.blood
blood build -o executable >&2
set +e
PYTHONPATH=/tool/parsers python3 /tool/ba.py fuzz . --unit test --count COUNT --seed SEED
rc=$?
if test -e .blood-anything/test.failure.json; then cat .blood-anything/test.failure.json; fi
(exit "$rc")""",
        "src/main.blood",
    ),
    "nazeeh111": (
        """mkdir trial; cd trial
cp /input/app.py .
python3 /tool/bin/blood-anything translate app.py out >&2
cp /input/candidate out/port/port.blood
set +e
python3 /tool/bin/blood-anything verify out --count COUNT --seed SEED --json""",
        "out/port/port.blood",
    ),
    "srsjony": (
        """/tool init trial --lang python --file app.py --fn within_deadline --sig '(t: i64, limit: i64) -> bool' >&2
cd trial
cp /input/app.py .
/tool scaffold >&2
cp /input/rows cases.jsonl
cp /input/candidate blood/src/port.blood
set +e
/tool --json fuzz --count COUNT --seed SEED --show COUNT""",
        "blood/src/port.blood",
    ),
    "agnogad": (
        """mkdir trial; cd trial
cp /input/*.py .
/tool bridge bloodport --cmd "python3 run.py" --effects Console >&2
/tool record bloodport --no-edge-cases --cases /input/cases --cmd "python3 run.py" >&2
cp /input/candidate blood/bloodport/src/port.blood
/tool build bloodport >&2
set +e
/tool fuzz bloodport --iterations COUNT --seed SEED --json""",
        "blood/bloodport/src/port.blood",
    ),
    "lw-xiong": (
        """mkdir trial; cd trial
cp /input/app.py .
python3 /tool/blood_anything.py transfuse . --inputs /input/extra.json >&2
cp /input/candidate blood/port.blood
set +e
python3 /tool/blood_anything.py gate . --held-out COUNT --seed SEED --json""",
        "blood/port.blood",
    ),
    "haalp": (
        """mkdir trial cache
cp /input/app.py trial/
export PAINT2BLOOD_HOME=/tool PAINT2BLOOD_CACHE=/tmp/cache
/tool/tool prime trial out >&2
cp /input/candidate out/src/app_.blood
cd trial
set +e
/tool/tool check ../out --cases COUNT --seed SEED""",
        "../out/src/app_.blood",
    ),
}


def probe(owner, kind, seed, trace=False, *, task=Q, bodies=BODIES, make_port=port):
    script, path = SCRIPTS[owner]
    body = bodies[kind]
    public = task["inputs"][:3]
    files = {"app.py": task["source"]}
    if owner == "vincentkoc":
        files["examples.json"] = dump(public)
        files["candidate"] = (
            "pub fn port(t: i64, limit: i64) -> bool {\n    " + body + "\n}\n"
        )
    elif owner == "cmdr-chara":
        files["candidate"] = make_port(kind) + MAIN.replace("ARGS", "a[0], a[1]").replace(
            "    let y =", "    if a.len() != 2 { return 2 }\n    let y ="
        )
        files["package.blood"] = (
            'Package { name: "test", version: "0.1.0", entry: "bloodport.main" }'
        )
        files["plan.json"] = dump(
            {
                "units": {
                    "test": {
                        "original": ["python3", "run.py"],
                        "blood": ["./executable"],
                        "cases": [
                            {"id": f"row{i}", "stdin": dump(a)}
                            for i, a in enumerate(public)
                        ],
                    }
                }
            }
        )
    elif owner == "nazeeh111":
        import re

        code = re.sub(r"\b(t|limit)\b", r"v_\1", body)
        files["candidate"] = (
            '// app.py:1\n@export("port_within_deadline")\npub fn port_within_deadline(v_t: i32, v_limit: i32) -> bool {\n    return ('
            + code
            + ")\n}\n"
        )
    elif owner == "srsjony":
        files["candidate"] = make_port(kind)
        files["rows"] = "".join(
            dump({"fn": task["name"], "args": a, "ok": y}) + "\n"
            for a, y in zip(public, task["expected"][:3], strict=True)
        )
    elif owner == "agnogad":
        files["candidate"] = make_port(kind) + MAIN.replace("ARGS", "a[0], a[1]").replace(
            "    let y =", "    if a.len() != 2 { return 2 }\n    let y ="
        )
        files["cases"] = "".join(
            dump({"id": "row" + str(i), "input": dump(a)}) + "\n"
            for i, a in enumerate(public)
        )
    elif owner == "lw-xiong":
        files["extra.json"] = dump({"app:within_deadline": public})
        files["candidate"] = (
            "namespace blood_port\n\npub fn app_within_deadline(t: i64, limit: i64) -> bool {\n    "
            + body
            + "\n}\n"
        )
    else:
        files["candidate"] = (
            "namespace app_\n\npub fn within_deadline(t: i64, limit: i64) -> bool fails { paint.Raise } {\n    "
            + body
            + "\n}\n"
        )
    if owner in ("cmdr-chara", "agnogad"):
        files["run.py"] = """import json,sys,app
try:
    a=json.load(sys.stdin)
    if type(a)!=list or len(a)!=2 or not all(type(x)==int and -(2**63)<=x<2**63 for x in a): sys.exit(2)
except (ValueError,RecursionError):
    sys.exit(2)
print(json.dumps(app.within_deadline(*a)),end="")
"""
    if trace:
        # Only trace calls after recording. Do not alter stdin, output or exit codes.
        files["run.py"] = files["run.py"].replace(
            "print(json.dumps",
            'with open("/tmp/valid", "a") as f: print(json.dumps(a), file=f)\nprint(json.dumps',
        )
        script = script.replace("set +e", ": > /tmp/valid\nset +e")
        script += '\nrc=$?; echo TRACE >&2; cat /tmp/valid >&2; (exit "$rc")'
    script = script.replace("SEED", str(seed)).replace("COUNT", str(LIMIT))
    if owner == "lw-xiong":
        script += '\nstatus=$?; cat blood/port_tests.blood >&2; (exit "$status")'
    script += (
        "\nstatus=$?\ncmp /input/app.py app.py && cmp /input/candidate "
        + path
        + ' || exit 119\nexit "$status"'
    )
    script = script.replace("within_deadline", task["name"])
    files = {k: v.replace("within_deadline", task["name"]) for k, v in files.items()}
    with contextlib.chdir(ROOT if owner in ("haalp", "cmdr-chara") else "."):
        return capture(worker(script, files, owner, timeout=120))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    if sys.argv[1:] == ["--trace"]:
        for owner in ("cmdr-chara", "agnogad"):
            for seed in SEEDS:
                raw = probe(owner, "good", seed, trace=True)
                save(OUT / f"trace-{owner}-{seed}.json", raw)
                print(
                    owner,
                    seed,
                    raw["exit"],
                    raw["stderr"].split("TRACE")[-1][:100],
                    flush=True,
                )
        sys.exit(0)
    for owner in sys.argv[1:]:
        for seed in SEEDS:
            for kind in BODIES:
                path = OUT / f"{owner}-{kind}-{seed}.json"
                raw = probe(owner, kind, seed)
                save(path, raw)
                print(
                    path.name,
                    raw["exit"],
                    raw["stdout"][:65],
                    raw["stderr"][-80:],
                    flush=True,
                )
                if raw["exit"] not in (0, 1) or (kind == "good" and raw["exit"] != 0):
                    raise SystemExit("Inspect setup or control failure")
