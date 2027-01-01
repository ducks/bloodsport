"""Check both released verify commands against native discovery at every input."""

import json
import shutil

from pilot import save
from report import check, sha
from studies.releases import DRIVER, NEW, OUT, RELEASE, UNIT, replay
from studies.revisit import FAULTS
from studies.tasks import TASKS
from suite import dump, read


def verified(raw, inputs, failures):
    result = json.loads(raw["stdout"])["data"]
    last = json.loads(raw["stderr"].splitlines()[-1])
    if failures:
        check(raw["exit"] == last["data"]["code"] == 4, "mismatch exit")
        errors = json.loads(last["data"]["message"].split(": ", 1)[1])
        check(errors == result["failures"], "import vs verify")
    else:
        check(raw["exit"] == 0 and last["data"]["summary"] == result, "pass")
    check(result["total"] == len(inputs), "total")
    check(result["matched"] == len(inputs) - len(failures), "matched")
    check([inputs[int(f["case"][3:])] for f in result["failures"]] == failures, "rows")


def run():
    root = OUT / "recheck"
    binary = root / ".work/ducks/tool"
    binary.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(NEW, binary)
    check(sha(binary) == sha(NEW) != sha(RELEASE), "release mixup")
    tasks = {task[0]: task for task in TASKS}
    for row in read(OUT / "deadline.json") + read(OUT / "summary.json"):
        name = row["task"]
        key = f"{name}-{row['seed']}-{int(row['faulty'])}"
        raw = read(OUT / f"{key}-new.json")
        data = json.loads(raw["stdout"])
        check(data["version"] == "20270101.0.0" and data["seed"] == row["seed"], key)
        check(data["inputs"] == row["inputs"] and data["compared"] == 128, key)
        check([f["input"] for f in data["failures"]] == row["failures"], key)
        check(data.get("reduced", {}).get("input") == row["reduced"], key)
        if name in tasks:
            _, bounds, py, good, bad = tasks[name]
        else:
            bounds, py, good, bad = (-16, 16), "x <= y", "x <= y", FAULTS.get(name)
        contract = dict(parameters=[dict(name=k, min=bounds[0], max=bounds[1]) for k in "xy"])
        task = dict(source=f"def test(x,y): return {py}\n", trap=dump(contract))
        port = UNIT.replace("EXPR", bad if row["faulty"] else good)
        new = replay(row["inputs"], data["expected"], data["observed"], port, task, DRIVER, root)
        save(OUT / f"{key}-verify.json", new)
        for response in [new, read(OUT / f"{key}-old.json")]:
            verified(response, row["inputs"], row["failures"])
        print(key, "both verified", flush=True)


if __name__ == "__main__":
    run()
