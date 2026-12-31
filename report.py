"""Recompute results from private observations without loading any tool."""

import collections
import json
import re
import shutil
import statistics
import sys
import tempfile
from pathlib import Path as P

from judge import artifact, digest, measure, score
from pilot import fingerprint, identities
from suite import dump, read, same, suite

AFF = "We maintain ducks/rewrite-in-blood. No affiliation with Anomaly."
BASE = P("dist/bloodsport")


def check(test, msg):
    if not test:
        raise ValueError(msg)


def sha(path):
    return digest(path.read_bytes())


def lines(path):
    return [json.loads(s) for s in path.read_text().splitlines()]


def checksums(d):
    return "".join(
        sha(p) + "  " + p.name + "\n"
        for p in sorted(d.iterdir())
        if p.name != "checksums.txt"
    )


def phase(r):
    return {k: r[k] for k in ("exit", "ms")}


def timing(calls):
    times = [c["ms"] for c in calls]
    return dict(
        samples=times,
        n=len(times),
        median=statistics.median(times),
        range=[min(times), max(times)],
    )


def verification(q, raw, mode):
    import json

    result = dict(
        reason="tool-error",
        matches=None,
        tested=0,
        witnesses=[],
        phase={"verification": phase(raw)},
    )
    if raw["exit"] not in [0, 1]:
        return result
    try:
        data = json.loads(raw["stdout"])
    except ValueError:
        return result
    if data.get("trapped") or "total" not in data:
        return result
    total = data["total"]
    matched = data["matched"]
    if not total:
        return dict(result, reason="abstain")
    check(
        (total == 3 if mode == "fixed" else 0 < total <= 32) and 0 <= matched <= total,
        "bad native counts",
    )
    if "cases" in data:
        witnesses = [
            q["inputs"][int(c["id"].removeprefix("row"))]
            for c in data["cases"]
            if not c["passed"]
        ]
    else:
        witnesses = [c["args"] for c in data["mismatches"]]
    native_mismatches = len(witnesses)
    if mode == "fixed":
        check(all(a in q["inputs"][:3] for a in witnesses), "not public")
        reason = (
            "rejected" if witnesses else "agreement" if matched == total else "abstain"
        )
    else:
        witnesses = [
            a
            for a in witnesses
            if len(a) == 2
            and all(type(x) == int and abs(x) <= 16 for x in a)
            and a not in q["inputs"][:3]
        ]
        reason = "witness" if witnesses else "no-witness"
    return dict(
        result,
        reason=reason,
        matches=matched,
        tested=total,
        witnesses=witnesses,
        reported_mismatches=native_mismatches,
        excluded_witnesses=native_mismatches - len(witnesses),
    )


def diagnostic(raw):
    # Only audited categories leave the worker log.
    text = raw["generation"]["stderr"]
    for phrase, label in [
        (
            "recorded exceptions need manual fails",
            "Native recorder encountered an exception. Manual error handling required.",
        ),
        ("unsupported comparison types", "Unsupported comparison types."),
        ("unsupported unary", "Unsupported unary operation."),
        ("unsupported for iterable", "Unsupported loop input."),
        ("unsupported subscript target", "Unsupported indexing target."),
        (
            "expected a vector and an integer index",
            "Expected a vector and an integer index.",
        ),
        ("expected a vector", "Expected a vector."),
    ]:
        if phrase in text:
            return label
    return None


