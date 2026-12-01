// Teacher page: class links, result files, class table, CSV. Nothing is uploaded.
import { engine } from "./engine.js";
import { ITEMS } from "./labs.js";
import { calibrationChart, download, h, paragraphs, t } from "./ui.js";

export function teacherPage() {
  return h("div", {}, h("h1", { tabindex: -1 }, t("teacher.title")), ...paragraphs("teacher.intro"), linkMaker(), resultReader(), pack());
}

function linkMaker() {
  const lab = h("select", { id: "link-lab" }, ["logic", "prediction", "noisy", "algorithms"].map((k) => h("option", { value: k }, t(`nav.${k}`))));
  const code = h("input", { id: "link-code", maxlength: 24, value: "DKM3A", autocomplete: "off" });
  const out = h("div", { role: "status" });
  const make = async (e) => {
    e?.preventDefault();
    try {
      const clean = await engine.call("class_code", code.value);
      const url = `${location.origin}${location.pathname}#/lab/${lab.value}/why?class=${encodeURIComponent(clean)}`;
      const box = h("input", { id: "link-out", readonly: true, value: url, "aria-label": t("teacher.link"), size: 60 });
      out.replaceChildren(h("div", { class: "row" }, box, h("button", { type: "button", onclick: async (ev) => {
        try {
          await navigator.clipboard.writeText(url);
          ev.target.textContent = t("teacher.copied");
        } catch {
          box.select();
        }
      } }, t("teacher.copy"))));
    } catch (err) {
      out.textContent = t("teacher.badCode");
    }
  };
  return h("section", { class: "panel" }, h("h2", {}, t("teacher.linkTitle")), h("p", {}, t("teacher.linkHelp")),
    h("form", { class: "row", onsubmit: make }, h("label", { for: "link-lab" }, t("teacher.lab")), lab, h("label", { for: "link-code" }, t("teacher.code")), code, h("button", { class: "primary" }, t("teacher.make"))), out);
}

function resultReader() {
  const out = h("div", { role: "status" });
  const input = h("input", { id: "files", type: "file", multiple: true, accept: ".json,application/json", onchange: async () => {
    out.textContent = t("teacher.reading");
    try {
      const files = [...input.files].slice(0, 300);
      const texts = await Promise.all(files.map((f) => (f.size > 400_000 ? "" : f.text())));
      const data = await engine.call("results_check", texts);
      data.files.forEach((f, n) => (f.file = files[n].name));
      out.replaceChildren(table(data.files), mistakes(data.files), calibrationChart(data.calibration),
        h("button", { type: "button", class: "primary", onclick: () => download("faultfield-results.csv", "﻿" + data.csv, "text/csv") }, t("teacher.csv")));
    } catch (err) {
      out.textContent = t("errors.general", { error: err.message });
    }
  } });
  return h("section", { class: "panel" }, h("h2", {}, t("teacher.resultsTitle")), ...paragraphs("teacher.resultsHelp"), h("div", { class: "row" }, h("label", { for: "files" }, t("teacher.files")), input), out);
}

function problemText(p) {
  if (p.startsWith("level-")) return t("teacher.problem.level", { n: p.slice(6) });
  return t(`teacher.problem.${p}`);
}

function table(files) {
  const heads = [t("teacher.col.student"), t("teacher.col.lab"), t("teacher.col.code"), t("teacher.col.total"), ...ITEMS.map((i) => (i === "class" ? t("lab.stage.class") : i)), t("teacher.col.check")];
  return h("div", { class: "scroll" }, h("table", { class: "data" }, h("thead", {}, h("tr", {}, heads.map((x) => h("th", { scope: "col" }, x)))),
    h("tbody", {}, files.map((f) => h("tr", {}, h("th", { scope: "row" }, f.student || f.file), h("td", {}, f.lab), h("td", {}, f.classCode), h("td", {}, String(f.total ?? "")),
      ITEMS.map((i) => h("td", {}, String(f.marks[i]?.points ?? "–"))),
      h("td", { class: f.problems.length ? "bad" : "good" }, f.problems.length ? `✖ ${f.problems.map(problemText).join(" ")}` : f.unchecked ? t("teacher.unchecked") : `✓ ${t("teacher.fine")}`))))));
}

// Levels where the class scored lowest, so the teacher knows what to go over again.
function mistakes(files) {
  const groups = new Map();
  for (const f of files) for (const [item, m] of Object.entries(f.marks)) {
    const key = `${f.lab} ${item}`;
    groups.set(key, [...(groups.get(key) ?? []), m.points]);
  }
  const rows = [...groups].map(([key, p]) => [key, p.reduce((a, b) => a + b, 0) / p.length, p.length]).sort((a, b) => a[1] - b[1]).slice(0, 5);
  if (!rows.length) return "";
  return h("div", {}, h("h2", {}, t("teacher.hardest")), h("ul", {}, rows.map(([key, mean, n]) => h("li", {}, t("teacher.hardRow", { level: key, mean: mean.toFixed(0), n })))));
}

function pack() {
  return h("section", { class: "panel" }, h("h2", {}, t("teacher.packTitle")), h("p", {}, t("teacher.packHelp")),
    h("ul", {}, ["logic", "prediction", "noisy", "algorithms"].map((lab) => h("li", {}, `${t(`nav.${lab}`)}: `,
      ["plan", "worksheet", "key"].flatMap((kind, n) => [n ? ", " : "", h("a", { href: `teach/${lab}-${kind}.html` }, t(`teacher.${kind}`))])))));
}
