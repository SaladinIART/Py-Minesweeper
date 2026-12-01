"""Local dev server: correct file types, gzip, and an optional slow link shared by all requests.

python tools/serve.py [--port 8780] [--mbps 5] [--no-gzip] [--dir web]
"""

import argparse
import gzip
import threading
import time
from functools import lru_cache
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).parents[1]
WEB = (ROOT / "web").resolve()
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".wasm": "application/wasm",
    ".zip": "application/zip",
}
OPTIONS = argparse.Namespace(mbps=0.0, gzip=True)
link = threading.Lock()


@lru_cache
def packed(path, mtime):
    return gzip.compress(Path(path).read_bytes(), 6)


def send_slowly(out, body):
    """Share one link between all requests by holding a lock per chunk."""
    step = 16384
    for i in range(0, len(body), step):
        chunk = body[i : i + step]
        with link:
            time.sleep(len(chunk) * 8 / (OPTIONS.mbps * 1e6))
        out.write(chunk)


class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        path = Path(self.translate_path(self.path)).resolve()
        if path.is_dir():
            path = path / "index.html"
        if not path.is_file() or WEB not in path.parents:
            return self.send_error(404)
        zipped = OPTIONS.gzip and path.suffix != ".zip"
        body = packed(str(path), path.stat().st_mtime) if zipped else path.read_bytes()
        self.send_response(200)
        self.send_header(
            "Content-Type", TYPES.get(path.suffix, "application/octet-stream")
        )
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if zipped:
            self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        if OPTIONS.mbps:
            send_slowly(self.wfile, body)
        else:
            self.wfile.write(body)

    def do_HEAD(self):
        self.send_error(405)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8780)
    ap.add_argument("--mbps", type=float, default=0)
    ap.add_argument("--no-gzip", action="store_true")
    ap.add_argument("--dir", default="web")
    a = ap.parse_args()
    WEB = (ROOT / a.dir).resolve()
    OPTIONS.mbps, OPTIONS.gzip = a.mbps, not a.no_gzip
    server = ThreadingHTTPServer(
        ("127.0.0.1", a.port), lambda *x: Handler(*x, directory=str(WEB))
    )
    print(f"http://127.0.0.1:{a.port}", flush=True)
    server.serve_forever()
