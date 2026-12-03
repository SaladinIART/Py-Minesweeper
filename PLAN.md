# FaultField plan

Turns the original Minesweeper scripts (now in `legacy/`) into engineering study tools.
Agreed with the owner on 2026-12-01. One checkpoint (CP) per run, then stop and report.

## Agreed decisions

1. Students: polytechnic, diploma and first-year engineering.
2. One pure-Python engine, running in the browser with Pyodide.
3. Release 1 labs: Logic, Prediction, Noisy sensor, Algorithms + Bug museum.
   Release 2: Inspection cost, Monte Carlo, Linear algebra. Release 3: Convolution.
4. No accounts or server: class link, result file, Teacher page.
5. Plant fault theme, named FaultField; classic free play kept.
6. Simple English first; text kept in one language file for BM; English-BM glossary.
7. 2-hour labs that split into two halves, plus paper worksheets.
8. Local `faultfield` branch; push only with the owner's OK; everything Apache-2.0.

## Technical choices

- Class seeds use our own small random generator, so boards match across Python versions.
- Probabilities are exact fractions, checked by brute force on small boards. Boards that are
  too large say so; they are never estimated silently.
- Noisy sensor: a reading can be off by 1 at a set rate, or the sensor can be stuck.
- Student bots run in a separate worker that is stopped after a time limit.
- Bug museum exhibits are small excerpts (Tkinter does not run in Pyodide) linked to `legacy/`.
- Result files are data only: the Teacher page replays moves and escapes text.
- Pyodide is pinned and fetched by `tools/fetch_pyodide.py`; it is not committed.

## Checkpoints

### CP-1: Scaffold and Pyodide spike
- Goal: Set up the project and prove Python runs in the browser here.
- Acceptance criteria:
  - `faultfield` branch exists and the old scripts are in `legacy/` with history kept
  - `PLAN.md` holds this plan, and the name check is reported
  - A test page runs a Python function, with load size and time measured
- Recommended model: opus-5-5 medium
- Token estimate: ~60k (approximate)
- Status: done (2026-12-02)
- Model used: opus-5-5
- Results:
  - Pyodide 314.0.8 (Python 3.14.2). Download 13.5 MB raw, 6.4 MB with gzip (`python_stdlib.zip`
    is already compressed). GitHub Pages does gzip `.wasm` (checked 2026-12-02), so the first visit is 6.4 MB.
  - Desktop, one machine: no throttle 1.3-1.5 s (repeat starts) and 2.2-5.7 s (fresh page loads);
    5 Mbps 11.7-16.1 s; 2 Mbps 27.3 s. No offline cache yet, so every visit downloads again.
  - Not measured: a real phone, or college Wi-Fi with a whole class loading at once.
  - Name check: free on PyPI and npm (2026-12-02); one unrelated GitHub repo "FaultfieldApp";
    one web search found no product or trademark called FaultField. Not a legal trademark search.

### CP-2: Core engine
- Goal: Board, seeds and rules with no screen code.
- Acceptance criteria:
  - Same seed gives the same board, and the first inspection is safe
  - A 100×100 empty board opens without recursion
  - Tests cover every legacy bug that applies to the engine
- Recommended model: sonnet-5-5 medium
- Token estimate: ~50k (approximate)
- Status: done (2026-12-02)
- Model used: opus-5-5
- Results:
  - 61 tests pass. 13 planted bugs: 12 caught; the other (queue vs stack) changes nothing.
  - Board fingerprint matches on Python 3.13 (desktop) and 3.14 (Pyodide). Do not change
    `selfcheck.EXPECTED` once class seeds are in use.
  - 100x100 empty board opens in the browser in 89 ms.
  - Class puzzles need a `start` cell. Free play builds the board at the first inspection, so
    the same seed with a different first cell gives a different board.
  - The legacy timer bug is screen code, so it belongs to CP-5.

### CP-3: Exact probability engine
- Goal: Fault probability for every hidden cell.
- Acceptance criteria:
  - Matches brute force on at least 500 small random boards
  - Expert boards finish within an agreed time, or report "too large"
- Recommended model: opus-5-5 high
- Token estimate: ~90k (approximate)
- Status: done (2026-12-02)
- Model used: opus-5-5
- Results:
  - Matches brute force on 2,000 random boards.
  - Limit agreed: 2 s on the development PC. Pyodide under Node: 1,164 natural Expert positions, slowest 0.75 s, none refused; scattered openings up to 1.6 s, some refused as too large.

