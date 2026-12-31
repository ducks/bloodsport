import os
import shutil
import subprocess
import sys
import tempfile
from html import escape as e
from pathlib import Path as P

from report import AFF, BASE, check, dump, read, replace, validate

PREFIX = "/bloodsport/"


def link(path, label):
    return f'<a href="{e(path)}">{e(label)}</a>'


def table(title, heads, rows):
    h = "".join(f'<th scope="col">{e(k)}</th>' for k in heads)
    body = "".join(
        "<tr>"
        + "".join(
            f'<td data-label="{e(k)}"><div>{v}</div></td>'
            for k, v in zip(heads, row, strict=True)
        )
        + "</tr>"
        for row in rows
    )
    return f'<table aria-label="{e(title)}"><thead><tr>{h}</tr></thead><tbody>{body}</tbody></table>'


def badge(state):
    label = {
        "pass": "Passed",
        "stub": "Stub",
        "declined": "Declined",
        "compiler-error": "Compiler error",
        "mismatch": "Wrong result",
        "worker-unavailable": "Unavailable",
    }.get(state, state)
    return f'<span class="{e(state)}">{e(label)}</span>'


def render(d, out):
    rows = validate(d)
    plan = read(d / "plan.json")
    rid = plan["id"]
    check(rid == d.name, "campaign path")
    s = read(d / "summary.json")
    qs = read(d / "fixtures.json")
    names = s["order"]
    short = [n.split("/")[0] for n in names]
    root = out / "bloodsport"
    root.mkdir()
    run = PREFIX + "runs/" + rid + "/"
    data = run + "evidence/"
    date = read(d / "manifest.json")["freeze"]["utc"][:10]

    def page(url, title, body, study="01", identifier=rid, when=date, evidence=data):
        nav = "".join(
            f'<a href="{path}"'
            + (' aria-current="page"' if path == url else "")
            + ">"
            + name
            + "</a>"
            for path, name in [
                (PREFIX, "Bloodsport"),
                (run, "Results"),
                (PREFIX + "tools/", "Tools"),
                (PREFIX + "methodology/", "Method"),
            ]
        )
        dest = out / url.strip("/")
        dest.mkdir(parents=True, exist_ok=True)
        (
            dest / "index.html"
        ).write_text(f"""<!doctype html><html lang="en" data-theme="dark"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#282828">
<title>{e(title)} · Moist Research</title>
<link rel="canonical" href="https://research.getmoist.dev{e(url)}">
<meta name="description" content="{e(title)} · A local pilot on automatic Python to Blood translation and verification."><link rel="stylesheet" href="/bloodsport/style.css"><script src="/bloodsport/theme.js"></script></head>
<body><header><a href="https://research.getmoist.dev/">Moist Research</a><nav>{nav}<button id="theme" hidden>Theme</button></nav></header>
<main><div class="meta">Study {study} &nbsp; / &nbsp; {when} UTC &nbsp; / &nbsp; {identifier}</div><h1>{e(title)}</h1>{body}</main>
<footer><span>{e(AFF)}</span>{link(evidence + "report.md", "Read the report")}</footer></body></html>""")

    def result(fid):
        return [
            next(
                r
                for r in rows
                if r["fixture"] == fid and r["tool"] == n and r["track"] == "A"
            )
            for n in names
        ]

    def case(fid):
        return run + "cases/" + fid + "/"

    grid = table(
        "Automatic translation",
        ["Function", *short],
        [
            [
                link(case(fid), fid + " · " + q["name"]),
                *[badge(r["reason"]) for r in result(fid)],
            ]
            for fid, q in qs.items()
        ],
    )
    home = '<p class="lede">When two tools port the same Python function to Blood without help, which behaviors survive on inputs we kept back?</p>'
    home += '<p>' + link("https://github.com/ducks/bloodsport", "Source and reproduction instructions") + "</p>"
    home += "<h2>Automatic translation</h2><p>Each pass required a compiled port and 51 exact answers. The overlap set was fixed before the run.</p>"
    for n in names:
        v = s["A"][n]
        home += (
            f'<div class="inline"><code>{e(n)}</code><span class="number">{v["verified"]} / 12 passed</span></div><div class="bar" aria-hidden="true">'
            + "".join(
                '<i class="' + ("yes" if r["reason"] == "pass" else "") + '"></i>'
                for r in rows
                if r["tool"] == n and r["track"] == "A"
            )
            + "</div>"
        )
    from verification.export import DEST, ORIGINAL, audit

    supplement = ""
    if d == ORIGINAL and DEST.exists():
        repeat = audit(DEST)
        trial = PREFIX + "runs/" + DEST.name + "/"
        evidence = trial + "evidence/"
        supplement = (
            "<p>"
            + link(
                trial,
                "Study 02 · Verification replay with the patched rewrite-in-blood →",
            )
            + "</p>"
        )
        followup = '<p class="lede">Can three verifiers spot the same mistakes on the same three calls per function?</p><p>We maintain rewrite-in-blood. This local patch recognizes the exact Linux release and Nix compiler images. The original release blocked at import. The first study remains unchanged.</p>'
        fixed = read(DEST / "summary.json")["fixed"]
        followup += table(
            "Fixed replay",
            ["Verifier", "Good ports", "Easy mutants", "Hard mutants"],
            [
                [
                    e(owner) + (" (local patch)" if owner == "ducks" else ""),
                    *[
                        ", ".join(
                            f"{v} {e(label)}" for label, v in fixed[owner][k].items()
                        )
                        for k in ("good", "easy", "hard")
                    ],
                ]
                for owner in fixed
            ],
        )
        followup += "<p>Easy mutants disagree on public inputs. Hard mutants return the expected public answers. For example, changing ≤ to &lt; slips through until a call lands exactly on the deadline. Rewrite in Blood compared captured streams. The other verifiers ran their own comparisons.</p>"
        followup += "<h2>Fixed replay evidence</h2>" + table(
            "Observed verdicts",
            ["Tool", "Task", "Candidate", "Outcome", "Witnesses"],
            [
                [
                    e(r["owner"]),
                    link(case(r["fixture"]), r["fixture"]),
                    e(r["stratum"]),
                    e(r["reason"]),
                    e(dump(r["witnesses"])),
                ]
                for r in repeat
                if r["mode"] == "fixed"
            ],
        )
        followup += (
            "<h2>Discovery</h2><p>Only srsjony generated fresh calls on P01. In-domain outcomes were "
            + ", ".join(
                e(r["stratum"] + " · " + r["reason"])
                for r in repeat
                if r["mode"] == "discovery"
            )
            + ".</p>"
        )
        followup += (
            "<h2>Evidence</h2><p>"
            + " · ".join(
                link(evidence + p.name, p.name) for p in sorted(DEST.iterdir())
            )
            + "</p>"
        )
        page(
            trial,
            "Verification replay",
            followup,
            "02",
            DEST.name,
            read(DEST / "freeze.json")["utc"][:10],
            evidence,
        )
        shutil.copytree(DEST, out / evidence.strip("/"))
    page(
        PREFIX,
        "Can it port twelve Python functions?",
        home
        + "<p>"
        + link(run, "Inspect the paired results →")
        + "</p>"
        + supplement
        + grid
        + "<h2>Verification</h2><p>Two verifiers saw the same twelve blinded candidates. "
        + link(run, "See what they detected")
        + ". Agent trials remain untested.</p>",
    )
    body = (
        '<p class="lede">Each tool received the same twelve assignments. First is '
        + short[0]
        + ", second is "
        + short[1]
        + ".</p>"
    )
    body += table(
        "Paired matrix",
        ["Set", "Both", "First only", "Second only", "Neither"],
        [
            [k, *[s[k][v] for v in ["both", "first_only", "second_only", "neither"]]]
            for k in ["full", "overlap"]
        ],
    )
    body += "<h2>From draft to tested port</h2>" + table(
        "Stages",
        ["Stage", *short],
        [
            [k.replace("_", " ").capitalize(), *[s["A"][n][k] for n in names]]
            for k in [
                "assigned",
                "attempted",
                "declined",
                "generated",
                "compiled",
                "public",
                "verified",
                "late_failure",
                "missing",
                "overlap",
            ]
        ],
    )
    body += (
        "<p>Overlap covers P01 and P02. Declines include stubs. Late failures passed the public examples first.</p>"
        + grid
    )
    for mode, tools in s["B"].items():
        body += (
            "<h2>Verification · "
            + mode
            + "</h2>"
            + table(
                mode,
                ["Verifier", "Candidate", "Outcome"],
                [
                    [
                        e(n),
                        k,
                        ", ".join(str(v) + " " + label for label, v in counts.items()),
                    ]
                    for n, t in tools.items()
                    for k, counts in t.items()
                ],
            )
        )
    body += (
        "<p>Fixed replay sees three public examples. Hard mutants agree on all three. Discovery counts fresh in-domain witnesses on P01 only. Agreement alone cannot establish equivalence.</p><h2>Evidence</h2><p>"
        + " · ".join(link(data + p.name, p.name) for p in sorted(d.iterdir()))
        + "</p>"
    )
    page(run, "Paired results", body)
    shutil.copytree(d, out / data.strip("/"))
    for fid, q in qs.items():
        body = f'<p class="lede">{e(q["trap"])}</p><pre>{e(q["source"])}</pre>'
        body += table(
            "Public inputs",
            ["Public call", "Expected"],
            [[dump(a), dump(y)] for a, y in zip(q["public"], q["expected"])],
        )
        for r in result(fid):
            body += (
                "<h2>"
                + e(r["tool"])
                + "</h2>"
                + badge(r["reason"])
                + " · "
                + (
                    str(r["matches"]) + " of " + str(r["tested"]) + " calls matched"
                    if r["tested"]
                    else "Execution untested"
                )
            )
            if r.get("diagnostic"):
                body += "<p>" + e(r["diagnostic"]) + "</p>"
            if "smallest" in r:
                body += (
                    "<p>Smallest tested failure</p><pre>"
                    + e(dump(r["smallest"]))
                    + "</pre>"
                )
            body += f"<pre>make case RUN={rid} CASE={r['id']}</pre>"
        controls = read(d / "controls.json")
        w = next(
            c["smallest"] for c in controls if c["id"] == "control-" + fid + "-hard"
        )
        body += (
            "<h2>Control witness</h2><p>The deliberate error passed the public examples. Its smallest sampled failure is shown below.</p><pre>"
            + e(dump(w))
            + "</pre>"
        )
        b = [r for r in rows if r["track"] == "B" and r["fixture"] == fid]
        if b:
            body += table(
                "Verifier witnesses",
                ["Tool", "Trial", "Result", "Witnesses"],
                [
                    [
                        e(r["tool"]),
                        r["cohort"] + " / " + r["stratum"],
                        r["reason"],
                        e(dump(r["witnesses"])),
                    ]
                    for r in b
                ],
            )
        page(
            case(fid),
            fid + " · " + q["name"],
            body
            + "<p>"
            + link(
                data + "cases.json", "Exact inputs, expected values and candidate ports"
            )
            + "</p>",
        )
    tools = ""
    for x in read(d / "inventory.json"):
        tools += (
            "<article><h2>"
            + link(x["url"], x["id"])
            + "</h2><code>"
            + link(x["sources"][0], x["commit"])
            + "</code><p>"
            + e(x["workflow"])
            + "</p><p>Translation · "
            + e(x["A"])
            + "<br>Verification · "
            + e(x["B"])
            + "<br>Evidence · "
            + e(x["evidence"])
            + "</p></article>"
        )
    page(PREFIX + "tools/", "Tool inventory", supplement + tools)
    method = '<p class="lede">' + AFF + "</p>"
    for p in (d / "methodology.md").read_text().split("\n\n")[2:]:
        method += (
            "<h2>" + e(p[3:]) + "</h2>"
            if p.startswith("## ")
            else "<p>" + e(p) + "</p>"
        )
    page(
        PREFIX + "methodology/",
        "How we tested",
        method
        + "<p>"
        + link(data + "plan.json", "Frozen plan")
        + " · "
        + link(data + "controls.json", "Control outcomes")
        + "</p>",
    )
    shutil.copyfile("site/style.css", root / "style.css")
    fonts = P(os.getenv("FONTS", "../jakegoldsborough.com/static/fonts"))
    for family in ["vault-alarm", "atkinson-hyperlegible", "berkeley-mono"]:
        shutil.copyfile(
            fonts / (family + "-regular.woff2"), root / (family + "-regular.woff2")
        )
    shutil.copyfile("site/theme.js", root / "theme.js")
    shutil.copyfile("site/LICENSE-moist-research.txt", root / "LICENSE-moist-research.txt")
    shutil.copyfile("LICENSE", root / "LICENSE.txt")


def build(rid):
    with tempfile.TemporaryDirectory(dir=".") as tmp:
        out = P(tmp).resolve() / "web"
        subprocess.run(
            ["zola", "build", "--output-dir", str(out)],
            cwd=os.getenv("RESEARCH", "../moist-research"),
            check=True,
        )
        render(BASE / rid, out)
        replace(out, P("preview"))


if __name__ == "__main__":
    build(sys.argv[1])
