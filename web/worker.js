// Runs the Python engine off the main thread. Messages: {id, op, args}.
import { loadPyodide } from "./vendor/pyodide/pyodide.mjs";

const ready = (async () => {
  const py = await loadPyodide({ indexURL: new URL("./vendor/pyodide/", import.meta.url).href });
  const res = await fetch(new URL("./engine.zip", import.meta.url));
  if (!res.ok) throw new Error(`engine.zip: HTTP ${res.status}`);
  py.unpackArchive(await res.arrayBuffer(), "zip", { extractDir: "/home/pyodide/engine" });
  py.runPython('import sys; sys.path.insert(0, "/home/pyodide/engine")');
  return py.pyimport("faultfield.api").call;
})();

ready.then(
  () => postMessage({ ready: true }),
  (err) => postMessage({ ready: false, error: String(err) }),
);

onmessage = async ({ data: { id, op, args } }) => {
  try {
    const call = await ready;
    postMessage({ id, ...JSON.parse(call(op, JSON.stringify(args))) });
  } catch (err) {
    postMessage({ id, ok: false, error: String(err) });
  }
};
