// Runs student code. It only has bot.zip: no boards, seeds or marking.
// The page stops this worker if it takes too long.
import { loadPyodide } from "./vendor/pyodide/pyodide.mjs";

const ready = (async () => {
  const py = await loadPyodide({ indexURL: new URL("./vendor/pyodide/", import.meta.url).href });
  const res = await fetch(new URL("./bot.zip", import.meta.url));
  if (!res.ok) throw new Error(`bot.zip: HTTP ${res.status}`);
  py.unpackArchive(await res.arrayBuffer(), "zip", { extractDir: "/home/pyodide/engine" });
  py.runPython(`
import sys, json
sys.path.insert(0, "/home/pyodide/engine")
from faultfield import museum, tasks

def student_call(op, args):
    args = json.loads(args)
    try:
        if op == "task":
            data = tasks.run_task(*args)
        elif op == "exhibit":
            data = museum.run_exhibit(*args)
        elif op == "load":
            data = tasks.load_bot(*args)
        else:
            data = tasks.ask_bot(*args)
        return json.dumps({"ok": True, "data": data})
    except BaseException as err:
        return json.dumps({"ok": False, "error": tasks.explain(err)[:500]})

def task_info():
    return json.dumps({"tasks": {k: v["starter"] for k, v in tasks.TASKS.items()},
                       "exhibits": {k: {"code": v["buggy"], "legacy": v["legacy"]} for k, v in museum.EXHIBITS.items()}})
`);
  return { call: py.globals.get("student_call"), info: py.globals.get("task_info") };
})();

ready.then(
  () => postMessage({ ready: true }),
  (err) => postMessage({ ready: false, error: String(err) }),
);

onmessage = async ({ data: { id, op, args } }) => {
  try {
    const { call, info } = await ready;
    if (op === "info") postMessage({ id, ok: true, data: JSON.parse(info()) });
    else postMessage({ id, ...JSON.parse(call(op, JSON.stringify(args))) });
  } catch (err) {
    postMessage({ id, ok: false, error: String(err) });
  }
};
