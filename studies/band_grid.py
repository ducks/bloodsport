"""Independent exhaustive check of the authored expressions, outside scoring."""

import json
from itertools import product

from pilot import capture, save
from report import check
from studies import band
from verification.replay_adapter import MAIN
from worker import worker

SCRIPT = """
mkdir -p project/src
cd project
cp /input/port src/main.blood
cp /input/package.blood .
blood build -o /tmp/app >&2
python3 /input/oracle.py
"""
ORACLE = """
import itertools, json, subprocess
failed = []
for pair in itertools.product(range(-16, 17), repeat=2):
    value = subprocess.check_output(["/tmp/app"],input=json.dumps(pair).encode())
    if json.loads(value) is not within_band(*pair):
        failed.append(pair)
print(json.dumps(failed))
"""


def run(study=band):
    study.OUT.mkdir(exist_ok=True)
    for kind in study.BODIES:
        raw = capture(worker(SCRIPT, {
            "package.blood": 'Package { name: "bout", version: "0.1.0", entry: "bloodport.main" }',
            "port": study.port(kind) + MAIN.replace("ARGS", "a[0], a[1]"),
            "oracle.py": band.SOURCE + ORACLE,
        }, timeout=120))
        save(study.OUT / f"grid_{kind}.json", raw)
        check(raw["exit"] == 0, raw["stderr"][-500:])
        failures = json.loads(raw["stdout"])
        expected = [list(a) for a in product(range(-16, 17), repeat=2) if study.mismatch(kind, a)]
        check(failures == expected, "grid mismatch")
        print(kind, len(failures), flush=True)


if __name__ == "__main__":
    run()
