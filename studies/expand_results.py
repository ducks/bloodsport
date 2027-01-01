"""Combine only validated new reports with the frozen initial study."""
import json
from itertools import product

from report import check
from studies import band_results, expanded
from studies.expanded import BODIES, OUT, SEEDS, mismatch, original
from suite import read


def validate(rows):
    band_results.validate(rows, BODIES, SEEDS, mismatch)
    prior = [r for r in rows if original(r["kind"], r["seed"])]
    check(prior == read("studies/band.json"), "original observations changed")


def run():
    for kind in BODIES:
        grid = read(OUT / f"grid_{kind}.json")
        expected = [list(a) for a in product(range(-16, 17), repeat=2) if mismatch(kind, a)]
        check(grid["exit"] == 0 and json.loads(grid["stdout"]) == expected, "grid")
    previous = read("studies/band.json")
    band_results.validate(previous)
    band_results.run(expanded, previous)
    validate(read(OUT / "summary.json"))


if __name__ == "__main__":
    run()