def rows(root, plan, qs, inv):
    journal = {
        a["id"]: a["sha256"] for a in lines(root / "attempts.jsonl") if "end" in a
    }
    check(
        fingerprint(root / "logs") == read(root / "complete.json")["logs"],
        "log tree changed",
    )

    def load(key):
        raw = read(root / "logs" / (key + ".json"))
        check(digest(raw) == journal[key], "log changed")
        return raw

    results = []
    controls = []
    for fid, q in qs.items():

        def base(key, o, track, mode):
            return dict(
                schema=1,
                id=key,
                track=track,
                cohort=mode,
                tool=inv[o]["id"],
                commit=inv[o]["commit"],
                adapter=plan["files"]["adapters"],
                fixture=fid,
                revision=digest(q["source"].encode()),
                eligible=True,
                units="ms",
                evidence="cases.json",
                affiliation=AFF,
            )

        for k, port in q["ports"].items():
            key = "control-" + fid + "-" + k
            raw = load(key)
            check(raw["sha256"] == digest(port.encode()), "control mismatch")
            s = score(q, raw)
            check(
                (
                    s["reason"] == "pass"
                    if k == "good"
                    else s["reason"] == "mismatch" and s["public"] == (k == "hard")
                ),
                "invalid control",
            )
            controls.append(dict(id=key, tested=len(q["inputs"]), **s))
        for o in plan["A"]:
            key = "A-" + fid + "-" + o
            raw = load(key)
            src = (root / "artifacts" / (key + ".blood")).read_bytes()
            check(
                sha(root / "artifacts" / (key + ".blood")) == raw["sha256"]
                and src.decode()
                == (
                    raw["generation"]["stdout"]
                    if raw["generation"]["exit"] == 0
                    else ""
                ),
                "source changed",
            )
            check(
                artifact(
                    src.decode(), "port" if o == "vincentkoc" else "app_" + q["name"]
                )
                == raw["artifact"],
                "artifact classification",
            )
            s = score(q, raw)
            stages = {k: phase(raw[k]) for k in ["generation", "build"] if k in raw}
            calls = raw.get("calls", [])
            if calls:
                stages["execution"] = dict(
                    timing(calls),
                    exits=dict(collections.Counter(str(c["exit"]) for c in calls)),
                )
            if "time-" + key in journal:
                samples = load("time-" + key)
                check(
                    len(samples) == 6
                    and all(
                        measure(c, q["expected"][0])[0] == "match" for c in samples
                    ),
                    "unstable timing run",
                )
                stages["warmup"] = samples[0]["ms"]
                stages["measured"] = timing(samples[1:])
            results.append(
                dict(
                    base(key, o, "A", "draft"),
                    phase=stages,
                    tested=len(calls),
                    artifact=raw["sha256"],
                    diagnostic=diagnostic(raw),
                    native_exit=raw["generation"]["exit"],
                    retries=None,
                    candidates=None,
                    **s,
                )
            )
        if fid in plan["fixed"]:
            for k, port in q["ports"].items():
                for mode, owners in [
                    ("fixed", plan["B"]),
                    ("discovery", ["srsjony"] if fid in plan["discovery"] else []),
                ]:
                    for o in owners:
                        key = (
                            ("B" if mode == "fixed" else mode)
                            + "-"
                            + fid
                            + "-"
                            + k
                            + "-"
                            + o
                        )
                        raw = load(key)
                        check(raw["port"] == digest(port.encode()), "port changed")
                        results.append(
                            dict(
                                base(key, o, "B", mode),
                                stratum=k,
                                port=raw["port"],
                                **verification(q, raw, mode),
                            )
                        )
    return results, controls


