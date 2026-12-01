"""Zip the Python engine for the browser (same bytes every build).

engine.zip: everything. bot.zip: only what student code may use. The bot worker has
no board, seed or marking code.
"""

import zipfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
BOT = {"__init__", "grid", "probability", "tasks", "museum"}


def build(name, wanted=None):
    out = ROOT / "web" / name
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted((ROOT / "src").rglob("*.py")):
            if wanted and path.stem not in wanted:
                continue
            info = zipfile.ZipInfo(path.relative_to(ROOT / "src").as_posix())
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, path.read_bytes().replace(b"\r\n", b"\n"))
    print(f"{name}: {out.stat().st_size} bytes")


if __name__ == "__main__":
    build("engine.zip")
    build("bot.zip", BOT)
