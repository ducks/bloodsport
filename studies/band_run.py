"""Use each native workflow with the frozen band task."""
import sys

from pilot import capture, save
from report import check, sha
from studies.band import BODIES, BUDGET, OUT, SEEDS, SOURCE, TASK, port
from studies.releases import NEW, RUN, RECORD, MAIN
from studies.search import probe
from suite import dump
from worker import worker


def ducks(kind, seed, make_port=port):
    check(sha(NEW) == "8e6d74de8a3e514f9f48d4a36824ea311866e2c0a1dbe377005377fc23b65fe7", "binary")
    contract = dict(parameters=[dict(name=k, min=-16, max=16) for k in ("t", "limit")])
    files = {
        "package.blood": 'Package { name: "bout", version: "0.1.0", entry: "bloodport.main" }',
        "discovery.json": dump(contract),
        "reference": "#!/usr/bin/python3\n" + SOURCE + "import json,sys\nprint(json.dumps(within_band(*json.load(sys.stdin))),end='')",
        "record.py": SOURCE + RECORD.replace("test(*pair)", "within_band(*pair)"),
        "port": make_port(kind) + MAIN.replace("ARGS", "a[0], a[1]"),
    }
    cmd = RUN.replace("SEED", str(seed)).replace("LIMIT", str(BUDGET))
    return capture(worker(cmd, files, "new", timeout=120))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for owner in sys.argv[1:]:
        for seed in SEEDS:
            for kind in BODIES:
                raw = ducks(kind, seed) if owner == "ducks" else probe(
                    owner, kind, seed, task=TASK, bodies=BODIES, make_port=port
                )
                save(OUT / f"{owner}-{kind}-{seed}.json", raw)
                print(owner, kind, seed, raw["exit"], flush=True)
                if kind == "good" and raw["exit"]:
                    raise SystemExit(raw["stderr"][-500:])
