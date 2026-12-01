// Runs the Python engine off the main thread.
import { loadPyodide } from "./vendor/pyodide/pyodide.mjs";

try {
  const t0 = performance.now();
  const py = await loadPyodide({ indexURL: new URL("./vendor/pyodide/", import.meta.url).href });
  const t1 = performance.now();
  const res = await fetch(new URL("./engine.zip", import.meta.url));
  if (!res.ok) throw new Error(`engine.zip: HTTP ${res.status}`);
  py.unpackArchive(await res.arrayBuffer(), "zip", { extractDir: "/home/pyodide/engine" });
  const out = py.runPython(`
import sys, json, time
sys.path.insert(0, "/home/pyodide/engine")
from faultfield import __version__
from faultfield.board import Config
from faultfield.game import Game
from faultfield.selfcheck import EXPECTED, fingerprint

game = Game(Config(9, 9, 10, "PUMP-7", (4, 4)))
big = Game(Config(100, 100, 0, "EMPTY"))
t = time.perf_counter()
big.inspect((50, 50))
json.dumps({"python": sys.version.split()[0], "engine": __version__, "readings": game.view(),
            "sameBoards": fingerprint() == EXPECTED, "bigStatus": big.status,
            "bigOpened": len(big.opened), "bigMs": round((time.perf_counter() - t) * 1000)})
`);
  postMessage({ ok: true, ...JSON.parse(out), pyodideMs: t1 - t0, engineMs: performance.now() - t1 });
} catch (err) {
  postMessage({ ok: false, error: String(err) });
}
