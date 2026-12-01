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
import sys, json
sys.path.insert(0, "/home/pyodide/engine")
from faultfield import __version__
from faultfield.spike import neighbour_counts
json.dumps({"python": sys.version.split()[0], "engine": __version__,
            "readings": neighbour_counts([[1,0,0],[0,0,0],[0,0,1]])})
`);
  postMessage({ ok: true, ...JSON.parse(out), pyodideMs: t1 - t0, engineMs: performance.now() - t1 });
} catch (err) {
  postMessage({ ok: false, error: String(err) });
}
