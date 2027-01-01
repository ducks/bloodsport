"""Exercise paint2blood as a multi-function package with native JSONL dispatch."""

import contextlib
import json
import sys

from pilot import capture, save
from studies.scalars import ROOT, tasks
from suite import dump, same
from worker import worker

SCRIPT = """mkdir py cache
cp /input/app.py py/
export PAINT2BLOOD_HOME=/tool PAINT2BLOOD_CACHE=/tmp/cache
/tool/tool prime py out >&2
/tool/tool draft out --seed 912 >&2
cd out
blood build -o /tmp/ports >&2
/tmp/ports < /input/rows
"""


def run():
    root = ROOT.with_name("extra-native") if sys.argv[1:] == ["--native"] else ROOT
    requests = []
    for q in tasks():
        for x, y in q["inputs"]:
            requests.append("app." + q["name"] + "\t" + dump({"a0": x, "a1": y}) + "\n")
    files = {
        "app.py": "\n".join(q["source"] for q in tasks()),
        "rows": "".join(requests),
    }
    with contextlib.chdir(root):
        raw = capture(worker(SCRIPT, files, "haalp", timeout=180))
    save(root / "paint.json", raw)
    print(raw["exit"], raw["stderr"][-1300:], raw["stdout"][:100])
    if raw["exit"]:
        return
    lines = iter(raw["stdout"].splitlines())
    for q in tasks():
        actual = [json.loads(next(lines)) for _ in q["inputs"]]
        print(
            q["name"],
            sum(same(a, {"ok": y}) for a, y in zip(actual, q["expected"], strict=True)),
            actual[0],
        )
    assert next(lines, None) is None


if __name__ == "__main__":
    run()
