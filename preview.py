import os
import shutil
import re
import tomllib
from string import Template
import sys
import tempfile
from html import escape as e
from pathlib import Path as P

from report import AFF, BASE, check, dump, read, replace, validate, sha

from suite import suite
from verification.export import DEST, ORIGINAL, audit

SITE = P("site")
CONFIG = tomllib.loads((SITE / "config.toml").read_text())
COMMON = "checksums.txt plan.json report.md results.jsonl summary.json".split()
PRIMARY = (
    COMMON
    + "cases.json controls.json fixtures.json inventory.json manifest.json methodology.md observations.json reproduce.md result-v1.json".split()
)
SECONDARY = COMMON + "compiler.patch complete.json freeze.json protocol.md".split()
ARROW = '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 19 19 5M6 5h13v13"/></svg>'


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


def checked_files(d, names):
    check(
        not d.is_symlink()
        and d.is_dir()
        and {p.name for p in d.iterdir()} == set(names),
        "unexpected export contents",
    )


def render(d, out):
    root = out
    root.mkdir(parents=True, exist_ok=True)
    assets = os.getenv("ASSET_BASE", "/assets/")
    check(re.fullmatch(r"/(?:[a-zA-Z0-9_-]+/)+", assets), "invalid asset base")
    check(
        assets.split("/")[1] not in {"runs", "suite", "tools", "methodology"},
        "reserved asset base",
    )
    target = root / assets.strip("/")
    target.mkdir(parents=True)
    for name in [
        "style.css",
        "theme.js",
        "glove.svg",
        "gloves-dark.webp",
        "gloves-light.webp",
    ]:
        shutil.copyfile(SITE / name, target / name)
    fonts = P(os.getenv("FONTS", "../jakegoldsborough.com/static/fonts"))
    for line in (SITE / "fonts.sha256").read_text().splitlines():
        digest, name = line.split()
        shutil.copyfile(fonts / name, target / name)
        check(sha(target / name) == digest, "wrong font " + name)
    shutil.copyfile("LICENSE", root / "LICENSE.txt")
    layout = Template((SITE / "layout.html").read_text())
    mark = (
        (SITE / "glove.svg")
        .read_text()
        .replace("<svg ", '<svg aria-hidden="true" ')
        .replace("#df5314", "currentColor")
        .replace("#fbf1c7", "var(--bg)")
    )
    common = dict(assets=assets, research=CONFIG["research"], external=ARROW)

    def page(url, title, body, study=None, identifier=None, when=None, evidence=None):
        nav = ""
        for path, label in [
            ("/tools/", "Tools"),
            ("/runs/", "Runs"),
            ("/methodology/", "Method"),
        ]:
            current = (
                ' aria-current="page"'
                if url == path
                else ' aria-current="location"'
                if url.startswith(path)
                else ""
            )
            nav += f'<a href="{path}"{current}>{label}</a>'
        if url != "/":
            meta = ""
            if study:
                meta = f"<small>{link('/runs/', 'Study ' + study)} / {e(when)} UTC / {link('/runs/' + identifier + '/', identifier)}</small>"
                body += "<p>" + link(evidence + "report.md", "Read the report") + "</p>"
            body = meta + "<h1>" + e(title) + "</h1>" + body
        dest = root / url.strip("/")
        if url.endswith("/"):
            dest.mkdir(parents=True, exist_ok=True)
            dest = dest / "index.html"
        dest.write_text(
            layout.substitute(
                **common,
                title=e(title),
                canonical=CONFIG["origin"] + url,
                repository=CONFIG["repository"],
                mark=mark,
                nav=nav,
                kind="home" if url == "/" else "document",
                body=body,
            )
        )

    page(
        "/404.html",
        "Page not found",
        "<p>Try the "
        + link("/runs/", "run archive")
        + " or the "
        + link("/suite/", "suite")
        + ".</p>",
    )
    has_run = d is not None
    if has_run:
        checked_files(d, PRIMARY)
        check(read(d / "manifest.json")["schema"] == 1, "manifest version")
        rows = validate(d)
        plan = read(d / "plan.json")
        rid = plan["id"]
        check(
            rid == d.name and re.fullmatch("[a-z0-9][a-z0-9-]+", rid), "campaign path"
        )
        s = read(d / "summary.json")
        qs = read(d / "fixtures.json")
        run = "/runs/" + rid + "/"
        data = run + "evidence/"
        date = read(d / "manifest.json")["freeze"]["utc"][:10]
        check(re.fullmatch(r"\d{4}-\d{2}-\d{2}", date), "freeze date")
    else:
        qs = {
            fid: dict(
                name=q["name"],
                source=q["source"],
                trap=q["trap"],
                public=q["inputs"][:3],
                expected=q["expected"][:3],
            )
            for fid, q in suite(0).items()
        }
    repeat = []
    second = ""
    if d == ORIGINAL and (DEST.exists() or DEST.is_symlink()):
        checked_files(DEST, SECONDARY)
        repeat = audit(DEST)
        for path in DEST.iterdir():
            check(
                not re.search(
                    r"/home/|/tmp/|/nix/store/|gh[pousr]_[a-zA-Z0-9]{20}|PRIVATE KEY|api_key=",
                    path.read_text(),
                ),
                "unsafe verifier data",
            )
        trial = "/runs/" + DEST.name + "/"
        evidence = trial + "evidence/"
        fixed = read(DEST / "summary.json")["fixed"]
        second = f'<a class="bout" href="{trial}"><span><em>02 /</em> Verification replay</span><span class="meta">{len(fixed)} verifiers including Rewrite in Blood　{ARROW}</span></a>'
        second += f'<a class="bout" href="/runs/deadline/"><span><em>03 /</em> Missed deadlines</span><span class="meta">Nine tools　{ARROW}</span></a>'
        second += f'<a class="bout" href="/runs/discovery/"><span><em>04 /</em> Native discovery</span><span class="meta">Rewrite in Blood · Two releases　{ARROW}</span></a>'
        second += f'<a class="bout" href="/runs/band/"><span><em>05 /</em> Six ways to fail</span><span class="meta">Nine tools · Ten seeds　{ARROW}</span></a>'
    home = Template((SITE / "home.html").read_text()).substitute(
        **common, count=len(qs), first=run if has_run else "/suite/", second=second
    )
    if not has_run:
        home += "<p>Prelaunch · No scored runs yet.</p>"
    page("/", "Who checks the port?", home)
    contracts = '<p class="lede">Python to Blood. Each function has three public examples. The judge keeps additional calls separate.</p>'
    for fid, q in qs.items():
        title = e(fid + " · " + q["name"])
        contracts += (
            "<article><h2>"
            + title
            + "</h2><p>"
            + e(q["trap"])
            + "</p><pre>"
            + e(q["source"])
            + "</pre>"
        )
        contracts += table(
            "Public examples for " + fid,
            ["Python input", "Expected"],
            [
                [e(dump(a)), e(dump(y))]
                for a, y in zip(q["public"], q["expected"], strict=True)
            ],
        )
        if has_run:
            contracts += (
                "<p>"
                + link(run + "cases/" + fid + "/", "Inspect the result for " + fid)
                + "</p>"
            )
        contracts += "</article>"
    page("/suite/", "The suite", contracts)
    tools = (
        "<p>"
        + e(AFF)
        + "</p><p>The inventory records documented workflows and qualification checks at the original pins. A draft must produce a Blood port without help. A verifier checks a supplied port. The two tasks have separate results.</p>"
    )
    if has_run:
        tools += "<p>" + link(run, "Translation and initial verification") + "</p>"
    if repeat:
        tools += (
            "<p>"
            + link(trial, "Verification replay with the patched Rewrite in Blood")
            + "</p>"
        )
    exercised = {r["tool"] for r in rows + repeat} if has_run else set()
    for x in read(d / "inventory.json" if has_run else "inventory.json"):
        check(
            x["url"] == "https://github.com/" + x["id"]
            and x["sources"][0].startswith("https://github.com/"),
            "tool URL",
        )
        tools += (
            "<article><h2>"
            + link(x["url"], x["id"])
            + "</h2><small>"
            + ("Scored adapter" if x["id"] in exercised else "Inventory only")
            + "</small><p><code>"
            + link(x["sources"][0], x["commit"])
            + "</code></p><p>"
            + e(x["workflow"])
            + "</p><p>Translation · "
            + e(x["A"])
            + "<br>Verification · "
            + e(x["B"])
            + "<br>Evidence · "
            + e(x["evidence"])
            + "</p></article>"
        )
    page("/tools/", "Tool inventory", tools)
    method = (
        '<p class="lede">'
        + e(AFF)
        + "</p>"
        + (SITE / "method.html").read_text()
        + "<p>"
        + link(
            CONFIG["repository"] + "/blob/main/CONTRIBUTING.md",
            "Dispute a result or submit an adapter",
        )
        + "</p>"
    )
    if has_run:
        method += (
            "<p>"
            + link(data + "methodology.md", "Frozen protocol")
            + " · "
            + link(data + "plan.json", "Campaign plan")
            + "</p>"
        )
    page("/methodology/", "How we tested", method)
    if not has_run:
        page(
            "/runs/",
            "Runs",
            "<p>No scored runs yet. " + link("/suite/", "Explore the suite") + "</p>",
        )
        return
    names = s["order"]
    total = sum(v["verified"] for v in s["A"].values())
    status = "Partial" if any(v["missing"] for v in s["A"].values()) else "Complete"
    index = f"<article><h2>{link(run, '01 / The first bout')}</h2><small>{rid} · {date} · {status}</small><p>{total} passing ports across {len(qs)} Python functions.</p>"
    for n in names:
        v = s["A"][n]
        index += (
            f"<p><code>{e(n)}</code> · {v['verified']} / {v['assigned']} passed</p>"
        )
    index += "</article>"
    if repeat:
        index += f"<article><h2>{link(trial, '02 / Verification replay')}</h2><small>{DEST.name} · Complete</small><p>Each verifier checked the same twelve candidates. The Rewrite in Blood build includes a compiler identity patch.</p>"
        for owner, record in fixed.items():
            name = next(r["tool"] for r in repeat if r["owner"] == owner)
            index += f"<p><code>{e(name)}</code> · {record['easy'].get('rejected', 0)} / 4 easy and {record['hard'].get('rejected', 0)} / 4 hard mistakes detected</p>"
        index += "</article>"
        index += '<article><h2><a href="/runs/deadline/">03 / Who finds the missed deadline?</a></h2><p>All nine tools · Exploratory. How much does the choice of inputs matter?</p></article>'
        index += '<article><h2><a href="/runs/discovery/">04 / Native discovery</a></h2><p>Can Rewrite in Blood find a counterexample without supplied inputs?</p></article>'
        deadline_page(page)
        index += '<article><h2><a href="/runs/band/">05 / Six ways to fail</a></h2><p>All nine generators ran against the same six faulty ports and one correct control. Ten seeds per candidate.</p></article>'
        discovery_page(page)
        band_page(page)
    page("/runs/", "Runs", index)
    if repeat:
        verification_pages(page, d, qs, repeat, trial, evidence, fixed, data, out)
    primary_pages(page, d, qs, rows, rid, s, run, data, date, status, out, plan)