def summary(plan, results):
    a = {}
    b = {}
    pairs = {}
    for r in results:
        if r["track"] == "B":
            c = (
                b.setdefault(r["cohort"], {})
                .setdefault(r["tool"], {})
                .setdefault(r["stratum"], {})
            )
            c[r["reason"]] = c.get(r["reason"], 0) + 1
            continue
        tool = r["tool"]
        a.setdefault(tool, []).append(r)
        pairs.setdefault(r["fixture"], {})[tool] = r["reason"] == "pass"
    names = list(a)

    def matrix(ids):
        counts = dict(both=0, first_only=0, second_only=0, neither=0)
        for fid in ids:
            x, y = [pairs[fid][name] for name in names]
            counts[
                "both"
                if x and y
                else "first_only"
                if x
                else "second_only"
                if y
                else "neither"
            ] += 1
        return counts

    stages = {}
    for name, rr in a.items():
        stages[name] = dict(
            assigned=len(rr),
            attempted=len(rr),
            declined=sum(r["reason"] in ("declined", "stub") for r in rr),
            generated=sum("build" in r["phase"] for r in rr),
            compiled=sum("execution" in r["phase"] for r in rr),
            public=sum(r.get("public", False) for r in rr),
            verified=sum(r["reason"] == "pass" for r in rr),
            late_failure=sum(r.get("public", False) and not r["held"] for r in rr),
            overlap=sum(
                r["fixture"] in plan["overlap"] and r["reason"] == "pass" for r in rr
            ),
            missing=sum(r["reason"] == "worker-unavailable" for r in rr),
            matches=sum(r["matches"] for r in rr),
            tested=sum(r["tested"] for r in rr),
        )
    return dict(
        A=stages,
        order=names,
        full=matrix(plan["fixtures"]),
        overlap=matrix(plan["overlap"]),
        B=b,
        C="deferred",
        affiliation=AFF,
    )


def validate(d):
    check(
        not any(p.is_symlink() or not p.is_file() for p in d.iterdir()), "unsafe export"
    )
    check((d / "checksums.txt").read_text() == checksums(d), "checksum failure")
    plan = read(d / "plan.json")
    manifest = read(d / "manifest.json")
    check(digest(plan) == manifest["freeze"]["sha256"], "freeze mismatch")
    check(
        sha(d / "methodology.md") == plan["files"]["docs/protocol-v1.md"], "methodology"
    )
    check(plan["files"]["inventory.json"] == sha(P("inventory.json")), "inventory pin")
    check(
        same(read(d / "result-v1.json"), read("schemas/result-v1.json")), "schema drift"
    )
    inv = {x["id"]: x for x in read(d / "inventory.json")}
    check(sha(d / "inventory.json") == plan["files"]["inventory.json"], "inventory")
    cases = read(d / "cases.json")
    qs = cases["fixtures"]
    check(
        digest(cases["seed"]) == plan["seed"] and list(qs) == plan["fixtures"],
        "case identity",
    )
    for field, key in [("inputs", "inputs"), ("expected", "answers")]:
        check(digest([q[field] for q in qs.values()]) == plan[key], key)
    rr = lines(d / "results.jsonl")
    schema = read(d / "result-v1.json")
    required = {f"A-{f}-{o}" for f in qs for o in plan["A"]}
    required.update(
        f"B-{f}-{k}-{o}"
        for f in plan["fixed"]
        for k in qs[f]["ports"]
        for o in plan["B"]
    )
    required.update(
        f"discovery-{f}-{k}-srsjony" for f in plan["discovery"] for k in qs[f]["ports"]
    )
    for r in rr:
        check(
            r.get("reason")
            in {
                "stub",
                "pass",
                "mismatch",
                "compiler-error",
                "declined",
                "crash",
                "timeout",
                "output-limit",
                "malformed",
                "worker-unavailable",
                "fallback",
                "input-changed",
                "tool-error",
                "abstain",
                "agreement",
                "rejected",
                "witness",
                "no-witness",
            },
            "invalid outcome",
        )
        check(
            r["cohort"] in (["draft"] if r["track"] == "A" else ["fixed", "discovery"]),
            "cohort",
        )
        check(
            set(schema["required"]) <= r.keys()
            and r["schema"] == 1
            and r["eligible"] is True
            and r["units"] == "ms"
            and r["evidence"] == "cases.json",
            "schema",
        )
        tool = inv[r["tool"]]
        fid = r["fixture"]
        q = qs[fid]
        key = (
            (
                "A-" + fid
                if r["track"] == "A"
                else ("B" if r["cohort"] == "fixed" else "discovery")
                + "-"
                + fid
                + "-"
                + r["stratum"]
            )
            + "-"
            + tool["owner"]
        )
        check(
            key == r["id"]
            and key in required
            and tool["commit"] == r["commit"]
            and r["adapter"] == plan["files"]["adapters"]
            and r["revision"] == digest(q["source"].encode()),
            "row identity",
        )
        required.remove(key)
        check(
            r["track"] in ["A", "B"]
            and r["affiliation"] == AFF
            and (r["matches"] is None or 0 <= r["matches"] <= r["tested"] <= 51),
            "counts",
        )
        if r["track"] == "A":
            check((r["reason"] == "pass") == (r["matches"] == 51), "pass count")
        else:
            check(
                r["port"] == digest(q["ports"][r["stratum"]].encode()),
                "wrong candidate",
            )
    check(same(qs, suite(cases["seed"])), "unexpected fixture bytes")
    check(
        same(
            read(d / "fixtures.json"),
            {
                k: dict(
                    name=q["name"],
                    source=q["source"],
                    trap=q["trap"],
                    public=q["inputs"][:3],
                    expected=q["expected"][:3],
                )
                for k, q in qs.items()
            },
        ),
        "fixture metadata",
    )
    controls = read(d / "controls.json")
    check(
        {c["id"] for c in controls}
        == {f"control-{fid}-{k}" for fid, q in qs.items() for k in q["ports"]}
        and len(controls) == 28,
        "control ids",
    )
    obs = read(d / "observations.json")
    check(
        set(obs)
        == {r["id"] for r in rr + controls if r.get("track") != "B" and r["tested"]},
        "observation coverage",
    )
    for r in rr + controls:
        if r["id"] in obs:
            q = qs[r["id"].split("-")[1]]
            actual = score(
                q, dict(artifact="generated", build=dict(exit=0), calls=obs[r["id"]])
            )
            check(all(same(r[k], v) for k, v in actual.items()), "observation mismatch")
    check(not required and same(summary(plan, rr), read(d / "summary.json")), "totals")
    check(
        (d / "report.md").read_text() == article(plan, rr, summary(plan, rr), qs),
        "report drift",
    )
    for p in d.iterdir():
        check(
            not re.search(
                r"/home/|/tmp/|/nix/store/|gh[pousr]_[a-zA-Z0-9]{20}|PRIVATE KEY|BEGIN RSA|api_key=",
                p.read_text(),
            ),
            "privacy " + p.name,
        )
    return rr


