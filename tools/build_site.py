"""Build the publishable site into site/, with an offline copy.

Needs web/vendor/pyodide (tools/fetch_pyodide.py). Run: python tools/build_site.py
"""

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
WEB, SITE = ROOT / "web", ROOT / "site"


def main():
    if not (WEB / "vendor" / "pyodide" / "pyodide.asm.wasm").exists():
        sys.exit("Pyodide is missing. Run tools/fetch_pyodide.py first.")
    for tool in ("build_engine.py", "build_teaching.py"):
        subprocess.run([sys.executable, str(ROOT / "tools" / tool)], check=True)
    if SITE.exists():
        shutil.rmtree(SITE)
    shutil.copytree(WEB, SITE)
    index = SITE / "index.html"
    html = index.read_text(encoding="utf-8")
    flagged = html.replace("<title>", '<meta name="ff-offline" content="1">\n<title>', 1)
    if flagged == html:
        sys.exit("index.html has no <title>")
    index.write_text(flagged, encoding="utf-8", newline="\n")
    shutil.copy(ROOT / "LICENSE", SITE / "LICENSE.txt")
    shutil.copy(ROOT / "NOTICE", SITE / "NOTICE.txt")
    files = sorted(p for p in SITE.rglob("*") if p.is_file())
    digest = hashlib.sha256()
    for p in files:
        digest.update(p.relative_to(SITE).as_posix().encode() + p.read_bytes())
    names = ["./"] + [p.relative_to(SITE).as_posix() for p in files]
    sw = (ROOT / "tools" / "sw.template.js").read_text(encoding="utf-8")
    sw = sw.replace("@VERSION@", digest.hexdigest()[:12]).replace("@FILES@", json.dumps(names))
    (SITE / "sw.js").write_text(sw, encoding="utf-8", newline="\n")
    print(f"site/: {len(files) + 1} files, version {digest.hexdigest()[:12]}")


if __name__ == "__main__":
    main()
