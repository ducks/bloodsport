import fcntl
import os
import re
from pathlib import Path as P

from pilot import run
from report import main

rid = os.environ["RUN"]
if not __debug__ or not re.fullmatch("[a-z0-9][a-z0-9-]+", rid):
    raise ValueError("invalid campaign")
root = P("runs") / rid
if not root.exists() and (P("dist/bloodsport") / rid).exists():
    raise SystemExit("Local snapshot exists. Use make replay or choose a new RUN.")
root.mkdir(mode=0o700, parents=True, exist_ok=True)
with (root / ".lock").open("a") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    if (root / "complete.json").exists():
        print(
            "Completed campaign, replaying only. Supply a new RUN for fresh execution."
        )
        main("replay" if (P("dist/bloodsport") / rid).exists() else "report", rid)
    else:
        run(root)
        main("report", rid)