### CP-4: Deduction engine
- Goal: Find certain moves and explain them in plain steps.
- Acceptance criteria:
  - Every "certain" move has probability 0 or 1 in CP-3
  - Each move names the sensors it used
- Recommended model: opus-5-5 medium
- Token estimate: ~70k (approximate)
- Status: done (2026-12-02)
- Model used: opus-5-5
- Results:
  - On 1,500 random boards every certain move has exact probability 0 or 1, and none is missed.
  - Rules: single, pair, total, cases. The sensors named by a step are tested to be enough on their own.

### CP-5: Web shell and free play
- Goal: A playable grid on phone and PC.
- Acceptance criteria:
  - Works by mouse, touch and keyboard, in light and dark
  - Faults are shown by shape and text, not colour alone
  - Works offline after the first load
- Recommended model: sonnet-5-5 high
- Token estimate: ~110k (approximate)
- Status: done (2026-12-02)
- Model used: opus-5-5
- Results:
  - Checked in the Browser pane at 518 and 375 px, light and dark: no sideways scroll on 13 pages. One page clock, stopped on leaving (legacy timer bug).
  - Offline copy built by tools/build_site.py.

### CP-6: Lab framework
- Goal: Levels, class links, progress and result files.
- Acceptance criteria:
  - A class link opens the same board on two devices
  - A result file saves and replays, and all text comes from the language file
- Recommended model: sonnet-5-5 high
- Token estimate: ~90k (approximate)
- Status: done (2026-12-02)
- Model used: opus-5-5
- Results:
  - Same class code gives the same boards (tested); result file replays; text test stops words being typed into code.

### CP-7: Logic lab
- Goal: A full 2-hour lab on deduction.
- Acceptance criteria:
  - Why story, guided examples, 8 levels and a class puzzle
  - Every level is proven solvable without guessing
  - Includes a truth table and ladder interlock comparison
- Recommended model: sonnet-5-5 high
- Token estimate: ~80k (approximate)
- Status: done (2026-12-02)
- Model used: opus-5-5
- Results:
  - 8 levels, each tested to need the rule it teaches and no guess; hints alone finish every level.

### CP-8: Prediction lab
- Goal: Students commit a probability and are scored.
- Acceptance criteria:
  - Brier score and calibration chart match hand-worked examples
  - At least 2 levels where the intuitive guess is wrong
- Recommended model: opus-5-5 medium
- Token estimate: ~90k (approximate)
- Status: done (2026-12-02)
- Model used: opus-5-5
- Results:
  - Brier and calibration match hand-worked values; levels 4 and 6 (and others) beat the shortcut by at least 10 points; outcomes tested fair.

### CP-9: Noisy sensor engine
- Goal: Exact Bayesian updates for noisy and stuck sensors.
- Acceptance criteria:
  - Matches brute force on small boards, and zero noise matches CP-3
  - Predicted and simulated fault rates agree within sampling error
- Recommended model: opus-5-5 high
- Token estimate: ~80k (approximate)
- Status: done (2026-12-02)
- Model used: opus-5-5
- Results:
  - Matches brute force on 300 plants; zero noise matches CP-3 on 300 boards; 1,500 simulated plants agree within sampling error.

### CP-10: Noisy sensor lab
- Goal: A full 2-hour lab on noise, bias and false alarms.
- Acceptance criteria:
  - 8 levels, with a repeat-reading tool
  - One level where repeating a reading doesn't help
- Recommended model: opus-5-5 medium
- Token estimate: ~90k (approximate)
- Status: done (2026-12-02)
- Model used: opus-5-5
- Results:
  - Level 7 (stuck sensor): 17/44 before and after repeats, tested.

### CP-11: Algorithms lab
- Goal: Students write and grade a solver bot in the browser.
- Acceptance criteria:
  - An endless loop is stopped and the page recovers
  - Graded on fixed seeds against random, rule-based and probability bots
  - A bot can't read hidden faults through the provided view
- Recommended model: opus-5-5 medium
- Token estimate: ~100k (approximate)
- Status: done (2026-12-02)
- Model used: opus-5-5
- Results:
  - Endless loop stopped and page recovered in the browser. The bot worker gets bot.zip only (no boards, seeds or marking).
  - Limit: code runs on the student's own device, so a determined student can still cheat (fetch engine.zip, or fake a pass).

