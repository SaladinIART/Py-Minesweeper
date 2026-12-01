"""Coding levels of the Algorithms lab.

Each task has starter code, a reference solution and checks. This module and the
student's code run in a separate browser worker that has no board code in it.
"""

import contextlib
import io
import random

from .grid import hidden_cells, is_open, neighbours, sensors_in
from .probability import fault_probabilities

VIEW_HELP = '''# view is a list of rows. A number is a sensor reading; None is a hidden station.
'''

TASKS = {
    "1": {
        "starter": '''def neighbours(rows, cols, r, c):
    """Return a list of the (row, col) cells that touch cell (r, c)."""
    out = []
    # your code
    return out
''',
        "solution": '''def neighbours(rows, cols, r, c):
    out = []
    for nr in range(r - 1, r + 2):
        for nc in range(c - 1, c + 2):
            if (nr, nc) != (r, c) and 0 <= nr < rows and 0 <= nc < cols:
                out.append((nr, nc))
    return out
''',
    },
    "2": {
        "starter": '''def reading(faults, r, c):
    """faults is a set of (row, col). Return how many faults touch (r, c)."""
    return 0
''',
        "solution": '''def reading(faults, r, c):
    return sum(
        (r + dr, c + dc) in faults
        for dr in (-1, 0, 1)
        for dc in (-1, 0, 1)
        if (dr, dc) != (0, 0)
    )
''',
    },
    "3": {
        "starter": '''def spread(readings, r, c):
    """readings is a full grid of numbers. Open (r, c); from a cell that reads 0,
    open every neighbour too, and so on. Return the set of opened (row, col).
    Use a list as a queue, not recursion: one test is 100 x 100."""
    return {(r, c)}
''',
        "solution": '''def spread(readings, r, c):
    rows, cols = len(readings), len(readings[0])
    opened, queue = {(r, c)}, [(r, c)]
    while queue:
        r, c = queue.pop()
        if readings[r][c] != 0:
            continue
        for nr in range(max(0, r - 1), min(rows, r + 2)):
            for nc in range(max(0, c - 1), min(cols, c + 2)):
                if (nr, nc) not in opened:
                    opened.add((nr, nc))
                    queue.append((nr, nc))
    return opened
''',
    },
    "4": {
        "starter": VIEW_HELP + '''def sensors(view):
    """Return a list of (reading, set of hidden neighbours), one for each opened
    cell that touches at least one hidden cell."""
    return []
''',
        "solution": '''def sensors(view):
    rows, cols = len(view), len(view[0])
    out = []
    for r in range(rows):
        for c in range(cols):
            if view[r][c] is None:
                continue
            near = {
                (nr, nc)
                for nr in range(max(0, r - 1), min(rows, r + 2))
                for nc in range(max(0, c - 1), min(cols, c + 2))
                if view[nr][nc] is None
            }
            if near:
                out.append((view[r][c], near))
    return out
''',
    },
    "5": {
        "starter": VIEW_HELP + '''def single_rule(view):
    """Return (safe, faulty): two sets of cells that one sensor alone can prove."""
    return set(), set()
''',
        "solution": '''def single_rule(view):
    rows, cols = len(view), len(view[0])
    safe, faulty = set(), set()
    for r in range(rows):
        for c in range(cols):
            if view[r][c] is None:
                continue
            near = {
                (nr, nc)
                for nr in range(max(0, r - 1), min(rows, r + 2))
                for nc in range(max(0, c - 1), min(cols, c + 2))
                if view[nr][nc] is None
            }
            if view[r][c] == 0:
                safe |= near
            elif view[r][c] == len(near):
                faulty |= near
    return safe, faulty
''',
    },
    "6": {
        "starter": '''def pair_rule(left_a, cells_a, left_b, cells_b):
    """Sensor A needs left_a faults in the set cells_a; sensor B the same with b.
    Return (safe, faulty): cells proven by comparing the two sensors both ways."""
    return set(), set()
''',
        "solution": '''def pair_rule(left_a, cells_a, left_b, cells_b):
    safe, faulty = set(), set()
    if not cells_a & cells_b:
        return safe, faulty
    for la, a, lb, b in ((left_a, cells_a, left_b, cells_b), (left_b, cells_b, left_a, cells_a)):
        if la - lb == len(a - b):
            faulty |= a - b
            safe |= b - a
    return safe, faulty
''',
    },
    "7": {
        "starter": '''def chances(view, faults):
    """Return a dict {hidden cell: chance of a fault} by listing every layout of
    the faults and keeping the ones that fit. Try itertools.combinations."""
    return {}
''',
        "solution": '''from itertools import combinations

def chances(view, faults):
    rows, cols = len(view), len(view[0])
    hidden = [(r, c) for r in range(rows) for c in range(cols) if view[r][c] is None]
    fits, hits = 0, dict.fromkeys(hidden, 0)
    for layout in combinations(hidden, faults):
        ok = True
        for r in range(rows):
            for c in range(cols):
                if view[r][c] is not None:
                    count = sum(max(abs(r - x), abs(c - y)) == 1 for x, y in layout)
                    ok = ok and count == view[r][c]
        if ok:
            fits += 1
            for cell in layout:
                hits[cell] += 1
    return {cell: n / fits for cell, n in hits.items()}
''',
    },
    "8": {
        "starter": VIEW_HELP + '''def choose(view, faults):
    """Return the (row, col) of the hidden cell that is safest to inspect.
    The tests accept any cell with the lowest exact chance of a fault.
    You may use:  from faultfield.probability import fault_probabilities"""
    for r, row in enumerate(view):
        for c, value in enumerate(row):
            if value is None:
                return r, c
''',
        "solution": '''from faultfield.probability import fault_probabilities

def choose(view, faults):
    p = fault_probabilities(view, faults)
    return min(p, key=lambda cell: (p[cell], cell))
''',
    },
}

