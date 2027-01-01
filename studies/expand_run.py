"""Resume isolated trials without overwriting earlier observations."""
import sys

from pilot import save
from studies.band import TASK
from studies.band_run import ducks
from studies.expanded import BODIES, OUT, SEEDS, original, port
from studies.search import probe


def run(owner):
    OUT.mkdir(exist_ok=True)
    for seed in SEEDS:
        for kind in BODIES:
            path = OUT / f"{owner}-{kind}-{seed}.json"
            if original(kind, seed) or path.exists():
                continue
            raw = ducks(kind, seed, port) if owner == "ducks" else probe(
                owner, kind, seed, task=TASK, bodies=BODIES, make_port=port
            )
            save(path, raw)
            print(owner, kind, seed, raw["exit"], flush=True)
            if raw["exit"] not in (0, 4 if owner == "ducks" else 1) or (
                kind == "good" and raw["exit"]
            ):
                raise SystemExit(raw["stderr"][-500:])


if __name__ == "__main__":
    for name in sys.argv[1:]:
        run(name)
