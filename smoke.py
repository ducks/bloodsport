import json
import sys
import tempfile
from pathlib import Path as P

from adapters import agnogad, invoke
from pilot import capture, probe, save
from suite import wrap
from worker import compile_port, execute


def run():
    q = dict(
        name="plus",
        source="def plus(x: int) -> int:\n    return x + 2\n",
        inputs=[[1], [3], [0]],
        expected=[3, 5, 2],
        observed=[3, 5, 2],
        trap="add two",
        sig="(x: i64) -> i64",
        params={"x": "i64"},
    )
    port = "namespace bloodport\npub struct PortError { message: str }\npub fn port(x: i64) -> i64 fails { PortError } { x + 2 }\n"
    log = probe()
    with tempfile.TemporaryDirectory() as d:
        exe = P(d) / "app"
        log["build_control"] = compile_port(wrap(q, port), exe)
        assert log["build_control"]["exit"] == 0
        assert json.loads(capture(execute(exe, [1]))["stdout"]) == 3
        for owner in ("vincentkoc", "lw-xiong"):
            rec = capture(invoke(owner, q))
            assert rec["exit"] == 0 and "+ 2" in rec["stdout"], rec
            log[owner] = rec
        for owner in ("agnogad", "srsjony"):
            for k, p in enumerate([port, port.replace("+ 2", "+ 1")]):
                rec = capture(
                    agnogad(q, p) if owner == "agnogad" else invoke(owner, q, p)
                )
                assert json.loads(rec["stdout"])["matched"] == [3, 0][k], rec
                log[owner + str(k)] = rec
        log["ducks"] = capture(invoke("ducks", q, port))
        print("ducks", log["ducks"]["exit"], log["ducks"]["stderr"].splitlines()[-1])
        if "--reserve" in sys.argv:
            log["haalp"] = capture(invoke("haalp", q))
    dest = P(".work/smoke-run.json")
    save(dest, log)
    print("Control, two translators and two verifiers passed. Details in", dest)


if __name__ == "__main__":
    run()