def article(plan, rr, s, qs):
    text = ["# Bloodsport 01 — Can it port twelve Python functions?", AFF]
    if any(v["missing"] for v in s["A"].values()):
        return (
            "# Bloodsport 01 — Pilot readiness report\n\n"
            + AFF
            + "\n\nA worker was unavailable. The comparison is incomplete.\n"
        )
    failures = [r for r in rr if r["track"] == "A" and r["reason"] == "mismatch"]
    if failures:
        r = failures[0]
        w = r["smallest"]
        fid = r["fixture"]
        text += [
            f"On {fid}, {r['tool']} produced a compiling draft. At execution, {dump(w['input'])} returned {dump(w['observed'])}. Python returned {dump(w['expected'])}. This is the smallest discrepancy in its sampled cases.",
            "```python\n" + qs[fid]["source"] + "```",
            f"Run `make case RUN={plan['id']} CASE={r['id']}` to replay saved observations.",
        ]
    elif all(r["reason"] == "pass" or not r["tested"] for r in rr if r["track"] == "A"):
        calls = sum(r["tested"] for r in rr if r["track"] == "A")
        text.append(
            f"All {calls} calls to completed ports matched. Coverage differed on these tasks."
        )
        for fid in qs:
            pair = [r for r in rr if r["track"] == "A" and r["fixture"] == fid]
            if sum(r["reason"] == "pass" for r in pair) == 1:
                win, other = sorted(pair, key=lambda r: r["reason"] != "pass")
                text.append(
                    f"{fid} · {qs[fid]['name']} passed for {win['tool']}. {other['tool']} returned {other['reason']}. {other['diagnostic'] or ''}"
                )
        text.append(
            "P03 and P04 require positive divisors. The native exception diagnostics do not identify the input that caused them."
        )
        text.append(
            "The smallest deadline counterexample came from a deliberate control. At [0, 0], Python returned true and the strict comparator returned false. Run `make case RUN="
            + plan["id"]
            + " CASE=control-P01-hard` to inspect it."
        )
        text.append("```python\n" + qs["P01"]["source"] + "```")
    text += [
        "Three public examples and 48 additional calls per task tested bounded behavior. We compared automatic draft commands. Neither entrant received a repair or a model call. The benchmark compiled their final files independently."
    ]
    for name in s["order"]:
        v = s["A"][name]
        text.append(
            f"{name} passed {v['verified']}/12 end to end and {v['overlap']}/2 on P01 and P02. It generated {v['generated']} ports, compiled {v['compiled']}, passed public examples on {v['public']} and lost {v['late_failure']} after public success. Missing workers affected {v['missing']} tasks."
        )
    text += [
        "## Paired outcomes",
        "The columns follow the tool order above.",
        "| Set | Both | First alone | Second alone | Neither |\n|---|---:|---:|---:|---:|\n"
        + "\n".join(
            "| " + k + " | " + " | ".join(map(str, s[k].values())) + " |"
            for k in ("full", "overlap")
        ),
        "## Verification",
        "For each verifier we submitted four correct ports, four obvious errors and four errors invisible on public calls. Agreement on a hard mutant is expected on fixed replay. Discovery ran on P01 alone. Only new in-domain counterexamples count. Raw discovery match counts can include out-of-domain calls.",
        "\n".join(
            f"- {mode} · {tool} · {k} · "
            + ", ".join(f"{v} {label}" for label, v in counts.items())
            for mode, m in s["B"].items()
            for tool, t in m.items()
            for k, counts in t.items()
        ),
        " ".join(
            f"Discovery on the {r['stratum']} candidate produced {r.get('reported_mismatches', 'unknown')} reported mismatches, with {r.get('excluded_witnesses', 'unknown')} excluded from the witness count."
            for r in rr
            if r["cohort"] == "discovery"
        )
        + " A bounded generator that exercises equality is the next experiment.",
        "## Limits",
        "The 28 controls include twelve references, twelve hard mutants and four easy mutants. All behaved as planned. Paint2blood exceeded the smoke build window. Our own verifier refused this compiler identity. The inventory records other exclusions. Agent trials are deferred. Timing includes process startup, so we make no performance or cost claim. A fresh blind sample, a different compiler cohort or complete native gates could change these results. This small pilot supports no general ranking.",
    ]
    text += [
        "## Single-call measurements",
        "Milliseconds including process and sandbox startup. One warm-up followed by five measured calls to the first public example. Complete sample arrays and combined generation, build and verification durations appear in results.jsonl. Setup time and model costs are unavailable.",
    ]
    for row in rr:
        if "measured" in row["phase"]:
            m = row["phase"]["measured"]
            text.append(
                f"{row['id']} · {m['median']:.2f} ms median, {m['range'][0]:.2f}–{m['range'][1]:.2f} ms range, n = {m['n']}"
            )
    return "\n\n".join(text) + "\n"


