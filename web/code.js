// Algorithms lab and Bug museum: student Python in a worker that can be stopped.
import { engine, sandbox } from "./engine.js";
import { ITEMS, commitQuestion, guided, labFrame, loadWork, nextLink, readCode, reflect, saveItem } from "./labs.js";
import { h, paragraphs, say, store, t } from "./ui.js";

const LIMIT = { run: 8000, move: 3000, match: 90_000 };
const STAGES = ["why", "guided", "predict", ...ITEMS, "reflect"];
const SOURCE = "https://github.com/SaladinIART/Py-Minesweeper/blob/2020bba/";

let infoCache = null;
const info = async () => (infoCache ??= await sandbox.call("info"));

function editor(value) {
  const area = h("textarea", { class: "code", id: "code", spellcheck: "false", autocapitalize: "off", autocomplete: "off", "aria-describedby": "code-help" });
  area.value = value;
  let leave = false;
  area.addEventListener("keydown", (e) => {
    if (e.key === "Escape") leave = true;
    else if (e.key === "Tab" && !e.shiftKey && !leave) {
      e.preventDefault();
      area.setRangeText("    ", area.selectionStart, area.selectionEnd, "end");
    } else if (e.key !== "Tab" && e.key !== "Shift") leave = false;
  });
  return area;
}

const editorBox = (area) => [h("label", { for: "code" }, t("code.label")), area, h("p", { class: "note", id: "code-help" }, t("code.help"))];

function showTests(out, data, label = (x) => x) {
  out.replaceChildren(
    h("p", { class: data.passed ? "good" : "bad" }, data.passed ? t("code.passed") : t("code.failed", { ok: data.tests.filter((x) => x.ok).length, all: data.tests.length })),
    h("ul", { class: "tests" }, data.tests.map((x) => h("li", {}, `${x.ok ? "✓" : "✖"} ${label(x.name)}${x.note ? ` — ${x.note}` : ""}`))),
    data.printed ? h("pre", {}, data.printed) : "");
  say(data.passed ? t("code.passed") : t("code.failed", { ok: data.tests.filter((x) => x.ok).length, all: data.tests.length }));
}

const problem = (err) => (err.message === "timeout" ? t("code.timeout") : t("errors.general", { error: err.message }));

export function codeLabPage(stage, params) {
  const lab = "algorithms";
  const code = readCode(params);
  if (!STAGES.includes(stage)) stage = "why";
  const body = h("section", {});
  if (stage === "why") body.append(...paragraphs(`${lab}.why`));
  else if (stage === "guided") body.append(guided(lab));
  else if (stage === "predict") body.append(commitQuestion(lab));
  else if (stage === "reflect") body.append(reflect(lab, code));
  else {
    body.append(h("h2", {}, stage === "class" ? t("lab.stage.class") : t("lab.level", { n: stage })), ...paragraphs(`${lab}.levels.${stage}`));
    body.append(stage === "class" ? botMatch(code) : taskLevel(code, stage));
  }
  body.append(nextLink(lab, stage, code, STAGES) ?? "");
  return labFrame(lab, stage, code, STAGES, body);
}

function taskLevel(code, item) {
  const draft = `draft:${item}`;
  const area = editor("");
  const out = h("div", { role: "status" }, t("engine.loading"));
  const run = h("button", { type: "button", class: "primary", disabled: true, onclick: async () => {
    run.disabled = true;
    out.textContent = t("code.running");
    try {
      const data = await sandbox.callWithin(LIMIT.run, "task", item, area.value);
      showTests(out, data);
      const attempt = { code: area.value, passed: data.passed };
      const mark = await engine.call("mark", "algorithms", code, item, attempt);
      saveItem("algorithms", code, item, attempt, mark.points);
    } catch (err) {
      out.textContent = problem(err);
    }
    run.disabled = false;
  } }, t("code.run"));
  const reset = h("button", { type: "button", onclick: async () => {
    area.value = (await info()).tasks[item];
    store(draft, area.value);
  } }, t("code.reset"));
  area.addEventListener("input", () => store(draft, area.value));
  info().then((data) => {
    area.value = store(draft) ?? loadWork("algorithms", code).items[item]?.code ?? data.tasks[item];
    out.textContent = "";
    run.disabled = false;
  }, (err) => (out.textContent = problem(err)));
  return h("div", {}, editorBox(area), h("div", { class: "row" }, run, reset), out);
}

