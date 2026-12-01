// Small helpers: text, elements, the station grid, charts, storage.

let words = {};

export async function loadText(lang = "en") {
  words = await (await fetch(new URL(`./text/${lang}.json`, import.meta.url))).json();
}

// Look up "a.b.c" in the language file and fill in {name} parts.
export function t(key, values = {}) {
  const found = key.split(".").reduce((o, k) => o?.[k], words);
  if (found === undefined) return `[${key}]`;
  if (typeof found !== "string") return found;
  return found.replace(/\{(\w+)\}/g, (_, k) => values[k] ?? "");
}

// h("button", {class: "x", onclick: f}, "text", child). Text is never parsed as HTML.
export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined) continue;
    if (k.startsWith("aria-")) el.setAttribute(k, String(v));
    else if (v === false) continue;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "value") el.value = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

export const paragraphs = (key) => [].concat(t(key)).map((p) => h("p", {}, p));
export const cellName = ([r, c]) => `R${r + 1}C${c + 1}`;
export const cellNames = (cells) => cells.map(cellName).join(", ");
export const percent = (x) => {
  const p = x * 100;
  return `${Number.isInteger(p) ? p : p.toFixed(1)}%`;
};

export function say(message) {
  const live = document.getElementById("live");
  live.textContent = "";
  setTimeout(() => (live.textContent = message), 30);
}

export function store(key, value) {
  try {
    if (value === undefined) return JSON.parse(localStorage.getItem("ff1:" + key));
    localStorage.setItem("ff1:" + key, JSON.stringify(value));
  } catch {
    // Private window or storage full: the page still works, progress isn't kept.
  }
  return null;
}