def verification_pages(page, d, qs, repeat, trial, evidence, fixed, data, out):
    controls = read(d / "controls.json")
    observed = read(d / "observations.json")
    expected = read(d / "cases.json")["fixtures"]
    for fid in sorted({r["fixture"] for r in repeat}):
        q = qs[fid]
        detail = "<p>" + e(q["trap"]) + "</p><pre>" + e(q["source"]) + "</pre>"
        for r in repeat:
            if r["fixture"] != fid:
                continue
            detail += (
                "<h2>" + e(r["tool"]) + "</h2><code>" + e(r["revision"]) + "</code>"
            )
            if r["owner"] == "ducks":
                detail += " · " + link(evidence + "compiler.patch", "Applied patch")
            detail += (
                "<p>"
                + e(r["mode"] + " / " + r["stratum"] + " / " + r["reason"])
                + "</p><pre>Witness inputs · "
                + e(dump(r["witnesses"]))
                + "\nmake case RUN="
                + DEST.name
                + " CASE="
                + e(r["id"])
                + "</pre>"
            )
        detail += "<h2>Independent control observations</h2>"
        for c in controls:
            if c["id"].startswith("control-" + fid + "-"):
                detail += f"<h2>{e(c['id'])}</h2>"
                values = observed[c["id"]]
                detail += table(
                    "Control calls",
                    ["Input", "Python", "Blood"],
                    [
                        [e(dump(a)), e(dump(y)), e(z["stdout"])]
                        for a, y, z in zip(
                            expected[fid]["inputs"][:3],
                            expected[fid]["expected"][:3],
                            values[:3],
                            strict=True,
                        )
                    ],
                )
                if "smallest" in c:
                    detail += (
                        "<p>Smallest tested mismatch</p><pre>"
                        + e(dump(c["smallest"]))
                        + "</pre>"
                    )
        detail += (
            "<p>"
            + link(data + "observations.json", "Exact observed outputs")
            + " · "
            + link(data + "cases.json", "Expected values and candidate programs")
            + "</p>"
        )
        page(
            trial + "cases/" + fid + "/",
            fid + " · Verification of " + q["name"],
            detail,
            "02",
            DEST.name,
            read(DEST / "freeze.json")["utc"][:10],
            evidence,
        )
    followup = '<p class="lede">Can three verifiers spot the same mistakes on the same three calls per function?</p><p>We maintain rewrite-in-blood. This local patch recognizes the exact Linux release and Nix compiler images. The original release blocked at import. The first study remains unchanged.</p>'
    followup += table(
        "Fixed replay",
        ["Verifier", "Good ports", "Easy mutants", "Hard mutants"],
        [
            [
                e(next(r["tool"] for r in repeat if r["owner"] == owner))
                + (" (local patch)" if owner == "ducks" else ""),
                *[
                    ", ".join(f"{v} {e(label)}" for label, v in fixed[owner][k].items())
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
                link(trial + "cases/" + r["fixture"] + "/", r["fixture"]),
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
        f"<h2>Evidence</h2><pre>make replay RUN={DEST.name}</pre><p>"
        + " · ".join(link(evidence + p.name, p.name) for p in sorted(DEST.iterdir()))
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


def band_page(page):
    from studies.band_results import TOOLS, within
    from studies.expand_results import validate

    rows = read("studies/expanded.json")
    validate(rows)
    repo = CONFIG["repository"] + "/tree/main/studies/"
    names = {"ducks": "ducks/rewrite-in-blood", "haalp": "haalp/paint2blood"}
    hits = [r for r in rows if r["witness"] is not None and within(r["witness"])]
    outside = [r for r in rows if r["witness"] is not None and not within(r["witness"])]

    def scores(title, columns):
        cells = []
        for owner in sorted(TOOLS, key=str.lower):
            cells.append([e(names.get(owner, owner))] + [
                str(sum(r["owner"] == owner and r["kind"] == kind for r in hits)) + "/10"
                for kind in columns
            ])
        return table(title, ["Tool", *columns.values()], cells)

    body = """<p class="lede">A valid quantity runs from zero through the limit, inclusive. Can nine tools spot six different ways a port can reject a valid order?</p>
    <p>Each cell counts the seeds that exposed a fault with a reported input in the range −16 through 16 for both arguments. All 90 correct controls passed. We maintain Rewrite in Blood and used its released v20270101.0.0 generator.</p>
    <h2>Boundary and single-pair faults</h2>
    <p>The lower fault rejects zero. The upper fault rejects equality. The single-pair fault rejects only (4, 11). Four is between zero and eleven, so the correct answer is <code>true</code>. A tool earns credit for catching the faulty answer <code>false</code>.</p>"""
    body += scores("Original faults", {"lower": "Lower", "upper": "Upper", "inside": "Single pair"})
    body += """<h2>Three more faults</h2>
    <p>One port rejects a quantity of one. Another rejects every valid quantity when the limit is eight. The third rejects quantities from three through the limit whenever the limit is at most seven.</p>"""
    body += scores("Additional faults", {"unit": "One", "capacity": "Limit of 8", "window": "Range"})
    body += f"""<h2>What the counts cover</h2>
    <p>The 630 trials include the original 108 and 522 additional trials. The tools chose their own inputs. We requested 128 probes per seed. Some tools generated extra examples, stopped early or tried malformed inputs. The counts describe these runs without adjusting for those differences.</p>
    <p>In {len(outside)} trials the recorded witness was outside the shared range. Those trials are excluded from the detection counts. The tools may have found other witnesses.</p>"""
    body += "<p>" + link(repo + "expanded.md", "Method and reproduction") + " · " + link(repo + "expanded.json", "All trials") + " · " + link(repo + "band.md", "Original three-seed run") + "</p>"
    page("/runs/band/", "Six ways to fail", body)


def discovery_page(page):
    repo = CONFIG["repository"] + "/tree/main/studies"
    rows = read("studies/versions.json")
    known = read("studies/revisit.json")

    def hits(records):
        return sum(bool(r["failures"]) for r in records)

    lines = []
    for name, label in [
        ("stock", "Stock limit"),
        ("opposite", "Opposite signs"),
        ("radius", "Circle boundary"),
        ("booking", "Booking exception"),
    ]:
        group = [r for r in rows if r["task"] == name and r["faulty"]]
        example = next((str(r["reduced"]) for r in group if r["reduced"]), "None")
        lines.append([label, f"{hits(group)}/3", example])

    body = f"""<p class="lede">Rewrite in Blood found a disagreement in {hits(rows)} of 12 trials with faulty ports. It accepted all 12 correct controls.</p>
    <p>We maintain Rewrite in Blood. We froze the generator before writing these four tasks. For each task we ran a correct and a faulty Blood port against Python. Each seed generated 128 distinct integer pairs from the same declared ranges for both ports.</p>
    <h2>Two releases, same observations</h2>"""
    body += table("Release comparison", ["Release", "Native discovery", "Replay detections"], [
        ["v20261231.0.0", "Unavailable", f"{hits(rows)}/12"],
        ["v20270101.0.0", f"{hits(rows)}/12", f"{hits(rows)}/12"],
    ])
    body += """<p>Both releases replayed captures on the same inputs chosen by the new release. Both agreed on every pair. The new capability is choosing inputs and running trusted adapters. No independent discovery score exists for the older release.</p>
    <h2>Four fresh tasks</h2>"""
    body += table("Faults discovered", ["Fault", "Seeds detecting", "Example after reduction"], lines)
    body += """<p>The stock and circle faults reject boundary values. The signs fault mishandles zero. The booking fault changes just one pair, [13, 21], out of 961. A passing sample can miss a real bug.</p>
    <h2>Revisiting the deadline</h2>"""
    body += f"<p>On the earlier, known faults, native discovery detected {hits(known)} of nine faulty trials. We kept this result separate from the fresh tasks.</p>"
    body += table("Known faults", ["Fault", "Seeds detecting"], [
        [label, str(hits([r for r in known if r["task"] == name])) + "/3"]
        for name, label in [("strict", "Any tie"), ("zero", "Zero"), ("seven", "Seven")]])
    body += "<p>" + link(repo + "/versions.md", "Method and reproduction") + " · " + link(repo + "/versions.json", "Fresh trials") + " · " + link(repo + "/revisit.json", "Deadline trials") + "</p>"
    page("/runs/discovery/", "Native discovery", body)


def deadline_page(page):
    rows = read("studies/deadline.json")["rows"]
    repo = CONFIG["repository"] + "/tree/main/studies"
    body = """<p class="lede">A delivery counts as on time when it arrives exactly at the deadline. What if the port rejects every tie, or only ties at zero or seven?</p>
    <h2>Native generation</h2><p>Each cell counts how many of three seeds exposed the fault. Every tool that generated inputs accepted the correct port. Compiler versions, domains and actual comparison counts varied. One strict witness from vincentkoc fell outside the pilot range.</p>"""
    def counts(owner):
        return [str(sum(r["owner"] == owner and r["kind"] == kind
                        and r["witness"] is not None for r in rows)) + "/3"
                for kind in ("strict", "zero", "seven")]

    heads = ["Tool", "Any tie", "Zero", "Seven"]
    native = [[e(owner), *counts(owner)] for owner in sorted({r["owner"] for r in rows})
              if not owner.startswith("ducks/")]
    native.append(["ducks/rewrite-in-blood v20261231.0.0", "Replay only", "N/A", "N/A"])
    body += table("Independent discovery", heads, native)
    body += """<h2>Rewrite in Blood with supplied inputs</h2>
    <p>We maintain this tool. Bloodsport generated the inputs. The released verifier found all 35 disagreements in 4,356 comparisons with no false positives. With 128 distinct nonpublic inputs per seed, emphasizing ties and their neighbors exposed more of these particular faults.</p>"""
    body += table("Replay", ["Sampler", *heads[1:]], [
        ["Uniform", *counts("ducks/uniform")],
        ["Ties and neighbors", *counts("ducks/neighbors")]])
    body += "<p>" + link(repo + "/deadline.md", "Methods and limitations") + " · " + link(repo + "/deadline.json", "Trial data") + " · " + link(repo, "Six scalar tasks and verifier checks") + "</p>"
    page("/runs/deadline/", "Who finds the missed deadline?", body)


def primary_pages(page, d, qs, rows, rid, s, run, data, date, status, out, plan):
    names = s["order"]
    short = [n.split("/")[0] for n in names]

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

    body = (
        f'<p class="lede">Each tool received the same {len(qs)} assignments. First is '
        + e(short[0])
        + ", second is "
        + e(short[1])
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
            + e(mode)
            + "</h2>"
            + table(
                mode,
                ["Verifier", "Candidate", "Outcome"],
                [
                    [
                        e(n),
                        e(k),
                        e(
                            ", ".join(
                                str(v) + " " + label for label, v in counts.items()
                            )
                        ),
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
    body += f"<h2>Controls</h2>" + table(
        "Controls",
        ["Control", "Outcome", "Matched"],
        [
            [
                link(case(c["id"].split("-")[1]), c["id"]),
                e(c["reason"]),
                f"{c['matches']} / {c['tested']}",
            ]
            for c in read(d / "controls.json")
        ],
    )
    page(
        run,
        "Paired results",
        f"<p>{status} · {e(plan['blood'])}</p><pre>make replay RUN={rid}</pre>" + body,
        "01",
        rid,
        date,
        data,
    )
    shutil.copytree(d, out / data.strip("/"))
    controls = read(d / "controls.json")
    observed = read(d / "observations.json")
    for fid, q in qs.items():
        body = f'<p class="lede">{e(q["trap"])}</p><pre>{e(q["source"])}</pre>'
        body += table(
            "Public inputs",
            ["Public call", "Expected"],
            [[e(dump(a)), e(dump(y))] for a, y in zip(q["public"], q["expected"])],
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
            body += (
                "<p><code>"
                + e(r["commit"])
                + "</code> · "
                + e(", ".join(r["phase"]))
                + "</p>"
            )
            if r["tested"]:
                body += table(
                    "Observed calls",
                    ["Input", "Python", "Blood"],
                    [
                        [e(dump(a)), e(dump(y)), e(z["stdout"])]
                        for a, y, z in zip(
                            q["public"], q["expected"], observed[r["id"]][:3]
                        )
                    ],
                )
            if r.get("diagnostic"):
                body += "<p>" + e(r["diagnostic"]) + "</p>"
            if "smallest" in r:
                body += (
                    "<p>Smallest tested failure</p><pre>"
                    + e(dump(r["smallest"]))
                    + "</pre>"
                )
            body += f"<pre>make case RUN={rid} CASE={e(r['id'])}</pre>"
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
                        e(r["tool"]) + "<br><code>" + e(r["commit"]) + "</code>",
                        e(r["cohort"] + " / " + r["stratum"]),
                        e(r["reason"])
                        + f"<pre>make case RUN={rid} CASE={e(r['id'])}</pre>",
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
            + link(data + "observations.json", "All observed outputs")
            + " · "
            + link(
                data + "cases.json", "Exact inputs, expected values and candidate ports"
            )
            + "</p>",
            "01",
            rid,
            date,
            data,
        )


def build(rid):
    check(re.fullmatch("[a-z0-9][a-z0-9-]+", rid), "invalid run id")
    with tempfile.TemporaryDirectory(dir=".") as tmp:
        out = P(tmp) / "web"
        source = BASE / rid
        if (
            not source.exists()
            and not source.is_symlink()
            and source == ORIGINAL
            and not DEST.exists()
            and not DEST.is_symlink()
        ):
            source = None
        render(source, out)
        replace(out, P("preview"))


if __name__ == "__main__":
    build(sys.argv[1])
