"""Provision only the additional probes after the existing make provision."""

import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from report import check, sha
from suite import read
from worker import worker


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def checkout(owner):
    base = Path(".work") / owner
    base.mkdir(exist_ok=True)
    tool = next(t for t in read("inventory.json") if t["owner"] == owner)
    pin = tool["commit"]
    repo = base / "repo"
    if not repo.exists():
        run("git", "init", "--bare", repo)
        run("git", "-C", repo, "fetch", "--depth=1", tool["url"] + ".git", pin)
    check(not (base / "src").exists(), "provision in a fresh checkout")
    with tempfile.TemporaryFile() as f:
        run("git", "-C", repo, "archive", pin, stdout=f)
        f.seek(0)
        with tarfile.open(fileobj=f) as tar:
            tar.extractall(base / "src", filter="data")


def paint(root):
    directory = root / ".work/haalp/src"
    shutil.copytree(".work/haalp/src", directory)
    result, binary = worker(
        "cd /tool; blood build -o /tmp/tool >&2; cat /tmp/tool",
        owner="haalp",
        timeout=180,
        build=True,
    )
    check(not result["exit"] and binary.startswith(b"\x7fELF"), "paint build failed")
    path = directory / "tool"
    path.write_bytes(binary)
    path.chmod(0o755)


def provision():
    root = Path(".work/extra")
    for owner in ("cmdr-chara", "nazeeh111", "QromaDigital"):
        checkout(owner)
    src = Path(".work/cmdr-chara/src/skills/blood-anything")
    target = root / ".work/cmdr-chara/src"
    shutil.copytree(src / "scripts", target)
    run(
        sys.executable,
        "-m",
        "pip",
        "install",
        "--only-binary=:all:",
        "--target",
        target / "parsers",
        "-r",
        src / "requirements-ast.txt",
        "tree-sitter==0.27.0",
    )
    paint(root)
    release = Path(".work/download/rewrite-in-blood-20261231.0.0-x86_64-linux.tar.gz")
    if not release.exists():
        run(
            "gh",
            "release",
            "download",
            "v20261231.0.0",
            "-R",
            "ducks/rewrite-in-blood",
            "-p",
            release.name,
            "-D",
            release.parent,
        )
    check(
        sha(release)
        == "763f9059fb18956bb910faaf21588d16c88fd7b7c00425f6e9e376ea0252ae2f",
        "unexpected release",
    )
    tool = root / ".work/ducks/tool"
    tool.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(release) as tar:
        tool.write_bytes(
            tar.extractfile(
                release.name.removesuffix(".tar.gz") + "/rewrite-in-blood"
            ).read()
        )
    tool.chmod(0o755)
    run("bash", "scripts/provision.sh", "QromaDigital")


if __name__ == "__main__":
    if sys.argv[1:] == ["--native"]:
        check("BLOOD_HOME" in os.environ, "set BLOOD_HOME for 0.0.26")
        paint(Path(".work/extra-native"))
    else:
        provision()
