"""Compare the frozen releases on identical pairs, including native generation."""

import json
from pathlib import Path
from pilot import capture, save
from report import check, sha
from studies.discovery import MAIN, RELEASE, ROOT, replay
from studies.tasks import TASKS, BUDGET, SEEDS
from suite import dump
from worker import worker

NEW = Path(".work/new/src/rewrite-in-blood")
OUT = ROOT / "versions"
DRIVER = 'import json,sys,app\nprint(json.dumps(app.test(*json.load(sys.stdin))),end="")'
RUN = """
mkdir -p project/src
cd project
cp /input/port src/main.blood
cp /input/package.blood .
blood build -o /tmp/app >&2
cp /input/reference .
chmod +x reference
set +e
/tool/rewrite-in-blood discover /input --seed SEED --budget LIMIT --source /tmp/project/reference --target /tmp/app --output trial > /dev/null
status=$?
set -e
python3 /input/record.py
exit "$status"
"""
RECORD = """
import json, subprocess
report=json.load(open("trial/report.json"))
def observe(pair):
    return subprocess.check_output(["/tmp/app"],input=json.dumps(pair,separators=(",",":")).encode()).decode()
report["observed"]=[observe(pair) for pair in report["inputs"]]
report["expected"]=[json.dumps(test(*pair)) for pair in report["inputs"]]
if report["failures"]:
    report["regression"]=json.load(open("trial/regression.json"))
print(json.dumps(report))
"""
UNIT = """namespace bloodport
pub struct PortError { message: str }
pub fn port(x: i64, y: i64) -> bool fails { PortError } {
EXPR
}
""" + MAIN.replace("ARGS", "a[0], a[1]")


def trial(task, seed, faulty):
    name, (lo, hi), py, good, bad = task
    key = f"{name}-{seed}-{int(faulty)}"
    source = f"def test(x,y): return {py}\n"
    port = UNIT.replace("EXPR", bad if faulty else good)
    contract = dict(parameters=[dict(name=k, min=lo, max=hi) for k in "xy"])
    files = {
        "package.blood": 'Package { name: "bout", version: "0.1.0", entry: "bloodport.main" }',
        "discovery.json": dump(contract),
        "reference": "#!/usr/bin/python3\n" + source + DRIVER.replace(",app", "").replace("app.", ""),
        "record.py": source + RECORD,
        "port": port,
    }
    cmd = RUN.replace("SEED", str(seed)).replace("LIMIT", str(BUDGET))
    raw = capture(worker(cmd, files, "new", timeout=120))
    save(OUT / f"{key}-new.json", raw)
    check(raw["exit"] in (0, 4), raw["stderr"][-600:])
    data = json.loads(raw["stdout"])
    batch = data["inputs"]
    check(len(batch) == len(set(map(tuple, batch))) == BUDGET, "budget")
    check(all(len(r) == 2 and all(lo <= x <= hi for x in r) for r in batch), "domain")
    expected, observed = data["expected"], data["observed"]
    failures = [r for r, a, b in zip(batch, expected, observed, strict=True) if a != b]
    check(failures == [f["input"] for f in data["failures"]], "fresh comparison")
    check(raw["exit"] == (4 if failures else 0), "exit")
    check(faulty or not failures, "correct rejected")
    if failures:
        check(all(r in data["regression"] for r in failures), "lost regression")
    old = replay(batch, expected, observed, port, dict(source=source, trap=dump(contract)), DRIVER)
    save(OUT / f"{key}-old.json", old)
    check(old["exit"] == raw["exit"], old["stderr"][-500:])
    result = json.loads(old["stdout"])["data"]
    check(result["total"] == BUDGET and
          [batch[int(f["case"][3:])] for f in result["failures"]] == failures, "old replay")
    return dict(task=name, seed=seed, faulty=faulty, inputs=batch,
                failures=failures, reduced=data.get("reduced", {}).get("input"))


def run():
    check(sha(NEW) == "8e6d74de8a3e514f9f48d4a36824ea311866e2c0a1dbe377005377fc23b65fe7", "new")
    check(sha(RELEASE) == "4f8f9b045abd5316929400b1e5ee4ca30d7f1f89293e01147e850d159e215947", "old")
    OUT.mkdir(exist_ok=True)
    version = capture(worker("/tool/rewrite-in-blood --version", owner="new"))
    check("20270101.0.0" in version["stdout"], "release")
    rows = []
    for task in TASKS:
        for seed in SEEDS:
            for faulty in (False, True):
                row = trial(task, seed, faulty)
                print(task[0], seed, faulty, len(row["failures"]), flush=True)
                rows.append(row)
            check(rows[-1]["inputs"] == rows[-2]["inputs"], "candidate influenced inputs")
    save(OUT / "summary.json", rows)


if __name__ == "__main__":
    run()
