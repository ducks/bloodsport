"""Stage only one source and the authored candidates for the native Rust bridge."""

import json
import sys

from pilot import save
from report import check
from studies.discovery import BODIES, OUT, ROOT, SEEDS, Q
from suite import dump

PROBE = ROOT / "qroma/probe"
if __name__ == "__main__":
    if "band" in sys.argv:
        from studies.band import BODIES, OUT, TASK as Q, SEEDS
        PROBE = ROOT / "qroma/band"
    expanded = "expanded" in sys.argv
    if expanded:
        from studies.band import TASK as Q
        from studies.expanded import BODIES, OUT, SEEDS, original
        PROBE = ROOT / "qroma/expanded"
    if sys.argv[1] == "prepare":
        PROBE.mkdir(exist_ok=True)
        (PROBE / "app.py").write_text(Q["source"])
        (PROBE / "calls").write_text(
            "".join(dump({"fn": Q["name"], "args": a}) + "\n" for a in Q["inputs"][:3])
        )
        for k, body in BODIES.items():
            seeds = [str(s) for s in SEEDS if not expanded or not original(k, s)]
            (PROBE / (k + ".seeds")).write_text(" ".join(seeds))
            (PROBE / (k + ".blood")).write_text(
                "namespace app_port\npub fn " + Q["name"] + "(t: i64, limit: i64) -> bool fails { Fail } { "
                + body
                + " }\n"
            )
        (PROBE / "run.sh").write_text("""set -eu
mkdir trial
cd trial
cp /probe/app.py .
/tool bridge . app.py >&2
p=blood/app-blood
/tool record "$p" --count 0 --inputs /probe/calls >&2
for kind in KINDS; do
  cp /probe/$kind.blood "$p/src/port.blood"
  /tool build "$p" >&2
  for seed in $(cat /probe/$kind.seeds); do
    code=0
    /tool fuzz "$p" --json --seed "$seed" --cases 128 > /tmp/result || code=$?
    cmp app.py /probe/app.py && cmp "$p/src/port.blood" /probe/$kind.blood || exit 119
    echo "$kind $seed $code $(cat /tmp/result | tr '\\n' ' ')"
  done
done
""".replace("KINDS", " ".join(BODIES)))
    else:
        for line in ((OUT if expanded or "band" in sys.argv else ROOT) / "qroma.out").read_text().splitlines():
            kind, seed, code, stdout = line.split(" ", 3)
            check(kind in BODIES and int(seed) in SEEDS, "unknown trial")
            check(json.loads(stdout)["seed"] == int(seed), "seed mismatch")
            save(
                OUT / f"QromaDigital-{kind}-{seed}.json",
                {"exit": int(code), "stdout": stdout},
            )
