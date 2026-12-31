"""Build the standalone Pages site and a checksum manifest."""

import tempfile
from pathlib import Path

from preview import render
from report import dump, replace, sha
from verification.export import audit, DEST, ORIGINAL

audit(DEST)
dest = Path("dist/pages")
dest.parent.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
    root = Path(temp) / "pages"
    root.mkdir()
    render(ORIGINAL, root)

    files = {str(p.relative_to(root)): sha(p) for p in root.rglob("*") if p.is_file()}
    manifest = root / "project.json"
    manifest.write_text(dump({"version": 1, "files": files}) + "\n")
    print(sha(manifest), "project.json", len(files), "files")
    replace(root, dest)
