"""Fetch the pinned Pyodide core and unpack only the files the browser needs.

python tools/fetch_pyodide.py [already-downloaded-archive]
"""

import hashlib
import io
import sys
import tarfile
import urllib.request
from pathlib import Path, PurePosixPath

VERSION = "314.0.8"
SHA256 = "ff3e5f9d9bc8e98ff30b99515535fc24d375994f47a978c61975d653e162ca37"
URL = (
    "https://github.com/pyodide/pyodide/releases/download/"
    f"{VERSION}/pyodide-core-{VERSION}.tar.bz2"
)
WANTED = {
    "pyodide.mjs",
    "pyodide.asm.mjs",
    "pyodide.asm.wasm",
    "python_stdlib.zip",
    "pyodide-lock.json",
}
DEST = Path(__file__).parents[1] / "web" / "vendor" / "pyodide"


def main(archive=None):
    if archive:
        data = Path(archive).read_bytes()
    else:
        with urllib.request.urlopen(URL) as res:
            data = res.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != SHA256:
        sys.exit(f"Hash mismatch: got {digest}, expected {SHA256}. Nothing unpacked.")
    DEST.mkdir(parents=True, exist_ok=True)
    found = set()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:bz2") as tar:
        for member in tar:
            name = PurePosixPath(member.name).name
            if member.isfile() and name in WANTED:
                (DEST / name).write_bytes(tar.extractfile(member).read())
                found.add(name)
    if found != WANTED:
        sys.exit(f"Missing from archive: {sorted(WANTED - found)}")
    print(f"Pyodide {VERSION} ready in {DEST}")


if __name__ == "__main__":
    main(*sys.argv[1:2])
