"""Make the A4 lesson plans, worksheets and answer keys in web/teach/.

Every answer comes from the engine, so a key can't disagree with the labs.
"""

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "src"))

from faultfield import labs  # noqa: E402
from faultfield.deduce import deductions  # noqa: E402
from faultfield.game import Game  # noqa: E402
from faultfield.noisy import Plant  # noqa: E402
from faultfield.probability import fault_probabilities  # noqa: E402

OUT = ROOT / "web" / "teach"
TEXT = json.loads((ROOT / "web" / "text" / "en.json").read_text(encoding="utf-8"))
T = TEXT["teach"]
esc = html.escape

STYLE = """
@page { size: A4; margin: 15mm; }
body { font: 11pt/1.4 system-ui, "Segoe UI", sans-serif; color: #000; background: #fff; max-width: 180mm; margin: 8mm auto; padding: 0 4mm; }
h1 { font-size: 18pt; margin: 0 0 3mm; } h2 { font-size: 13pt; margin: 6mm 0 2mm; }
section { break-inside: avoid; }
table { border-collapse: collapse; } th, td { border: 1px solid #444; padding: 1.5mm 2.5mm; text-align: left; vertical-align: top; }
.grid { margin: 2mm 0; } .grid td, .grid th { width: 9mm; height: 9mm; padding: 0; text-align: center; font-weight: 700; }
.grid th { border: 0; font-weight: 400; font-size: 8pt; } .grid .h { background: #d6d6d6; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.line { border-bottom: 1px solid #444; height: 8mm; } .who { display: flex; gap: 6mm; flex-wrap: wrap; } .who span { flex: 1 1 40mm; border-bottom: 1px solid #444; }
.small { font-size: 9pt; } pre { border: 1px solid #888; padding: 2mm; }
"""


def page(title, body):
    return (
        f'<!doctype html>\n<html lang="{TEXT["lang"]}">\n<head>\n<meta charset="utf-8">\n'
        f'<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>{esc(title)}</title>\n'
        f"<style>{STYLE}</style>\n</head>\n<body>\n<h1>{esc(title)}</h1>\n{body}\n</body>\n</html>\n"
    )


def grid(view, labels=None, answers=None):
    """Draw a board. ``labels`` and ``answers`` map hidden cells to text."""
    cols = range(len(view[0]))
    out = ['<table class="grid"><tr><th></th>', *(f"<th>{c + 1}</th>" for c in cols), "</tr>"]
    for r, row in enumerate(view):
        out.append(f"<tr><th>{r + 1}</th>")
        for c, v in enumerate(row):
            if v is None:
                text = (answers or {}).get((r, c)) or (labels or {}).get((r, c)) or ""
                out.append(f'<td class="h">{esc(text)}</td>')
            else:
                out.append(f"<td>{esc(str(v))}</td>")
        out.append("</tr>")
    return "".join(out) + "</table>"


def name(cell):
    return f"R{cell[0] + 1}C{cell[1] + 1}"


def names(cells):
    return ", ".join(map(name, sorted(cells))) or T["nothing"]


def percent(p):
    return f"{p.numerator}/{p.denominator} = {float(p) * 100:.1f}%"


def logic_questions():
    for number, item in enumerate(("1", "3", "4", "7"), 1):
        game = Game(labs.logic_config("PRACTICE", item))
        steps = deductions(game.view(), game.config.faults, rules=("single", "pair") if item != "7" else ("single", "pair", "total", "cases"))
        safe = {c for s in steps for c in s.safe}
        faulty = {c for s in steps for c in s.faulty}
        marks = {**dict.fromkeys(safe, "H"), **dict.fromkeys(faulty, "F")}
        key = grid(game.view(), answers=marks) + f"<p>{esc(T['proved'].format(safe=names(safe), faulty=names(faulty)))}</p>"
        yield number, T["askLogic"], grid(game.view()), key


def letters(targets):
    return {cell: "ABCDEFGHIJ"[i] for i, cell in enumerate(targets)}


def prediction_questions():
    for number, item in enumerate(("1", "2", "4", "5", "7"), 1):
        view, faults, targets, _ = labs.prediction_position("PRACTICE", item)
        p = fault_probabilities(view, faults)
        marks = letters(targets)
        key = "<p>" + "; ".join(f"{marks[t]}: {percent(p[t])}" for t in targets) + "</p>"
        yield number, T["askPrediction"].format(n=faults), grid(view, marks), key


