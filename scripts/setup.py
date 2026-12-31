"""Explicit networked setup for reviewed pins. No dependency lifecycle scripts."""

import json
import os
import subprocess as sp
import tarfile
import tempfile
from pathlib import Path as P

os.umask(0o022)


def run(*args, **kwargs):
    sp.run(args, check=True, **kwargs)


for tool in json.loads(P("inventory.json").read_text()):
    owner = tool["owner"]
    if owner not in ["vincentkoc", "lw-xiong", "ducks", "agnogad", "srsjony", "haalp"]:
        continue
    dest = P(".work") / owner
    if dest.exists():
        raise SystemExit(f"{dest} already exists. Provision in a clean checkout.")
    dest.mkdir(parents=True)
    repo = dest / "repo"
    pin = tool["commit"]
    run("git", "init", "-q", "--bare", repo)
    run("git", "-C", repo, "fetch", "--depth=1", tool["url"] + ".git", pin)
    with tempfile.TemporaryFile() as f:
        run("git", "-C", repo, "archive", pin, stdout=f)
        f.seek(0)
        with tarfile.open(fileobj=f) as tar:
            members = tar.getmembers()
            if any(not (m.isfile() or m.isdir()) for m in members):
                raise ValueError("nonregular path")
            tar.extractall(dest / "src", filter="data")
    if owner == "vincentkoc":
        run(
            "npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund", cwd=dest / "src"
        )
run("bash", "scripts/provision.sh", "ducks", "srsjony", "agnogad")
