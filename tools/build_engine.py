"""Zip the Python engine into web/engine.zip for the browser (same bytes every build)."""

import zipfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
OUT = ROOT / "web" / "engine.zip"


def main():
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted((ROOT / "src").rglob("*.py")):
            info = zipfile.ZipInfo(path.relative_to(ROOT / "src").as_posix())
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, path.read_bytes().replace(b"\r\n", b"\n"))
    print(f"{OUT.name}: {OUT.stat().st_size} bytes")


if __name__ == "__main__":
    main()
