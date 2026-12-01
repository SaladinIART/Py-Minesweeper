// Shell: routes, navigation, home page, free play.
import { engine } from "./engine.js";
import { codeLabPage, museumPage } from "./code.js";
import { labPage } from "./labs.js";
import { teacherPage } from "./teacher.js";
import { Grid, cellNames, h, loadText, modeSwitch, paragraphs, say, store, t } from "./ui.js";

const main = document.getElementById("main");
let cleanup = null; // what the current page must stop when we leave it

function route() {
  const [path, query = ""] = location.hash.replace(/^#\/?/, "").split("?");
  const params = new URLSearchParams(query);
  const parts = path.split("/").filter(Boolean);
  cleanup?.();
  cleanup = null;
  const [page, a, b] = parts;
  let content;
  if (page === "play") content = playPage();
  else if (page === "lab" && ["logic", "prediction", "noisy"].includes(a)) content = labPage(a, b, params);
  else if (page === "lab" && a === "algorithms") content = codeLabPage(b, params);
  else if (page === "museum") content = museumPage(a);
  else if (page === "teacher") content = teacherPage();
  else if (page === "glossary") content = glossaryPage();
  else content = homePage();
  main.replaceChildren(content);
  document.title = `${main.querySelector("h1")?.textContent ?? ""} · FaultField`;
  for (const link of document.querySelectorAll("nav a")) {
    const here = link.getAttribute("href").split("?")[0] === `#/${parts.slice(0, page === "lab" ? 2 : 1).join("/")}`;
    here ? link.setAttribute("aria-current", "page") : link.removeAttribute("aria-current");
  }
  if (route.started) {
    main.querySelector("h1")?.focus();
    scrollTo(0, 0);
  }
  route.started = true;
}

function homePage() {
  const card = (href, key) =>
    h("a", { class: "lab-card", href }, h("h2", {}, t(`home.${key}.name`)), h("p", {}, t(`home.${key}.text`)), h("p", { class: "note" }, t(`home.${key}.subject`)));
  const demo = new Grid({ label: t("home.demo") });
  demo.draw([[0, 1, null], [1, 2, 1], [null, 1, 0]], { marks: new Map([["0,2", "faulty"], ["2,0", "faulty"]]) });
  return h("div", {},
    h("section", { class: "intro" },
      h("div", {}, h("h1", { tabindex: -1 }, t("home.title")), paragraphs("home.intro")),
      h("div", { class: "intro-demo" }, demo.el, h("p", { class: "note" }, t("home.demoNote")))),
    h("div", { class: "lab-list" },
      card("#/lab/logic", "logic"), card("#/lab/prediction", "prediction"), card("#/lab/noisy", "noisy"),
      card("#/lab/algorithms", "algorithms"), card("#/museum", "museum"), card("#/play", "play")),
    h("p", {}, t("home.teacher"), " ", h("a", { href: "#/teacher" }, t("nav.teacher"))));
}

function glossaryPage() {
  const terms = t("glossary.terms");
  return h("div", {}, h("h1", { tabindex: -1 }, t("glossary.title")), h("p", { class: "warn" }, t("glossary.review")),
    h("div", { class: "scroll" }, h("table", { class: "data" },
      h("thead", {}, h("tr", {}, [t("glossary.en"), t("glossary.ms"), t("glossary.meaning")].map((x) => h("th", { scope: "col" }, x)))),
      h("tbody", {}, terms.map(([en, ms, meaning]) => h("tr", {}, h("th", { scope: "row" }, en), h("td", { lang: "ms" }, ms), h("td", {}, meaning)))))));
}

const SIZES = { beginner: [9, 9, 10], intermediate: [16, 16, 40], expert: [16, 30, 99] };

function playPage() {
  let state = null;
  let seconds = 0;
  let marks = new Map();
  let busy = false;
  let alive = true;
  // One clock for the page, stopped on leaving. (The original started another at every change.)
  const clock = setInterval(() => {
    if (state?.status === "playing") info.time.textContent = t("play.time", { s: ++seconds });
  }, 1000);
  cleanup = () => {
    alive = false;
    clearInterval(clock);
  };

  const info = { left: h("span"), time: h("span"), status: h("p", { class: "status", role: "status" }) };
  const grid = new Grid({ onInspect: (c) => move("inspect", c), onFlag: (c) => move("flag", c) });
  const size = h("select", { id: "size" }, Object.keys(SIZES).map((k) => h("option", { value: k }, t(`play.size.${k}`))));
  const seed = h("input", { id: "seed", maxlength: 24, autocomplete: "off" });

  async function run(task) {
    if (busy) return;
    busy = true;
    try {
      await task();
    } catch (err) {
      if (alive) info.status.textContent = t("errors.general", { error: err.message });
    } finally {
      busy = false;
    }
  }

  function draw() {
    if (!alive) return;
    grid.draw(state.view, { faults: state.status === "lost" ? state.faults : null, marks });
    info.left.textContent = t("play.left", { n: state.faultsLeft });
    info.time.textContent = t("play.time", { s: seconds });
    info.status.textContent = t(`play.status.${state.status}`);
    store("play", { save: state.save, seconds });
  }

  const fresh = () => run(async () => {
    const code = seed.value.trim() || Math.random().toString(36).slice(2, 8).toUpperCase();
    state = await engine.call("game_new", ...SIZES[size.value], code);
    seed.placeholder = code;
    seconds = 0;
    marks = new Map();
    draw();
  });

  const again = () => run(async () => {
    const s = state.save;
    state = await engine.call("game_new", s.rows, s.cols, s.faults, s.seed, s.start);
    seconds = 0;
    marks = new Map();
    draw();
  });

  const move = (kind, cell) => run(async () => {
    state = await engine.call("game_move", state.save, kind, cell);
    marks = new Map();
    draw();
    if (state.status === "won" || state.status === "lost") say(t(`play.status.${state.status}`));
  });

  const hint = () => run(async () => {
    const step = await engine.call("hint", state.save);
    marks = hintMarks(step);
    draw();
    info.status.textContent = hintText(step);
  });

  run(async () => {
    const kept = store("play");
    try {
      if (kept) state = await engine.call("game_load", kept.save);
      seconds = kept?.seconds ?? 0;
    } catch {
      state = null; // a save from an older version
    }
    state ??= await engine.call("game_new", ...SIZES.beginner, Math.random().toString(36).slice(2, 8).toUpperCase());
    const s = state.save;
    size.value = Object.keys(SIZES).find((k) => String(SIZES[k]) === String([s.rows, s.cols, s.faults])) ?? "beginner";
    draw();
  });

  return h("div", {}, h("h1", { tabindex: -1 }, t("play.title")), paragraphs("play.help"),
    h("div", { class: "row" }, h("label", { for: "size" }, t("play.sizeLabel")), size, h("label", { for: "seed" }, t("play.seed")), seed,
      h("button", { type: "button", class: "primary", onclick: fresh }, t("play.new")), h("button", { type: "button", onclick: again }, t("play.again"))),
    h("div", { class: "row" }, modeSwitch(grid), h("button", { type: "button", onclick: hint }, t("play.hint")), info.left, info.time),
    info.status, grid.el);
}

export function hintMarks(step) {
  const marks = new Map();
  if (!step) return marks;
  step.sensors.forEach((c) => marks.set(String(c), "used"));
  step.safe.forEach((c) => marks.set(String(c), "safe"));
  step.faulty.forEach((c) => marks.set(String(c), "faulty"));
  return marks;
}

export function hintText(step) {
  if (!step) return t("hint.none");
  const parts = [t(`hint.${step.rule}`, { sensors: step.sensors.length > 8 ? t("hint.many", { n: step.sensors.length }) : cellNames(step.sensors) })];
  if (step.usesTotal && step.rule === "cases") parts.push(t("hint.total_used"));
  if (step.safe.length) parts.push(t("hint.safe", { cells: cellNames(step.safe) }));
  if (step.faulty.length) parts.push(t("hint.faulty", { cells: cellNames(step.faulty) }));
  return parts.join(" ");
}

async function start() {
  await loadText();
  document.documentElement.lang = t("lang");
  document.querySelector(".skip").textContent = t("nav.skip");
  const nav = document.querySelector("nav");
  nav.setAttribute("aria-label", t("nav.label"));
  const links = [["#/", "home"], ["#/lab/logic", "logic"], ["#/lab/prediction", "prediction"], ["#/lab/noisy", "noisy"], ["#/lab/algorithms", "algorithms"], ["#/museum", "museum"], ["#/play", "play"], ["#/glossary", "glossary"], ["#/teacher", "teacher"]];
  nav.append(...links.map(([href, key]) => h("a", { href }, t(`nav.${key}`))));
  const status = document.getElementById("engine-status");
  status.textContent = t("engine.loading");
  engine.start().then(
    () => (status.textContent = t("engine.ready")),
    (err) => (status.textContent = t("engine.failed", { error: err.message })),
  );
  addEventListener("hashchange", route);
  route();
  // Offline copy: only in a built site (tools/build_site.py), not on the development server.
  if ("serviceWorker" in navigator && document.querySelector('meta[name="ff-offline"]')) navigator.serviceWorker.register("./sw.js");
}

start().catch((err) => (main.textContent = String(err)));
