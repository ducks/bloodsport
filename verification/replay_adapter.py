"""Supply exact, newly captured public streams to the schema 1 verifier."""

import contextlib
import json
import resource
import subprocess
import tempfile
from pathlib import Path

from adapters import captures, compiler
from pilot import capture
from report import check
from suite import dump, same
from worker import compile_port, worker

BUILD = Path(".work/bs02")
# Match the stdin adapter used for agnogad, leaving the candidate bytes intact.
MAIN = """
pub fn main() -> u8 needs { std.sys.Stdio } fails { std.sys.IoError } {
    let buf = std.bytes.Bytes.new()
    while std.sys.Stdio.read_in(mut buf)? > 0 {}
    let a: Vec<i64> = std.json.decode(buf.to_str() ?? "") catch { std.json.Bad { .. } => return 2 }
    let y = port(ARGS) catch { PortError { .. } => return 3 }
    std.sys.Stdio.write_out(std.json.encode(y))?
    0
}
"""
COMMAND = """mkdir source
cp /input/{app.py,run.py} source/
/tool init --source /tmp/source --from python --output /tmp/trial >&2
cd trial
cp -r /input/artifacts /input/captures /input/fixtures .
/tool assess . --review artifacts/review.json >&2
/tool baseline . --run fixed >&2
cp /input/candidate blood/port.blood
/tool import . --run fixed --json
set +e
/tool verify . --json >&2
status=$?
cmp /input/candidate blood/port.blood >&2 && cmp /input/app.py ../source/app.py >&2 && cmp /input/run.py ../source/run.py >&2 || exit 119
exit "$status"
"""


def target(exe, stdin):
    cmd = "prlimit --as=268435456 --cpu=2 -- bwrap --unshare-all --die-with-parent --new-session --clearenv --cap-drop ALL".split()
    for lib in "ld-linux-x86-64.so.2 libc.so.6 libm.so.6 libgcc_s.so.1 libsmartcols.so.1".split():
        cmd += ["--ro-bind", "/usr/lib/" + lib, "/lib64/" + lib]
    cmd += [
        "--symlink",
        "lib64",
        "/lib",
        "--symlink",
        "/lib64",
        "/usr/lib",
        "--ro-bind",
        str(exe.resolve()),
        "/app",
        "--ro-bind",
        "/usr/bin/prlimit",
        "/limit",
        "--remount-ro",
        "/",
        "--",
        "/limit",
        "--nproc=1",
        "/app",
    ]

    def limit():
        resource.setrlimit(resource.RLIMIT_FSIZE, (8192, 8192))

    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        subprocess.run(
            cmd,
            input=stdin.encode(),
            stdout=out,
            stderr=err,
            timeout=3,
            check=True,
            preexec_fn=limit,
        )
        check(err.tell() == 0 and out.tell() < 8192, "target diagnostic or overflow")
        out.seek(0)
        return out.read().decode()


def prepare(q, port):
    driver = (
        "import json,sys,app\nprint(json.dumps(app."
        + q["name"]
        + '(*json.load(sys.stdin))),end="")'
    )
    wrapper = MAIN.replace(
        "ARGS", ", ".join(f"a[{i}]" for i in range(len(q["params"])))
    )
    outputs = []
    with tempfile.TemporaryDirectory() as d:
        exe = Path(d) / "app"
        build = compile_port(port + wrapper, exe)
        check(build["exit"] == 0, build)
        for a in q["inputs"][:3]:
            outputs.append(target(exe, dump(a)))
    files = captures(dict(q, observed=[json.loads(x) for x in outputs]))
    files.update({"app.py": q["source"], "run.py": driver, "candidate": port + wrapper})
    review = json.loads(files["artifacts/review.json"])
    review["files"].append("run.py")
    files["artifacts/review.json"] = dump(review)
    meta = "captures/fixed/tools.json"
    files[meta] = dump(
        dict(json.loads(files[meta]), source=["python3", "run.py"], blood=compiler)
    )
    for i, a in enumerate(q["inputs"][:3]):
        r = capture(
            worker(
                "cd /input; python3 run.py < row",
                {"app.py": q["source"], "run.py": driver, "row": dump(a)},
            )
        )
        check(
            not r["exit"]
            and not r["stderr"]
            and same(json.loads(r["stdout"]), q["expected"][i]),
            "source mismatch",
        )
        files[f"captures/fixed/source/row{i}/stdout"] = r["stdout"]
        files[f"captures/fixed/target/row{i}/stdout"] = outputs[i]
    return files, build


def verify(files, patched=True):
    with contextlib.chdir(BUILD if patched else "."):
        return capture(worker(COMMAND, files, "ducks"))


def normalize(q, raw):
    try:
        s = json.loads(raw["stdout"])["data"]
        ids = [x["case"] for x in s["failures"]]
        if (
            s["total"] != 3
            or s["matched"] != 3 - len(ids)
            or raw["exit"] != (4 if ids else 0)
        ):
            raise ValueError("verify disagreed with import")
        if not set(ids) <= set(["row0", "row1", "row2"]) or len(set(ids)) != len(ids):
            raise ValueError("invalid case IDs")
        return dict(
            reason="rejected" if ids else "agreement",
            tested=3,
            matches=s["matched"],
            witnesses=[q["inputs"][int(i[-1])] for i in ids],
        )
    except (KeyError, TypeError, ValueError):
        return dict(reason="tool-error", tested=0, matches=None, witnesses=[])


def smoke():
    q = dict(
        name="plus",
        source="def plus(x: int) -> int:\n    return x + 2\n",
        inputs=[[1], [3], [0]],
        expected=[3, 5, 2],
        trap="add two",
        params=["x"],
    )
    port = "namespace bloodport\npub struct PortError { message: str }\npub fn port(x: i64) -> i64 fails { PortError } { x + 2 }\n"
    for k, p in enumerate([port, port.replace("+ 2", "+ 1")]):
        files, _ = prepare(q, p)
        if not k:
            original = verify(files, False)
            check(
                original["exit"] == 3
                and "incompatible Blood identity" in original["stderr"],
                original,
            )
        r = verify(files)
        check(normalize(q, r)["matches"] == [3, 0][k], r)
        print("Smoke", r["exit"], normalize(q, r))


if __name__ == "__main__":
    smoke()
