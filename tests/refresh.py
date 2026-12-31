"""Isolated import test. Never replace a real run with this test copy."""

import shutil
import sys
import tempfile
from pathlib import Path as P

from preview import BASE, dump, read, render, replace
from report import checksums, digest, article, lines, summary

rid = sys.argv[1]
with tempfile.TemporaryDirectory() as temp:
    tmp = P(temp)
    first = tmp / "first"
    first.mkdir()
    render(BASE / rid, first)
    assert "15 passing ports" in (first / "runs/index.html").read_text()
    empty = tmp / "empty"
    render(None, empty)
    assert "No scored runs" in (empty / "runs/index.html").read_text()
    assert not list(empty.rglob("evidence"))
    assert "P12" in (empty / "suite/index.html").read_text()
    other = tmp / "test-refresh"
    shutil.copytree(BASE / rid, other)
    plan = read(other / "plan.json")
    plan["id"] = other.name
    manifest = read(other / "manifest.json")
    manifest["freeze"].update(utc="2001-01-01", sha256=digest(plan))
    rows = lines(other / "results.jsonl")
    row = next(r for r in rows if r["id"] == "A-P01-vincentkoc")
    row.update(
        reason="worker-unavailable",
        matches=0,
        tested=0,
        phase={},
        public=False,
        held=False,
        diagnostic="<script>alert(1)</script>",
    )
    observations = read(other / "observations.json")
    del observations[row["id"]]
    totals = summary(plan, rows)
    (other / "results.jsonl").write_text("".join(dump(r) + "\n" for r in rows))
    (other / "report.md").write_text(
        article(plan, rows, totals, read(other / "cases.json")["fixtures"])
    )
    for name, value in [
        ("observations", observations),
        ("summary", totals),
        ("plan", plan),
        ("manifest", manifest),
    ]:
        (other / (name + ".json")).write_text(dump(value))
    (other / "checksums.txt").write_text(checksums(other))
    new = tmp / "new"
    new.mkdir()
    render(other, new)
    replace(new, first)
    home = first / "runs/index.html"
    assert rid not in home.read_text() and "2001-01-01" in home.read_text()
    assert not (first / "runs" / rid).exists()
    assert "14 passing ports" in home.read_text()
    assert "Partial" in (first / "runs" / other.name / "index.html").read_text()
    case = (first / "runs" / other.name / "cases/P01/index.html").read_text()
    assert (
        "Unavailable" in case
        and "&lt;script&gt;" in case
        and "<script>alert" not in case
    )
    extra = other / "private.log"
    extra.write_text("extra file")
    (other / "checksums.txt").write_text(checksums(other))
    try:
        render(other, tmp / "unsafe")
    except ValueError:
        pass
    else:
        raise AssertionError("unexpected file accepted")
    extra.unlink()
    (other / "summary.json").write_text("{}")
    (other / "checksums.txt").write_text(checksums(other))
    try:
        render(other, new)
    except ValueError:
        pass
    else:
        raise AssertionError("unvalidated refresh")
    assert "2001-01-01" in home.read_text()
print("Second import and failed refresh passed")