def replay_sources_match(plan, actual):
    """Only completed private runs may use the two reviewed publication edits."""
    expected = plan["files"]
    if actual == expected:
        return True
    record = read("docs/replay-sources.json").get(plan["id"])
    if not record or expected.get(record["file"]) != record["original"]:
        return False
    return actual == {**expected, record["file"]: record["public"]}


def export(root, d):
    plan = read(root / "plan.json")
    check(plan["id"] == root.name and replay_sources_match(plan, identities()), "checkout drift")
    qs = read(root / "evaluation/suite.json")
    seed = read(root / "evaluation/seed.json")
    check(same(qs, suite(seed)), "fixture drift")
    inventory = read("inventory.json")
    rr, controls = rows(root, plan, qs, {x["owner"]: x for x in inventory})
    s = summary(plan, rr)

    def put(name, value):
        (d / name).write_text(value if isinstance(value, str) else dump(value) + "\n")

    for src, dst in [
        ("inventory.json", "inventory.json"),
        ("docs/protocol-v1.md", "methodology.md"),
        ("schemas/result-v1.json", "result-v1.json"),
    ]:
        shutil.copyfile(src, d / dst)
    put("plan.json", plan)
    env = read(root / "environment.json")
    put(
        "manifest.json",
        dict(
            schema=1,
            freeze=read(root / "freeze.json"),
            end=read(root / "complete.json"),
            affiliation=AFF,
            environment={
                k: env[k]
                for k in ("arch", "os", "kernel", "cpu", "available", "clock", "python")
            },
            versions={
                k: v["stdout"].splitlines()[-1] for k, v in env["versions"].items()
            },
        ),
    )
    put("cases.json", dict(seed=seed, fixtures=qs))
    put(
        "fixtures.json",
        {
            k: dict(
                name=q["name"],
                source=q["source"],
                trap=q["trap"],
                public=q["inputs"][:3],
                expected=q["expected"][:3],
            )
            for k, q in qs.items()
        },
    )
    put("controls.json", controls)
    observations = {}
    for r in rr + controls:
        raw = read(root / "logs" / (r["id"] + ".json"))
        if "calls" in raw:
            calls = []
            for c in raw["calls"]:
                calls.append(
                    dict(exit=c["exit"], ms=c["ms"], stdout=dump(measure(c, None)[1]))
                )
            observations[r["id"]] = calls
    put("observations.json", observations)
    put("results.jsonl", "".join(dump(r) + "\n" for r in rr))
    put("summary.json", s)
    put("report.md", article(plan, rr, s, qs))
    put(
        "reproduce.md",
        f"Use the matching Bloodsport checkout. Run `make test` then `make verify RUN={root.name}`. With private logs run `make replay RUN={root.name}`. For a saved case run `make case RUN={root.name} CASE=A-P01-vincentkoc`. See README.md for isolated provisioning. The released cases are replay material.\n",
    )
    put("checksums.txt", checksums(d))
    validate(d)


