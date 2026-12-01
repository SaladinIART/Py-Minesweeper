// Logic, Prediction and Noisy sensor labs: one frame, three kinds of level.
import { hintMarks, hintText } from "./app.js";
import { engine } from "./engine.js";
import { Grid, calibrationChart, cellName, download, h, modeSwitch, paragraphs, percent, say, store, t } from "./ui.js";

export const ITEMS = ["1", "2", "3", "4", "5", "6", "7", "8", "class"];
const STAGES = ["why", "guided", "predict", ...ITEMS, "reflect"];

export function readCode(params) {
  const code = (params.get("class") ?? "PRACTICE").toUpperCase();
  return /^[\p{L}\p{N}_-]{1,24}$/u.test(code) ? code : "PRACTICE";
}

export const loadWork = (lab, code) => store(`${lab}:${code}`) ?? { items: {}, points: {} };

export function saveItem(lab, code, item, attempt, points) {
  const work = loadWork(lab, code);
  work.items[item] = attempt;
  work.points[item] = points;
  store(`${lab}:${code}`, work);
}

export function labFrame(lab, stage, code, stages, body) {
  const work = loadWork(lab, code);
  const link = (s) => h("li", {}, h("a", { href: `#/lab/${lab}/${s}?class=${encodeURIComponent(code)}`, "aria-current": s === stage ? "step" : null },
    /^\d$/.test(s) ? t("lab.level", { n: s }) : t(`lab.stage.${s}`), work.points[s] !== undefined ? ` ✓ ${work.points[s]}` : ""));
  return h("div", {}, h("h1", { tabindex: -1 }, t(`${lab}.title`)), h("p", { class: "note" }, t("lab.classNote", { code })),
    h("ol", { class: "stages", "aria-label": t("lab.stages") }, stages.map(link)), body);
}

export function nextLink(lab, stage, code, stages) {
  const next = stages[stages.indexOf(stage) + 1];
  return next ? h("p", {}, h("a", { href: `#/lab/${lab}/${next}?class=${encodeURIComponent(code)}` }, t("lab.next"))) : null;
}

export function labPage(lab, stage, params) {
  const code = readCode(params);
  if (!STAGES.includes(stage)) stage = "why";
  const body = h("section", {});
  if (stage === "why") body.append(...paragraphs(`${lab}.why`));
  else if (stage === "guided") body.append(guided(lab));
  else if (stage === "predict") body.append(commitQuestion(lab));
  else if (stage === "reflect") body.append(reflect(lab, code));
  else {
    body.append(h("h2", {}, stage === "class" ? t("lab.stage.class") : t("lab.level", { n: stage })), ...paragraphs(`${lab}.levels.${stage}`));
    const play = { logic: logicLevel, prediction: forecastLevel, noisy: forecastLevel }[lab];
    body.append(play(lab, code, stage));
  }
  body.append(nextLink(lab, stage, code, STAGES) ?? "");
  return labFrame(lab, stage, code, STAGES, body);
}

function readPicture(rows) {
  return rows.map((row) => [...row].map((ch) => (/\d/.test(ch) ? Number(ch) : ch === "s" ? "S" : ch === "F" ? "flag" : null)));
}

export function guided(lab) {
  const examples = t(`${lab}.guided`);
  return h("div", {}, examples.map((ex) => {
    const steps = h("ol", {});
    const button = h("button", { type: "button", onclick: () => {
      steps.append(h("li", {}, ex.steps[steps.children.length]));
      button.disabled = steps.children.length === ex.steps.length;
    } }, t("lab.showStep"));
    const parts = [h("h2", {}, ex.title), h("p", {}, ex.say)];
    if (ex.view) {
      const grid = new Grid({ label: ex.title });
      grid.draw(readPicture(ex.view));
      parts.push(grid.el);
    }
    if (ex.table) parts.push(h("div", { class: "scroll" }, h("table", { class: "data" },
      h("thead", {}, h("tr", {}, ex.table[0].map((x) => h("th", { scope: "col" }, x)))),
      h("tbody", {}, ex.table.slice(1).map((row) => h("tr", {}, row.map((x) => h("td", {}, x))))))));
    if (ex.code) parts.push(h("pre", {}, ex.code));
    return h("div", { class: "panel" }, parts, steps, button);
  }));
}

export function commitQuestion(lab) {
  const q = t(`${lab}.predict`);
  const out = h("div", { role: "status" });
  const input = h("input", { id: "guess", type: "number", min: 0, step: "any", inputmode: "decimal", required: true });
  const form = h("form", { class: "row", onsubmit: (e) => {
    e.preventDefault();
    input.disabled = true;
    form.querySelector("button").disabled = true;
    out.replaceChildren(h("p", {}, t("lab.youSaid", { said: input.value, answer: q.answer })), ...q.why.map((p) => h("p", {}, p)));
  } }, h("label", { for: "guess" }, q.label), input, h("button", { class: "primary" }, t("lab.commit")));
  const parts = [...q.ask.map((p) => h("p", {}, p))];
  if (q.view) {
    const grid = new Grid({ label: t("grid.label") });
    grid.draw(readPicture(q.view));
    parts.push(grid.el);
  }
  return h("div", {}, parts, form, out);
}