NAMES = {
    "1": "neighbours", "2": "reading", "3": "spread", "4": "sensors",
    "5": "single_rule", "6": "pair_rule", "7": "chances", "8": "choose",
}


def make_view(rng, rows, cols, faults, opened):
    cells = [(r, c) for r in range(rows) for c in range(cols)]
    layout = set(rng.sample(cells, faults))
    show = set(rng.sample([c for c in cells if c not in layout], opened))
    return [
        [
            sum(n in layout for n in neighbours(rows, cols, (r, c))) if (r, c) in show else None
            for c in range(cols)
        ]
        for r in range(rows)
    ]


def _cases(task):
    """Yield (case name, arguments, test of the answer)."""
    rng = random.Random(task)
    same = lambda want: lambda got: got == want  # noqa: E731
    if task == "1":
        for rows, cols, r, c in ((3, 3, 1, 1), (3, 3, 0, 0), (1, 4, 0, 2), (1, 1, 0, 0), (5, 7, 4, 3)):
            want = sorted(neighbours(rows, cols, (r, c)))
            yield f"{rows}x{cols}, cell ({r}, {c})", (rows, cols, r, c), lambda got, want=want: sorted(map(tuple, got)) == want
    elif task == "2":
        for faults, cell, want in (
            (set(), (1, 1), 0),
            ({(0, 0)}, (1, 1), 1),
            ({(1, 1)}, (1, 1), 0),
            ({(r, c) for r in range(3) for c in range(3)}, (1, 1), 8),
            ({(0, 0), (5, 5)}, (4, 4), 1),
        ):
            yield f"{len(faults)} faults, cell {cell}", (faults, *cell), same(want)
    elif task == "3":
        yield "a cell that is not 0", ([[1, 0], [1, 0]], 0, 0), same({(0, 0)})
        yield "an edge of numbers", ([[0, 1, 9], [0, 1, 9]], 0, 0), same({(0, 0), (1, 0), (0, 1), (1, 1)})
        big = [[0] * 100 for _ in range(100)]
        yield "100 x 100, all 0", (big, 50, 50), lambda got: len(got) == 10_000
    elif task in "45":
        for n in range(8):
            view = make_view(rng, 4, 5, 4, 3 + n)
            data = [(v, set(cells)) for _, v, cells in sensors_in(view) if cells]
            if task == "4":
                order = lambda x: sorted((v, sorted(s)) for v, s in x)  # noqa: E731
                yield f"board {n + 1}", (view,), lambda got, d=data, order=order: order(got) == order(d)
            else:
                safe = set().union(*(s for v, s in data if v == 0))
                faulty = set().union(*(s for v, s in data if v == len(s)))
                yield f"board {n + 1}", (view,), lambda got, w=(safe, faulty): tuple(map(set, got)) == w
    elif task == "6":
        for name, args, want in (
            ("1 and 2 side by side", (1, {1, 2}, 2, {1, 2, 3}), (set(), {3})),
            ("1 and 1 at the edge", (1, {1, 2}, 1, {1, 2, 3}), ({3}, set())),
            ("both at once", (1, {1, 2}, 2, {2, 3}), ({1}, {3})),
            ("nothing proven", (1, {1, 2}, 1, {2, 3}), (set(), set())),
            ("no shared cells", (1, {1}, 0, {2}), (set(), set())),
        ):
            yield name, args, lambda got, want=want: tuple(map(set, got)) == want
    elif task == "7":
        for n in range(6):
            view = make_view(rng, 3, 4, 3, 2 + n % 4)
            want = fault_probabilities(view, 3)
            yield f"board {n + 1}", (view, 3), lambda got, w=want: (
                set(got) == set(w) and all(abs(float(got[c]) - float(w[c])) < 1e-6 for c in w)
            )
    elif task == "8":
        for n in range(8):
            view = make_view(rng, 4, 5, 4, 3 + n % 5)
            want = fault_probabilities(view, 4)
            best = min(want.values())
            yield f"board {n + 1}", (view, 4), lambda got, w=want, best=best: w.get(tuple(got)) == best