def replace(tmp, dest):
    old = dest.with_name("." + dest.name + ".old")
    if dest.exists():
        dest.rename(old)
    try:
        tmp.rename(dest)
    except BaseException:
        if old.exists():
            old.rename(dest)
        raise
    if old.exists():
        shutil.rmtree(old)


def main(cmd, rid, *args):
    check(re.fullmatch("[a-z0-9][a-z0-9-]+", rid), "invalid run id")
    root = P("runs") / rid
    dest = BASE / rid
    BASE.mkdir(parents=True, exist_ok=True)
    if cmd in ("report", "replay", "verify") and (root / "complete.json").exists():
        with tempfile.TemporaryDirectory(dir=BASE) as temp:
            tmp = P(temp) / "snapshot"
            tmp.mkdir()
            export(root, tmp)
            if cmd == "report":
                replace(tmp, dest)
            else:
                check(checksums(tmp) == checksums(dest), "offline replay diverged")
    rr = validate(dest)
    check(read(dest / "plan.json")["id"] == rid, "campaign id")
    if cmd == "case":
        row = next(r for r in rr + read(dest / "controls.json") if r["id"] == args[0])
        print(dump(row))
        if root.exists() and row.get("track") == "A":
            q = read(root / "evaluation/suite.json")[row["fixture"]]
            s = score(q, read(root / "logs" / (row["id"] + ".json")))
            check(all(row[k] == v for k, v in s.items()), "case drift")
    else:
        print(rid, len(rr), "validated rows", sha(dest / "checksums.txt"))


if __name__ == "__main__":
    main(*sys.argv[1:])
