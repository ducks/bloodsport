"""Normalize the supplemental verification cohort independently of Track A."""

import json
import shutil
import tempfile
from collections import Counter
from pathlib import Path as P

from judge import digest
from pilot import fingerprint
from report import replay_sources_match, BASE, check, checksums, lines, replace, sha, validate, verification
from suite import dump, read, same
from verification.replay_adapter import normalize
from verification.rerun import ROOT, ORIGINAL, ID, TOOLS, tasks

DEST = BASE / ID


def summarize(rows):
    fixed = {}
    for owner in TOOLS:
        subset = [r for r in rows if r["owner"] == owner and r["mode"] == "fixed"]
        fixed[owner] = {
            k: dict(Counter(r["reason"] for r in subset if r["stratum"] == k))
            for k in ("good", "easy", "hard")
        }
    return dict(
        fixed=fixed,
        discovery={r["stratum"]: r["reason"] for r in rows if r["mode"] == "discovery"},
    )


def article(summary, p):
    result = [
        "# Bloodsport 02 — Could the verifier see the mistake?",
        p["affiliation"],
        "The same release archive produced two different compiler image IDs. Changing just the loader path on a copy reproduced the Nix executable byte for byte. The original release of rewrite-in-blood stopped at import. Its patched build accepts both reviewed labels and retains the original label in sealed evidence.",
        "Each tool received twelve fixed candidates on four functions. Every candidate had three public calls. Hard mutants behave correctly on those calls. A rejection needs a concrete mismatch.",
        "| Verifier | Good rejected | Easy rejected | Hard rejected | Errors or abstentions |\n|---|---:|---:|---:|---:|",
    ]
    for owner in TOOLS:
        group = summary["fixed"][owner]
        counts = [group[k].get("rejected", 0) for k in ["good", "easy", "hard"]]
        errors = sum(
            g.get("tool-error", 0) + g.get("abstain", 0) for g in group.values()
        )
        result[-1] += (
            "\n| "
            + p["pins"][owner]["id"]
            + " | "
            + " | ".join(str(n) + "/4" for n in counts)
            + f" | {errors}/12 |"
        )
    result += [
        "The strict deadline mutant returns false for [0, 0] where Python returns true. None of its three public calls tested equality. Fixed replay should agree there. This pilot measures replay behavior and cannot establish semantic equivalence.",
        "The two original entrants performed native comparisons. Rewrite in Blood compared independently captured streams. It did not generate tests. Only srsjony ran the separate 32-draw deadline probe. In-domain results were "
        + ", ".join(k + " " + v for k, v in sorted(summary["discovery"].items()))
        + ".",
        "See results.jsonl for exact witnesses, source and candidate hashes, exit codes and elapsed milliseconds. Do not compare speeds across these workflows. The original campaign is unchanged. Run `make replay RUN="
        + ID
        + "` in the matching checkout.",
    ]
    return "\n\n".join(result) + "\n"