def load_function(code, name):
    space = {"__name__": "student"}
    exec(compile(code, "your code", "exec"), space)  # runs only in the student's own sandbox
    if not callable(space.get(name)):
        raise NameError(f"define a function called {name}")
    return space[name]


def explain(err):
    """A short error with the student's own line number."""
    line = None
    tb = err.__traceback__
    while tb:
        if tb.tb_frame.f_code.co_filename == "your code":
            line = tb.tb_lineno
        tb = tb.tb_next
    if isinstance(err, SyntaxError) and err.filename == "your code":
        line = err.lineno
    where = f" (line {line})" if line else ""
    return f"{type(err).__name__}: {err}{where}"


def run_task(task, code):
    """Return {"passed": bool, "tests": [{"name", "ok", "note"}], "printed": text}."""
    printed, tests = io.StringIO(), []
    with contextlib.redirect_stdout(printed):
        try:
            function = load_function(code, NAMES[task])
        except Exception as err:
            return {"passed": False, "tests": [{"name": "load", "ok": False, "note": explain(err)}], "printed": printed.getvalue()[:2000]}
        for name, args, good in _cases(task):
            shown = repr(args)
            try:
                got = function(*args)
            except Exception as err:
                tests.append({"name": name, "ok": False, "note": explain(err)})
                continue
            try:
                ok = bool(good(got))
            except Exception:
                ok = False  # the answer has the wrong shape
            note = "" if ok else f"input {shown[:200]} gave {repr(got)[:200]}"
            tests.append({"name": name, "ok": ok, "note": note})
    return {"passed": all(t["ok"] for t in tests), "tests": tests, "printed": printed.getvalue()[:2000]}


# --- bots ---


def random_bot(view, faults, rng=random.Random(1)):
    return rng.choice(hidden_cells(view))


def rule_bot(view, faults, rng=random.Random(2)):
    """Opens cells a single sensor proves safe; otherwise guesses."""
    known = set()
    for _ in range(3):
        for _, v, cells in sensors_in(view):
            if v == len(cells):
                known.update(cells)
    for _, v, cells in sensors_in(view):
        rest = [c for c in cells if c not in known]
        if rest and v == len(cells) - len(rest):
            return rest[0]
    return rng.choice([c for c in hidden_cells(view) if c not in known] or hidden_cells(view))


def probability_bot(view, faults):
    p = fault_probabilities(view, faults)
    return min(p, key=lambda cell: (p[cell], cell))


BOTS = {"random": random_bot, "rule": rule_bot, "probability": probability_bot}

_bot = None


def load_bot(code):
    global _bot
    _bot = load_function(code, "choose")


def ask_bot(view, faults):
    with contextlib.redirect_stdout(io.StringIO()):
        answer = _bot([list(row) for row in view], faults)
    r, c = answer
    if not is_open(r) or not is_open(c):  # whole numbers only
        raise TypeError("choose must return (row, col)")
    return [r, c]