function botMatch(code) {
  const area = editor("");
  const out = h("div", { role: "status" }, t("engine.loading"));
  const progress = h("progress", { max: 30, value: 0, "aria-label": t("code.progress") });
  area.addEventListener("input", () => store("draft:class", area.value));
  const run = h("button", { type: "button", class: "primary", disabled: true, onclick: async () => {
    run.disabled = true;
    out.textContent = t("code.running");
    let wins = 0;
    let illegal = 0;
    const games = 30;
    const end = Date.now() + LIMIT.match;
    try {
      await sandbox.callWithin(LIMIT.run, "load", area.value);
      for (let n = 0; n < games; n++) {
        progress.value = n;
        let state = await engine.call("bot_open", code, n);
        while (state.status === "playing") {
          if (Date.now() > end) {
            sandbox.stop();
            throw new Error("timeout");
          }
          const cell = await sandbox.callWithin(LIMIT.move, "move", state.view, state.faults);
          state = await engine.call("bot_step", cell);
          if (!state.legal) {
            illegal += 1;
            break;
          }
        }
        if (state.status === "won") wins += 1;
      }
      progress.value = games;
      const attempt = { code: area.value, wins, games };
      const mark = await engine.call("mark", "algorithms", code, "class", attempt);
      saveItem("algorithms", code, "class", attempt, mark.points);
      const rows = [[t("code.you"), wins]];
      for (const name of ["random", "rule", "probability"]) rows.push([t(`code.bots.${name}`), (await engine.call("bot_baseline", code, name)).wins]);
      out.replaceChildren(h("table", { class: "data" }, h("thead", {}, h("tr", {}, h("th", { scope: "col" }, t("code.bot")), h("th", { scope: "col" }, t("code.wins", { games })))),
        h("tbody", {}, rows.map(([a, b]) => h("tr", {}, h("th", { scope: "row" }, a), h("td", {}, String(b)))))), illegal ? h("p", { class: "bad" }, t("code.illegal", { n: illegal })) : "");
      say(t("code.matchDone", { wins, games }));
    } catch (err) {
      out.textContent = problem(err);
    }
    run.disabled = false;
  } }, t("code.match"));
  info().then((data) => {
    area.value = store("draft:class") ?? store("draft:8") ?? data.tasks["8"];
    out.textContent = "";
    run.disabled = false;
  }, (err) => (out.textContent = problem(err)));
  return h("div", {}, editorBox(area), h("div", { class: "row" }, run, progress), out);
}

export function museumPage(name) {
  const names = Object.keys(t("museum.exhibits"));
  const body = h("section", {});
  if (!names.includes(name)) {
    const done = store("museum") ?? [];
    body.append(...paragraphs("museum.intro"), h("div", { class: "lab-list" }, names.map((n) =>
      h("a", { class: "lab-card", href: `#/museum/${n}` }, h("h2", {}, t(`museum.exhibits.${n}.title`)), h("p", {}, t(`museum.exhibits.${n}.symptom`)), done.includes(n) ? h("p", { class: "good" }, t("museum.fixed")) : null))));
    return h("div", {}, h("h1", { tabindex: -1 }, t("museum.title")), body);
  }
  const area = editor("");
  const out = h("div", { role: "status" }, t("engine.loading"));
  const source = h("p", { class: "note" });
  const run = h("button", { type: "button", class: "primary", disabled: true, onclick: async () => {
    run.disabled = true;
    out.textContent = t("code.running");
    try {
      const data = await sandbox.callWithin(LIMIT.run, "exhibit", name, area.value);
      showTests(out, data, (x) => t(`museum.exhibits.${name}.tests`)[x] ?? (x === "error" ? t("museum.error") : x));
      if (data.passed) {
        store("museum", [...new Set([...(store("museum") ?? []), name])]);
        out.append(h("h2", {}, t("museum.lesson")), h("p", {}, t(`museum.exhibits.${name}.lesson`)));
      }
    } catch (err) {
      out.textContent = problem(err);
    }
    run.disabled = false;
  } }, t("code.run"));
  const reset = h("button", { type: "button", onclick: async () => (area.value = (await info()).exhibits[name].code) }, t("code.reset"));
  const hint = h("details", {}, h("summary", {}, t("museum.hint")), h("p", {}, t(`museum.exhibits.${name}.hint`)));
  area.addEventListener("input", () => store(`museum:${name}`, area.value));
  info().then(({ exhibits }) => {
    const { code, legacy } = exhibits[name];
    area.value = store(`museum:${name}`) ?? code;
    source.append(t("museum.source"), " ", h("a", { href: `${SOURCE}${legacy[0]}#L${legacy[2]}`, rel: "noopener", target: "_blank" }, t("museum.sourceLink", { file: legacy[0], line: legacy[2] })));
    out.textContent = "";
    run.disabled = false;
  }, (err) => (out.textContent = problem(err)));
  return h("div", {}, h("h1", { tabindex: -1 }, t(`museum.exhibits.${name}.title`)), h("p", {}, h("a", { href: "#/museum" }, t("museum.back"))),
    h("p", {}, t(`museum.exhibits.${name}.symptom`)), h("p", {}, t(`museum.exhibits.${name}.task`)), source, editorBox(area), h("div", { class: "row" }, run, reset), hint, out);
}
