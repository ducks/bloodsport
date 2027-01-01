"""Extension of the frozen band study. Keep the original 108 trials intact."""
from studies import band

OUT = band.OUT.parent / "expanded"
SEEDS = (*band.SEEDS, 37, 59, 149, 263, 419, 617, 887)
BODIES = {
    **band.BODIES,
    "unit": "t >= 0 && t <= limit && t != 1",
    "capacity": "t >= 0 && t <= limit && limit != 8",
    "window": "t >= 0 && t <= limit && (t < 3 || limit > 7)",
}


def original(kind, seed):
    return kind in band.BODIES and seed in band.SEEDS


def mismatch(kind, pair):
    if kind in band.BODIES:
        return band.mismatch(kind, pair)
    t, limit = pair
    return {
        "unit": 1 == t <= limit,
        "capacity": 0 <= t <= limit == 8,
        "window": 3 <= t <= limit <= 7,
    }[kind]


def port(kind):
    return band.port("good").replace(band.BODIES["good"], BODIES[kind])
