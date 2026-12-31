"""Isolated import test. Never replace a real run with this test copy."""

import shutil
import sys
import tempfile
from pathlib import Path as P

from preview import BASE, dump, read, render, replace
from report import checksums, digest

rid = sys.argv[1]
with tempfile.TemporaryDirectory() as temp:
    tmp = P(temp)
    first = tmp / "first"
    first.mkdir()
    render(BASE / rid, first)
    other = tmp / "test-refresh"
    shutil.copytree(BASE / rid, other)
    plan = read(other / "plan.json")
    plan["id"] = other.name
    manifest = read(other / "manifest.json")
    manifest["freeze"].update(utc="2001-01-01", sha256=digest(plan))
    report = other / "report.md"
    report.write_text(report.read_text().replace(rid, other.name))
    for name, value in [("plan", plan), ("manifest", manifest)]:
        (other / (name + ".json")).write_text(dump(value))
    (other / "checksums.txt").write_text(checksums(other))
    new = tmp / "new"
    new.mkdir()
    render(other, new)
    replace(new, first)
    home = first / "bloodsport/index.html"
    assert rid not in home.read_text() and "2001-01-01" in home.read_text()
    assert not (first / "bloodsport/runs" / rid).exists()
    (other / "summary.json").write_text("{}")
    try:
        render(other, new)
    except ValueError:
        pass
    else:
        raise AssertionError("unvalidated refresh")
    assert "2001-01-01" in home.read_text()
print("Second import and failed refresh passed")