/* --- Logic --- */

function logicLevel(lab, code, item) {
  const status = h("p", { class: "status", role: "status" }, t("engine.loading"));
  const left = h("span");
  let state = null;
  let hints = 0;
  let tries = 1;
  let busy = false;
  let marks = new Map();
  const grid = new Grid({ onInspect: (c) => move("inspect", c), onFlag: (c) => move("flag", c) });
  const key = `${lab}:${code}:${item}:now`;

  async function run(task) {
    if (busy) return;
    busy = true;
    try {
      await task();
    } catch (err) {
      status.textContent = t("errors.general", { error: err.message });
    } finally {
      busy = false;
    }
  }

  function draw(message) {
    grid.draw(state.view, { faults: state.status === "lost" ? state.faults : null, marks });
    left.textContent = t("play.left", { n: state.faultsLeft });
    status.textContent = message;
    store(key, { save: state.save, hints, tries });
  }

  async function finish() {
    const attempt = { save: state.save, hints, tries };
    const mark = await engine.call("mark", lab, code, item, attempt);
    saveItem(lab, code, item, attempt, mark.points);
    const text = state.status === "won" ? t("logic.won", mark) : t("logic.lost");
    draw(text);
    say(text);
  }

  const move = (kind, cell) => run(async () => {
    if (state.status !== "playing") return;
    const proven = kind === "inspect" ? await engine.call("move_is_proven", state.save, cell) : true;
    state = await engine.call("game_move", state.save, kind, cell);
    marks = new Map();
    if (state.status !== "playing") return finish();
    draw(kind === "flag" || !state.changed ? "" : proven ? t("logic.proven") : t("logic.lucky"));
  });

  const restart = () => run(async () => {
    state = await engine.call("game_load", (await engine.call("show", lab, code, item)).save);
    tries += 1;
    marks = new Map();
    draw("");
  });

  const hint = () => run(async () => {
    if (state.status !== "playing") return;
    hints += 1;
    const step = await engine.call("hint", state.save);
    marks = hintMarks(step);
    draw(hintText(step));
  });

  run(async () => {
    const kept = store(key);
    const fresh = (await engine.call("show", lab, code, item)).save;
    const same = kept && ["rows", "cols", "faults", "seed"].every((k) => kept.save?.[k] === fresh[k]);
    state = await engine.call("game_load", same ? kept.save : fresh);
    if (same) ({ hints, tries } = kept);
    draw("");
    if (state.status !== "playing") await finish();
  });

  return h("div", {}, h("div", { class: "row" }, modeSwitch(grid), h("button", { type: "button", onclick: hint }, t("logic.hint")),
    h("button", { type: "button", onclick: restart }, t("logic.retry")), left), status, grid.el);
}

/* --- Prediction and Noisy sensor: commit a percentage for each target --- */

