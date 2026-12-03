# FaultField

**Find hidden faults from limited readings.** Engineering study labs for polytechnic, diploma and first-year students, built on the logic of Minesweeper. They run in a browser with nothing to install.

**Try it: https://salbotics.uk/Py-Minesweeper/**

A plant has stations you can't see inside. Each opened station has a sensor that counts the faults touching it. Which station do you open next?

| Lab | Students learn | Fits |
|---|---|---|
| **Logic** | Prove conclusions from readings; truth tables and interlocks | Digital logic, PLC |
| **Prediction** | Exact probability, Brier score, calibration | Engineering maths, statistics |
| **Noisy sensor** | Bayes' rule, false alarms, noise against a stuck sensor | Instrumentation, maintenance |
| **Algorithms** | Write and test a solver in Python, then race it | Programming |
| **Bug museum** | Fix eight real bugs from the first versions of this program | Debugging |

There is also **Free play**, the classic game, with hints that explain themselves.

## For teachers

- **One link per class.** Everyone with the same class code gets the same boards.
- **No accounts and no server.** Students save a result file and send it the usual way. The Teacher page replays the answers, shows a class table and exports CSV, all in your own browser.
- **Paper too.** Each lab has an A4 lesson plan, worksheet and answer key in [`web/teach`](web/teach). Each lab is one 2-hour session, or two halves.
- **Good for practice and coursework, not exams.** The checks catch edits and wrong scores, but a student who studies the program could make a convincing file. Student code isn't re-run on the Teacher page.
- **Open the link before class.** The first visit downloads about 6.4 MB. After that the site works offline.
- The Bahasa Melayu terms in the glossary are a draft. Please check them before use.

## Run it on your computer

Needs Python 3.11 or newer. `fetch_pyodide.py` downloads Pyodide 314.0.8 (6.8 MB) and checks its hash.

```
git clone https://github.com/SaladinIART/Py-Minesweeper.git
cd Py-Minesweeper
python tools/fetch_pyodide.py
python tools/build_engine.py
python tools/serve.py
```

Then open http://127.0.0.1:8780. Run the tests with `python -m pytest`.

Use the engine in your own Python, after `pip install .`:

```python
from faultfield.board import Config
from faultfield.game import Game
from faultfield.probability import fault_probabilities

game = Game(Config(9, 9, 10, "PUMP-7", start=(4, 4)))
print(fault_probabilities(game.view(), 10))
```

## How it is built

| Path | What it holds |
|---|---|
| `src/faultfield` | The engine: boards, rules, exact probability, deduction, noisy sensors, marking. Pure Python, no dependencies |
| `web` | The pages. All wording is in `web/text/en.json`, so a second language is mostly translation |
| `tools` | Fetch Pyodide, build the site, make worksheets, find levels, local server |
| `tests` | Tests, including brute-force checks of every probability engine |
| `legacy` | The three original Minesweeper scripts, unchanged. The Bug museum uses them |
| `PLAN.md` | Decisions and checkpoints |

Probabilities are exact fractions. When a position is too large for that, the engine says so instead of estimating.

Student code runs in a separate worker on the student's own device and is stopped if it takes too long.

## Publish

The site is published with GitHub Pages by `.github/workflows/pages.yml`. It runs the tests, builds `site/` and deploys it. It runs only when started by hand (Actions → Publish site → Run workflow), so changes on `main` go live only after you start it. A host that doesn't compress files would make the first visit up to 13.5 MB.

## Licence

Apache-2.0, including the teaching materials. See `NOTICE` for Pyodide and Python.