def noisy_questions():
    for number, item in enumerate(("1", "2", "4", "7"), 1):
        plant, _, targets = labs.noisy_plant("PRACTICE", item)
        assert isinstance(plant, Plant)
        readings = plant.readings()
        p = plant.probabilities(readings)
        view = [[readings[r, c][0] if (r, c) in readings else None for c in range(plant.cols)] for r in range(plant.rows)]
        marks = letters(targets)
        ask = T["askNoisy"].format(n=plant.count, noise=f"{float(plant.noise):.0%}", stuck=f"{float(plant.stuck):.0%}")
        key = "<p>" + "; ".join(f"{marks[t]}: {percent(p[t])}" for t in targets) + "</p>"
        yield number, ask, grid(view, marks), key


CODE = [
    "cells = [(0, 0)]\nseen = {(0, 0)}\nstrip = [0, 0, 1, 0]\nwhile cells:\n    r, c = cells.pop()\n    if strip[c] == 0 and c + 1 < 4 and (0, c + 1) not in seen:\n        seen.add((0, c + 1))\n        cells.append((0, c + 1))\nprint(len(seen))",
    "a = {1, 2}\nb = {1, 2, 3}\nleft_a, left_b = 1, 2\nif left_b - left_a == len(b - a):\n    print('faulty', b - a)\nelse:\n    print('not proven')",
    "from itertools import combinations\nfits = [x for x in combinations('ABC', 2) if 'A' in x]\nprint(len(fits))",
    "def depth(n):\n    return 1 if n == 0 else 1 + depth(n - 1)\nprint(depth(5))",
]


def code_questions():
    import contextlib
    import io

    for number, code in enumerate(CODE, 1):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            exec(code, {})  # our own four snippets above
        yield number, T["askCode"], f"<pre>{esc(code)}</pre>", f"<pre>{esc(out.getvalue().strip())}</pre>"


QUESTIONS = {
    "logic": logic_questions,
    "prediction": prediction_questions,
    "noisy": noisy_questions,
    "algorithms": code_questions,
}


def worksheet(lab, key):
    title = f"FaultField: {TEXT[lab]['title']}. {T['key' if key else 'worksheet']}"
    parts = []
    if not key:
        parts.append('<p class="who">' + "".join(f"<span>{esc(T[k])}: </span>" for k in ("name", "class", "date")) + "</p>")
    if lab != "algorithms":
        parts.append(f"<p class=\"small\">{esc(T['legend'])}</p>")
    for number, ask, picture, answer in QUESTIONS[lab]():
        parts.append(f"<section><h2>{number}</h2><p>{esc(ask)}</p>{picture}")
        parts.append(f"<p><strong>{esc(T['answer'])}</strong></p>{answer}" if key else '<div class="line"></div><div class="line"></div>')
        parts.append("</section>")
    if not key:
        parts.append(f"<section><h2>{esc(T['reflect'])}</h2>")
        for q in TEXT[lab]["reflect"]:
            parts.append(f'<p>{esc(q)}</p><div class="line"></div><div class="line"></div>')
        parts.append("</section>")
    return page(title, "\n".join(parts))


def plan(lab):
    p = TEXT[lab]["plan"]
    rows, half = [], {0: 1, 4: 2}
    for i, (time, stage, what) in enumerate(T["stages"]):
        if i in half:
            rows.append(f'<tr><th colspan="3">{esc(T["half"].format(n=half[i]))}</th></tr>')
        rows.append(f"<tr><td>{esc(time)}</td><td>{esc(stage)}</td><td>{esc(what)}</td></tr>")
    body = [
        f"<p>{esc(T['time'])}. {esc(T['print'])}</p>",
        f"<h2>{esc(T['goal'])}</h2><p>{esc(p['goal'])}</p>",
        f"<h2>{esc(T['before'])}</h2><p>{esc(p['before'])}</p>",
        "<table>" + "".join(rows) + "</table>",
        f"<h2>{esc(T['watch'])}</h2><ul>" + "".join(f"<li>{esc(w)}</li>" for w in p["watch"]) + "</ul>",
        f"<h2>{esc(T['link'])}</h2><p>{esc(p['link'])}</p>",
    ]
    return page(f"FaultField: {TEXT[lab]['title']}. {T['plan']}", "\n".join(body))


def build():
    files = {}
    for lab in QUESTIONS:
        files[f"{lab}-plan.html"] = plan(lab)
        files[f"{lab}-worksheet.html"] = worksheet(lab, False)
        files[f"{lab}-key.html"] = worksheet(lab, True)
    return files


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for file, text in build().items():
        (OUT / file).write_text(text, encoding="utf-8", newline="\n")
    print(f"web/teach: {len(build())} pages")