export function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  h("a", { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/* The station grid.
   view: rows of number | "flag" | null | any other text to show.
   options: onInspect(cell), onFlag(cell), marks: Map "r,c" -> class, faults: cells to reveal, label */
export class Grid {
  constructor(options = {}) {
    this.options = options;
    this.mode = "inspect";
    this.focus = [0, 0];
    this.board = h("div", { class: "board", role: "grid", "aria-label": options.label ?? t("grid.label") });
    this.el = h("div", { class: "board-scroll" }, this.board);
    this.cells = [];
    this.board.addEventListener("keydown", (e) => this.onKey(e));
  }

  setMode(mode) {
    this.mode = mode;
  }

  draw(view, { faults = null, marks = new Map() } = {}) {
    const rows = view.length;
    const cols = view[0].length;
    if (this.cells.length !== rows || this.cells[0]?.length !== cols) this.build(rows, cols);
    const faulty = new Set((faults ?? []).map(String));
    view.forEach((row, r) =>
      row.forEach((value, c) => {
        const el = this.cells[r][c];
        const key = `${r},${c}`;
        let cls = "hidden";
        let text = "";
        let name = t("grid.hidden");
        if (typeof value === "number") {
          cls = `open n${value}`;
          text = String(value);
          name = t("grid.reads", { n: value });
        } else if (value === "flag") {
          cls = "hidden flagged";
          text = "⚑";
          name = t("grid.flagged");
        } else if (value !== null) {
          cls = "open sensor";
          text = value;
          name = t("grid.reads", { n: value });
        }
        if (faulty.has(key)) {
          cls += " fault";
          text = value === "flag" ? "⚑✖" : "✖";
          name = t("grid.fault");
        }
        const mark = marks.get(key);
        if (mark) {
          cls += ` mark-${mark}`;
          name += `, ${t(`grid.mark.${mark}`)}`;
          if (!text && mark === "target") text = "?";
          if (!text && mark === "safe") text = "○";
          if (!text && mark === "faulty") text = "✖";
        }
        el.className = `cell ${cls}`;
        el.textContent = text;
        el.setAttribute("aria-label", `${cellName([r, c])}: ${name}`);
      }),
    );
  }

  build(rows, cols) {
    this.cells = [];
    this.focus = [Math.min(this.focus[0], rows - 1), Math.min(this.focus[1], cols - 1)];
    this.board.style.setProperty("--cols", cols);
    const head = h("div", { class: "board-row", role: "row" }, h("span", { class: "axis", role: "columnheader" }));
    for (let c = 0; c < cols; c++) head.append(h("span", { class: "axis", role: "columnheader" }, String(c + 1)));
    const lines = [head];
    for (let r = 0; r < rows; r++) {
      const line = h("div", { class: "board-row", role: "row" }, h("span", { class: "axis", role: "rowheader" }, String(r + 1)));
      this.cells.push([]);
      for (let c = 0; c < cols; c++) {
        const cell = h("button", { type: "button", role: "gridcell", tabindex: r === this.focus[0] && c === this.focus[1] ? "0" : "-1" });
        this.listen(cell, [r, c]);
        this.cells[r].push(cell);
        line.append(cell);
      }
      lines.push(line);
    }
    this.board.replaceChildren(...lines);
  }

  listen(el, cell) {
    let timer = null;
    let held = false;
    const stop = () => clearTimeout(timer);
    el.addEventListener("pointerdown", (e) => {
      held = false;
      if (e.pointerType === "mouse") return;
      timer = setTimeout(() => {
        held = true;
        this.options.onFlag?.(cell);
        navigator.vibrate?.(20);
      }, 450);
    });
    for (const name of ["pointerup", "pointercancel", "pointerleave"]) el.addEventListener(name, stop);
    el.addEventListener("contextmenu", (e) => {
      e.preventDefault();
      stop();
      if (!held) this.options.onFlag?.(cell);
      held = false;
    });
    el.addEventListener("focus", () => this.moveFocus(cell, false));
    el.addEventListener("click", () => {
      if (held) return void (held = false);
      (this.mode === "flag" ? this.options.onFlag : this.options.onInspect)?.(cell);
    });
  }

  moveFocus([r, c], act = true) {
    const next = this.cells[r]?.[c];
    if (!next) return;
    this.cells[this.focus[0]][this.focus[1]].tabIndex = -1;
    this.focus = [r, c];
    next.tabIndex = 0;
    if (act) next.focus();
  }

  onKey(e) {
    const [r, c] = this.focus;
    const move = { ArrowUp: [r - 1, c], ArrowDown: [r + 1, c], ArrowLeft: [r, c - 1], ArrowRight: [r, c + 1], Home: [r, 0], End: [r, this.cells[0].length - 1] }[e.key];
    if (move) {
      e.preventDefault();
      this.moveFocus(move);
    } else if (e.key === "f" || e.key === "F") {
      e.preventDefault();
      this.options.onFlag?.(this.focus);
    }
  }
}

// Inspect / Flag switch for touch screens.
export function modeSwitch(grid) {
  const buttons = ["inspect", "flag"].map((mode) =>
    h("button", { type: "button", "aria-pressed": mode === "inspect", onclick: () => {
      grid.setMode(mode);
      buttons.forEach((b, i) => b.setAttribute("aria-pressed", ["inspect", "flag"][i] === mode));
    } }, t(`grid.mode.${mode}`)),
  );
  return h("div", { class: "segmented", role: "group", "aria-label": t("grid.mode.label") }, buttons);
}

/* How well percentages match what happened. Single series, so the title names it. */
export function calibrationChart(bands) {
  if (!bands.length) return h("p", {}, t("chart.none"));
  const NS = "http://www.w3.org/2000/svg";
  const s = (tag, attrs, text) => {
    const el = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
    if (text !== undefined) el.textContent = text;
    return el;
  };
  const x = (v) => 48 + v * 2.6;
  const y = (v) => 280 - v * 2.6;
  const svg = s("svg", { viewBox: "0 0 330 325", class: "chart", role: "img", "aria-label": t("chart.title") });
  for (const v of [0, 25, 50, 75, 100]) {
    svg.append(s("line", { x1: x(0), x2: x(100), y1: y(v), y2: y(v), class: "grid-line" }));
    svg.append(s("text", { x: x(0) - 6, y: y(v) + 4, "text-anchor": "end" }, `${v}%`));
    svg.append(s("text", { x: x(v), y: y(0) + 16, "text-anchor": "middle" }, `${v}%`));
  }
  svg.append(s("line", { x1: x(0), y1: y(0), x2: x(100), y2: y(100), class: "ideal" }));
  svg.append(s("text", { x: x(50), y: 318, "text-anchor": "middle" }, t("chart.x")));
  svg.append(s("text", { x: 12, y: y(50), "text-anchor": "middle", transform: `rotate(-90 12 ${y(50)})` }, t("chart.y")));
  for (const b of bands) {
    const tip = t("chart.point", { said: b.said.toFixed(0), happened: b.happened.toFixed(0), count: b.count });
    const g = s("g", { tabindex: 0, role: "img", "aria-label": tip, class: "point" });
    g.append(s("title", {}, tip), s("circle", { cx: x(b.said), cy: y(b.happened), r: 14, class: "hit" }), s("circle", { cx: x(b.said), cy: y(b.happened), r: 6, class: "dot" }));
    svg.append(g);
  }
  const table = h("table", { class: "data" },
    h("thead", {}, h("tr", {}, ["band", "count", "said", "happened"].map((k) => h("th", { scope: "col" }, t(`chart.col.${k}`))))),
    h("tbody", {}, bands.map((b) => h("tr", {}, h("td", {}, `${b.low}–${b.high}%`), h("td", {}, String(b.count)), h("td", {}, `${b.said.toFixed(0)}%`), h("td", {}, `${b.happened.toFixed(0)}%`)))));
  return h("figure", { class: "chart-box" }, h("figcaption", {}, t("chart.title")), svg, h("div", { class: "scroll" }, table), h("p", { class: "note" }, t("chart.help")));
}