### CP-12: Bug museum
- Goal: Turn the legacy bugs into debugging exercises.
- Acceptance criteria:
  - At least 6 exhibits, each with a failing test that passes once fixed
  - Each links to the original legacy line
- Recommended model: sonnet-5-5 medium
- Token estimate: ~80k (approximate)
- Status: done (2026-12-02)
- Model used: opus-5-5
- Results:
  - 8 exhibits; buggy code fails and the fix passes; each links to a fixed commit on GitHub.

### CP-13: Teacher page
- Goal: Class links, results table and CSV.
- Acceptance criteria:
  - 30 sample files load, and edited or broken files are flagged
  - Script and CSV-formula injection tests pass
- Recommended model: sonnet-5-5 high
- Token estimate: ~80k (approximate)
- Status: done (2026-12-02)
- Model used: opus-5-5
- Results:
  - 30 files loaded in the browser; edited, wrong-score and broken files flagged; HTML and formula names shown as text. 30 full logic files check in 4.5 s on desktop Python.
  - Oversized boards and more than 1,000 moves are refused before replay.

### CP-14: Teaching pack
- Goal: Worksheets, answer keys, lesson plans and glossary.
- Acceptance criteria:
  - 4 worksheets and keys print on A4, with keys generated from the engine
  - About 40 BM terms, marked as needing owner review
- Recommended model: sonnet-5-5 high
- Token estimate: ~100k (approximate)
- Status: done (2026-12-02)
- Model used: opus-5-5
- Results:
  - 12 A4 pages (checked as PDF: 1 to 4 pages each, A4). Keys come from the engine; a test fails if they go stale. 42 glossary terms: BM is a draft and needs the owner's review.

### CP-15: Release preparation
- Goal: Ready for the owner to merge and publish.
- Acceptance criteria:
  - All tests pass, the README is rewritten, and an accessibility check is done
  - Pages workflow is prepared but not enabled
- Recommended model: sonnet-5-5 medium (haiku-5-5 for lint)
- Token estimate: ~70k (approximate)
- Status: done (2026-12-02)
- Model used: opus-5-5
- Results:
  - 264 tests pass. Offline reload with the server off, keyboard play and contrast checked. README, NOTICE and a hand-started Pages workflow are ready; Pages is not enabled and nothing is pushed.
  - Not tested: a real phone, a screen reader, Firefox or Safari, and use with real students.

### After release (2026-12-02)
- PR 1 merged into `main` (`76ca5db`). Pages switched on with GitHub Actions as the source; the first hand-started run passed its tests on Linux and deployed.
- Live at https://salbotics.uk/Py-Minesweeper/ (the account's custom domain applies; the github.io address redirects there). HTTPS is enforced.
- Checked live: Python ready, labs, Bug museum and Teacher page open with no console errors, offline copy installs, `.wasm` arrives gzipped (9.6 MB to 3.6 MB), first visit about 6.4 MB.
- Shares an origin with salbotics.uk: if that site ever adds logins or private browser data, move FaultField to its own subdomain first.
- The workflow's actions targeted Node.js 20, which GitHub has deprecated. Fixed 2026-12-03: checkout v7, setup-python v7, upload-pages-artifact v5 and deploy-pages v5 all run on Node 24.
- Still open: owner review of the BM glossary, a real-phone test.

## Model and token summary (approximate)

| Task | Recommended model | Token estimate |
|---|---|---|
| CP-1 | opus-5-5 medium | 60k |
| CP-2 | sonnet-5-5 medium | 50k |
| CP-3 | opus-5-5 high | 90k |
| CP-4 | opus-5-5 medium | 70k |
| CP-5 | sonnet-5-5 high | 110k |
| CP-6 | sonnet-5-5 high | 90k |
| CP-7 | sonnet-5-5 high | 80k |
| CP-8 | opus-5-5 medium | 90k |
| CP-9 | opus-5-5 high | 80k |
| CP-10 | opus-5-5 medium | 90k |
| CP-11 | opus-5-5 medium | 100k |
| CP-12 | sonnet-5-5 medium | 80k |
| CP-13 | sonnet-5-5 high | 80k |
| CP-14 | sonnet-5-5 high | 100k |
| CP-15 | sonnet-5-5 medium | 70k |
| **Total** | | **~1.24M** |
