"""Compare two external sampling policies on the released verifier's captures."""

import random

from pilot import save
from report import check
from studies.discovery import BODIES, GRID, LIMIT, MAIN, OUT, SEEDS, Q, port, replay
from suite import dump, read


def sample(policy, seed):
    # Both policies see the public contract only. Never look at a candidate.
    public = set(map(tuple, Q["inputs"][:3]))
    pool = [pair for pair in GRID if pair not in public]
    if policy == "uniform":
        prefix = []
    elif policy == "neighbors":
        prefix = [pair for pair in pool if abs(pair[0] - pair[1]) <= 1]
    else:
        raise ValueError(policy)
    remaining = [pair for pair in pool if pair not in prefix]
    return prefix + random.Random(seed).sample(remaining, LIMIT - len(prefix))


def run():
    for kind in BODIES:
        data = read(OUT / f"grid-{kind}.json")
        check(data["inputs"] == list(map(list, GRID)), "grid order")
        for policy in ("uniform", "neighbors"):
            for seed in SEEDS:
                batch = sample(policy, seed)
                idx = [GRID.index(p) for p in batch]
                left = [dump(data["expected"][i]) for i in idx]
                right = [data["observed"][i] for i in idx]
                unit = port(kind) + MAIN.replace("ARGS", "a[0], a[1]")
                raw = replay(batch, left, right, unit)
                save(OUT / f"{policy}-{kind}-{seed}.json", raw)
                print(policy, kind, seed, raw["exit"], flush=True)


if __name__ == "__main__":
    run()