function forecastLevel(lab, code, item) {
  const status = h("p", { class: "status", role: "status" }, t("engine.loading"));
  const facts = h("p");
  const grid = new Grid({ onInspect: (c) => read(c) });
  const answers = h("div", { class: "answers" });
  const result = h("div");
  const submit = h("button", { type: "button", class: "primary", disabled: true, onclick: () => finish() }, t("lab.commit"));
  let shown = null;
  let repeats = [];
  let inputs = [];
  let done = false;
  let busy = false;

  function view(faults) {
    let cells;
    if (lab === "prediction") cells = shown.view;
    else {
      cells = Array.from({ length: shown.rows }, () => Array(shown.cols).fill(null));
      for (const [[r, c], values] of shown.readings) cells[r][c] = values.length > 3 ? `${values.slice(0, 2).join(" ")}…` : values.join(" ");
    }
    grid.draw(cells, { marks: new Map(shown.targets.map((c) => [String(c), "target"])), faults });
  }

  function describe() {
    facts.textContent = lab === "prediction"
      ? t("prediction.facts", { n: shown.faults })
      : t("noisy.facts", { n: shown.faults, noise: percent(shown.noise), stuck: percent(shown.stuck), left: shown.budget - repeats.length });
    if (lab === "noisy") log.replaceChildren(...shown.readings.map(([c, v]) => h("li", {}, `${cellName(c)}: ${v.join(", ")}`)));
  }
  const log = h("ul", {});

  async function read(cell) {
    if (lab !== "noisy" || done || busy || !shown.readings.some(([c]) => String(c) === String(cell))) return;
    if (repeats.length >= shown.budget) return void (status.textContent = t("noisy.noBudget"));
    busy = true;
    try {
      shown.readings = await engine.call("noisy_read", code, item, [...repeats, cell]);
      repeats = [...repeats, cell];
      const values = shown.readings.find(([c]) => String(c) === String(cell))[1];
      describe();
      view();
      status.textContent = t("noisy.readAgain", { cell: cellName(cell), value: values.at(-1) });
    } catch (err) {
      status.textContent = t("errors.general", { error: err.message });
    } finally {
      busy = false;
    }
  }

  async function finish(kept) {
    const attempt = kept ?? { answers: inputs.map((i) => Number(i.value)), ...(lab === "noisy" ? { repeats } : {}) };
    submit.disabled = true;
    try {
      const mark = await engine.call("mark", lab, code, item, attempt);
      done = true;
      inputs.forEach((i, n) => {
        i.value = attempt.answers[n];
        i.disabled = true;
        i.dispatchEvent(new Event("input"));
      });
      saveItem(lab, code, item, attempt, mark.points);
      view(shown.targets.filter((_, n) => mark.rows[n].fault));
      status.textContent = t("prediction.score", { points: mark.points, brier: mark.brier.toFixed(3) });
      const naive = lab === "prediction" ? await engine.call("prediction_naive", code, item) : null;
      const cols = ["cell", "you", "exact", ...(naive ? ["shortcut"] : []), "really"];
      result.replaceChildren(h("div", { class: "scroll" }, h("table", { class: "data" },
        h("thead", {}, h("tr", {}, cols.map((k) => h("th", { scope: "col" }, t(`prediction.col.${k}`))))),
        h("tbody", {}, mark.rows.map((row, n) => h("tr", {}, h("th", { scope: "row" }, cellName(shown.targets[n])), h("td", {}, `${row.answer}%`),
          h("td", {}, row.exact.d.length < 7 ? `${row.exact.n}/${row.exact.d} = ${percent(row.exact.value)}` : percent(row.exact.value)),
          naive ? h("td", {}, percent(naive[n])) : null,
          h("td", {}, row.fault ? t("prediction.fault") : t("prediction.healthy"))))))));
      result.append(h("p", { class: "note" }, t("prediction.scoreHelp")));
    } catch (err) {
      submit.disabled = false;
      status.textContent = t("errors.general", { error: err.message });
    }
  }

  (async () => {
    try {
      shown = await engine.call("show", lab, code, item);
      const kept = loadWork(lab, code).items[item];
      if (kept?.repeats?.length) {
        shown.readings = await engine.call("noisy_read", code, item, kept.repeats);
        repeats = kept.repeats;
      }
      describe();
      view();
      inputs = shown.targets.map((c, n) => {
        const range = h("input", { type: "range", id: `a${n}`, min: 0, max: 100, step: 1, value: 50 });
        const number = h("output", { for: `a${n}` }, "50%");
        range.addEventListener("input", () => (number.textContent = `${range.value}%`));
        answers.append(h("div", { class: "answer" }, h("label", { for: `a${n}` }, cellName(c)), range, number));
        return range;
      });
      status.textContent = "";
      submit.disabled = false;
      if (kept) await finish(kept);
    } catch (err) {
      status.textContent = t("errors.general", { error: err.message });
    }
  })();

  return h("div", {}, facts, grid.el, lab === "noisy" ? h("details", { open: true }, h("summary", {}, t("noisy.log")), log) : null,
    h("h2", {}, t("prediction.ask")), answers, h("div", { class: "row" }, submit), status, result);
}

/* --- Reflect: calibration, result file --- */

export function reflect(lab, code) {
  const work = loadWork(lab, code);
  const name = h("input", { id: "student", maxlength: 60, autocomplete: "name", required: true });
  const status = h("p", { role: "status" });
  const chart = h("div");
  if (lab === "prediction" || lab === "noisy") {
    (async () => {
      const pairs = [];
      for (const [item, attempt] of Object.entries(work.items)) {
        const mark = await engine.call("mark", lab, code, item, attempt);
        pairs.push(...mark.rows.map((r) => [r.answer, r.fault]));
      }
      chart.append(calibrationChart(await engine.call("calibration", pairs)));
    })().catch((err) => (status.textContent = t("errors.general", { error: err.message })));
  }
  const form = h("form", { class: "row", onsubmit: async (e) => {
    e.preventDefault();
    try {
      const data = await engine.call("build", lab, code, name.value, work.items);
      const safe = data.student.replace(/[^\p{L}\p{N}]+/gu, "-").slice(0, 30);
      download(`faultfield-${lab}-${code}-${safe}.json`, JSON.stringify(data, null, 1), "application/json");
      status.textContent = t("reflect.saved");
    } catch (err) {
      status.textContent = t("errors.general", { error: err.message });
    }
  } }, h("label", { for: "student" }, t("reflect.name")), name, h("button", { class: "primary" }, t("reflect.save")));
  return h("div", {}, h("ul", {}, t(`${lab}.reflect`).map((q) => h("li", {}, q))),
    h("p", {}, t("reflect.done", { n: Object.keys(work.items).length, all: ITEMS.length })), chart, h("h2", {}, t("reflect.file")), ...paragraphs("reflect.privacy"), form, status);
}
