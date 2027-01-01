"""Predeclared fresh nine-tool native discovery task."""
from pathlib import Path

OUT = Path(".work/extra/band")
SEEDS = (23, 101, 733)
BUDGET = 128
PUBLIC = [[2, 6], [8, 3], [-2, 5]]
NAME = "within_band"
SOURCE = """def within_band(t: int, limit: int) -> bool:
    return t >= 0 and t <= limit
"""
BODIES = {
    "good": "t >= 0 && t <= limit",
    "lower": "t > 0 && t <= limit",
    "upper": "t >= 0 && t < limit",
    "inside": "t >= 0 && t <= limit && (t != 4 || limit != 11)",
}
TASK = dict(source=SOURCE, name=NAME, inputs=PUBLIC, expected=[True, False, False])


def mismatch(kind, pair):
    x, y = pair
    return {
        "good": False,
        "lower": x == 0 <= y,
        "upper": 0 <= x == y,
        "inside": (x, y) == (4, 11),
    }[kind]


def port(kind):
    return """namespace bloodport
pub struct PortError { message: str }
pub fn port(t: i64, limit: i64) -> bool fails { PortError } {
""" + BODIES[kind] + "\n}\n"
