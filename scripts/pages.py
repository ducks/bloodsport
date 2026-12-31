"""Build a complete checksum-pinned project for the Moist Research importer."""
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
    site = root / "bloodsport"
    files = {str(p.relative_to(site)): sha(p) for p in site.rglob("*") if p.is_file()}
    manifest = site / "project.json"
    manifest.write_text(dump({"version": 1, "files": files}) + "\n")
    print(sha(manifest), "project.json", len(files), "files")
    replace(root, dest)
