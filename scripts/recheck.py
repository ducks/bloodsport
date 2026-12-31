"""Rebuild one saved artifact with the original ABI, then exercise one call."""

import os
import tempfile
from pathlib import Path as P

from judge import digest, measure
from pilot import capture
from report import BASE, check, dump, read, validate
from suite import wrap
from worker import BLOOD, compile_port, execute

rid = os.environ["RUN"]
key = os.environ["CASE"]
check(P(rid).name == rid and rid not in (".", ".."), "bad id")
d = BASE / rid
rows = validate(d)
row = next(r for r in rows + read(d / "controls.json") if r["id"] == key)
plan = read(d / "plan.json")
check(digest((BLOOD / "blood").read_bytes()) == plan["compiler"], "compiler changed")
fid = key.split("-")[1]
q = read(d / "cases.json")["fixtures"][fid]
name = "port"
if key.startswith("control-"):
    src = q["ports"][key.split("-")[-1]]
elif row.get("track") == "A" and row["tested"]:
    src = (P("runs") / rid / "artifacts" / (key + ".blood")).read_text()
    check(row["artifact"] == digest(src.encode()), "changed artifact")
    if key.endswith("-lw-xiong"):
        name = "app_" + q["name"]
else:
    raise SystemExit(
        "Choose a compiled Track A row or control. Use make case for other stages."
    )
i = (
    int(os.environ["INDEX"])
    if os.environ.get("INDEX")
    else q["inputs"].index(row["smallest"]["input"])
    if "smallest" in row
    else 0
)
check(0 <= i < len(q["inputs"]), "INDEX must be 0 through 50")
with tempfile.TemporaryDirectory() as tmp:
    exe = P(tmp) / "app"
    build = compile_port(wrap(q, src, name), exe)
    check(not build["exit"], build["stderr"])
    got = capture(execute(exe, q["inputs"][i]))
    prior = read(d / "observations.json")[key][i]
    check(
        got["exit"] == prior["exit"]
        and measure(got, q["expected"][i]) == measure(prior, q["expected"][i]),
        "observation changed",
    )
    print(
        key,
        "case",
        i,
        "input",
        dump(q["inputs"][i]),
        "expected",
        dump(q["expected"][i]),
        "observed",
        got["stdout"],
    )
