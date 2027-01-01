"""Fresh integer contracts, fixed after generator commit 09f8ebb and before probing."""

# name, inclusive domain, Python, correct Blood, faulty Blood
TASKS = [
    ("stock", (0, 80), "x + y <= 50", "x + y <= 50", "x + y < 50"),
    ("opposite", (-40, 40), "x * y < 0", "x * y < 0", "x * y <= 0"),
    ("radius", (-12, 12), "x*x + y*y <= 25", "x*x + y*y <= 25", "x*x + y*y < 25"),
    ("booking", (1, 31), "x != y", "x != y", "x != y && (x != 13 || y != 21)"),
]
SEEDS = (17, 42, 912)
BUDGET = 128