def audit(d):
    validate(ORIGINAL)
    check(
        all(p.is_file() and not p.is_symlink() for p in d.iterdir()), "unexpected path"
    )
    check(checksums(d) == (d / "checksums.txt").read_text(), "verification checksum")
    p = read(d / "plan.json")
    check(
        p["id"] == ID and digest(p) == read(d / "freeze.json")["sha256"], "wrong freeze"
    )
    check(p["original_snapshot"] == sha(ORIGINAL / "checksums.txt"), "parent changed")
    for name in ("compiler.patch", "protocol.md"):
        check(sha(d / name) == p["files"]["verification/" + name], "policy drift")
    check(
        p["files"]["verification/compiler.patch"]
        == sha(P("verification/compiler.patch")),
        "patch changed",
    )
    rows = lines(d / "results.jsonl")
    controls = {r["id"]: r for r in read(ORIGINAL / "controls.json")}
    check(len(rows) == 39, "missing verification rows")
    for r, (fid, k, o, m, q), task in zip(rows, tasks(), p["order"], strict=True):
        check(
            task == [fid, k, o, m] and r["id"] == "-".join([m, fid, k, o]),
            "wrong order",
        )
        check(
            r["fixture"] == fid
            and r["track"] == "B"
            and r["affiliation"] == p["affiliation"],
            "scope drift",
        )
        check(
            r["tool"] == p["pins"][o]["id"]
            and r["owner"] == o
            and r["stratum"] == k
            and r["mode"] == m
            and r["revision"] == p["pins"][o]["commit"]
            and r["binary"] == p["tools"][o],
            "verifier identity",
        )
        check(
            r["port"] == digest(q["ports"][k].encode())
            and r["source"] == digest(q["source"].encode()),
            "input drift",
        )
        check(
            r["reason"]
            in (
                "agreement",
                "rejected",
                "witness",
                "no-witness",
                "abstain",
                "tool-error",
            ),
            "bad outcome",
        )
        if m == "fixed" and r["reason"] in ("agreement", "rejected"):
            check(
                r["tested"] == 3
                and r["matches"] == 3 - len(r["witnesses"])
                and (r["reason"] == "agreement") == (not r["witnesses"]),
                "invalid count",
            )
            check(all(a in q["inputs"][:3] for a in r["witnesses"]), "unknown witness")
            check(
                controls["control-" + fid + "-" + k]["public"] == (k != "easy"),
                "control mismatch",
            )
    s = summarize(rows)
    check(
        same(s, read(d / "summary.json"))
        and article(s, p) == (d / "report.md").read_text(),
        "summary drift",
    )
    return rows


def derive(d):
    p = read(ROOT / "plan.json")
    check(replay_sources_match(p, {name: sha(P(name)) for name in p["files"]}), "source drift")
    check(
        read(ROOT / "complete.json")["logs"] == fingerprint(ROOT / "logs"),
        "changed logs",
    )
    journal = {
        r["id"]: r["digest"] for r in lines(ROOT / "attempts.jsonl") if "digest" in r
    }
    rows = []
    for fid, k, o, m, q in tasks():
        key = "-".join([m, fid, k, o])
        path = ROOT / "logs" / (key + ".json")
        check(sha(path) == journal[key], "raw log changed")
        raw = read(path)
        if o == "ducks":
            result = normalize(q, raw)
            check(
                raw["files"]["candidate"].startswith(q["ports"][k])
                and raw["files"]["app.py"] == q["source"],
                "capture identity",
            )
            check(
                json.loads(raw["files"]["captures/fixed/tools.json"])["blood"]
                == p["blood"],
                "wrong compiler",
            )
        else:
            result = verification(q, raw, m)
            result.pop("phase")
        rows.append(
            dict(
                id=key,
                track="B",
                fixture=fid,
                mode=m,
                stratum=k,
                owner=o,
                tool=p["pins"][o]["id"],
                revision=p["pins"][o]["commit"],
                binary=p["tools"][o],
                source=raw["source"],
                port=raw["port"],
                exit=raw["exit"],
                ms=raw["ms"],
                affiliation=p["affiliation"],
                **result,
            )
        )
    for name in ("plan.json", "freeze.json", "complete.json"):
        shutil.copyfile(ROOT / name, d / name)
    for name in ("compiler.patch", "protocol.md"):
        shutil.copyfile(P("verification") / name, d / name)
    (d / "results.jsonl").write_text("".join(dump(r) + "\n" for r in rows))
    (d / "summary.json").write_text(dump(summarize(rows)) + "\n")
    (d / "report.md").write_text(article(summarize(rows), p))
    (d / "checksums.txt").write_text(checksums(d))
    audit(d)


def main(cmd):
    if (ROOT / "complete.json").exists():
        with tempfile.TemporaryDirectory(dir=BASE) as tmp:
            d = P(tmp) / "run"
            d.mkdir()
            derive(d)
            if cmd == "report":
                replace(d, DEST)
            else:
                check(checksums(d) == checksums(DEST), "replay changed")
    rows = audit(DEST)
    if cmd == "case":
        import os

        print(dump(next(r for r in rows if r["id"] == os.environ["CASE"])))
    print(ID, len(rows), "validated verification rows", sha(DEST / "checksums.txt"))


if __name__ == "__main__":
    import sys

    main(sys.argv[1])
