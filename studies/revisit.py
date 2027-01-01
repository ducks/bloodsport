"""Revisit the known deadline faults separately from the fresh tasks."""

from pilot import save
from report import check
from studies.releases import OUT, trial
from studies.tasks import SEEDS

FAULTS = {
    "strict": "x < y",
    "zero": "x <= y && (x != 0 || y != 0)",
    "seven": "x <= y && (x != 7 || y != 7)",
}


def run():
    rows = []
    for seed in SEEDS:
        for kind, expr in [("control", "x <= y"), *FAULTS.items()]:
            task = (kind, (-16, 16), "x <= y", "x <= y", expr)
            row = trial(task, seed, kind != "control")
            if kind != "control":
                check(row["inputs"] == rows[-1]["inputs"], "inconsistent inputs")
            print(kind, seed, len(row["failures"]), flush=True)
            rows.append(row)
    save(OUT / "deadline.json", rows)


if __name__ == "__main__":
    run()
