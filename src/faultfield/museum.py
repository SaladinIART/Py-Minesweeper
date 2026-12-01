"""The Bug museum: real bugs from the original scripts, made small enough to fix.

The scripts use Tkinter, which a browser can't run. Each exhibit keeps the lines that
cause the bug and replaces the window with plain Python. ``legacy`` points at the
original lines.
"""

import contextlib
import io

from .tasks import explain

V11, V12 = "py_minesweeper_v.1.1.py", "py_minesweeper_v.1.2.py"

EXHIBITS = {
    "recursion": {
        "legacy": (V12, "def reveal_adjacent_cells", 98),
        "buggy": '''def reveal(board, opened, r, c):
    """Open a cell; a 0 opens its neighbours."""
    if (r, c) in opened:
        return
    opened.add((r, c))
    if board[r][c] == 0:
        for dr in [-1, 0, 1]:
            for dc in [-1, 0, 1]:
                nr, nc = r + dr, c + dc
                if 0 <= nr < len(board) and 0 <= nc < len(board[0]):
                    reveal(board, opened, nr, nc)
''',
        "fixed": '''def reveal(board, opened, r, c):
    todo = [(r, c)]
    while todo:
        r, c = todo.pop()
        if (r, c) in opened:
            continue
        opened.add((r, c))
        if board[r][c] == 0:
            for dr in [-1, 0, 1]:
                for dc in [-1, 0, 1]:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < len(board) and 0 <= nc < len(board[0]):
                        todo.append((nr, nc))
''',
    },
    "first-click": {
        "legacy": (V12, "def place_mines", 47),
        "buggy": '''import random

def place_mines(rows, cols, mines, first):
    """Return the set of mine cells. first is the cell the player clicked."""
    mine_positions = random.sample(range(rows * cols), mines)
    return {divmod(pos, cols) for pos in mine_positions}
''',
        "fixed": '''import random

def place_mines(rows, cols, mines, first):
    free = [p for p in range(rows * cols) if divmod(p, cols) != first]
    return {divmod(pos, cols) for pos in random.sample(free, mines)}
''',
    },
    "flag": {
        "legacy": (V12, "def reveal_cell", 78),
        "buggy": '''def reveal_cell(game, r, c):
    """game has sets: opened, flags, mines. Return True if the cell was opened."""
    if game.game_over or (r, c) in game.opened:
        return False
    if (r, c) in game.mines:
        game.game_over = True
    game.opened.add((r, c))
    return True
''',
        "fixed": '''def reveal_cell(game, r, c):
    if game.game_over or (r, c) in game.opened or (r, c) in game.flags:
        return False
    if (r, c) in game.mines:
        game.game_over = True
    game.opened.add((r, c))
    return True
''',
    },
    "timer": {
        "legacy": (V12, "def update_timer", 157),
        "buggy": '''class Game:
    """root.after(ms, f) calls f once, ms later. root.after_cancel(id) stops it."""

    def __init__(self, root):
        self.root = root
        self.setup_ui()

    def setup_ui(self):
        self.timer = 0
        self.update_timer()

    def update_timer(self):
        self.timer += 1
        self.root.after(1000, self.update_timer)

    def change_difficulty(self):
        self.setup_ui()
''',
        "fixed": '''class Game:
    def __init__(self, root):
        self.root = root
        self.job = None
        self.setup_ui()

    def setup_ui(self):
        if self.job is not None:
            self.root.after_cancel(self.job)
        self.timer = 0
        self.update_timer()

    def update_timer(self):
        self.timer += 1
        self.job = self.root.after(1000, self.update_timer)

    def change_difficulty(self):
        self.setup_ui()
''',
    },
    "frozen": {
        "legacy": (V12, "def change_difficulty", 149),
        "buggy": '''class Game:
    sizes = {"Beginner": (9, 9, 10), "Expert": (30, 16, 99)}

    def __init__(self):
        self.game_over = False
        self.rows, self.cols, self.mines = self.sizes["Beginner"]

    def change_difficulty(self, name):
        self.rows, self.cols, self.mines = self.sizes[name]

    def can_click(self):
        return not self.game_over
''',
        "fixed": '''class Game:
    sizes = {"Beginner": (9, 9, 10), "Expert": (30, 16, 99)}

    def __init__(self):
        self.game_over = False
        self.rows, self.cols, self.mines = self.sizes["Beginner"]

    def change_difficulty(self, name):
        self.rows, self.cols, self.mines = self.sizes[name]
        self.game_over = False

    def can_click(self):
        return not self.game_over
''',
    },
    "save": {
        "legacy": (V11, "def save_game", 155),
        "buggy": '''def save_game(game):
    """game is a dict with board, opened (a set of cells) and texts (what cells show)."""
    return {"board": game["board"], "buttons": game["texts"]}

def load_game(state):
    """Return a game dict that can be played on from the same point."""
    return {"board": state["board"], "texts": state["buttons"], "opened": set()}
''',
        "fixed": '''def save_game(game):
    return {"board": game["board"], "buttons": game["texts"],
            "opened": [list(c) for c in sorted(game["opened"])]}

def load_game(state):
    return {"board": state["board"], "texts": state["buttons"],
            "opened": {tuple(c) for c in state["opened"]}}
''',
    },
    "size": {
        "legacy": (V11, "def load_game", 166),
        "buggy": '''def load_buttons(state, rows=9, cols=9):
    """Return the saved button texts as a list of rows."""
    out = []
    for r in range(rows):
        out.append([state["buttons"][r][c] for c in range(cols)])
    return out
''',
        "fixed": '''def load_buttons(state, rows=9, cols=9):
    return [list(row) for row in state["buttons"]]
''',
    },
    "restart": {
        "legacy": (V12, "def restart_game", 141),
        "buggy": '''def main():
    return Game()

class Game:
    sizes = {"Beginner": (9, 9, 10), "Expert": (30, 16, 99)}

    def __init__(self):
        self.size = self.sizes["Beginner"]

    def change_difficulty(self, name):
        self.size = self.sizes[name]

    def restart_game(self):
        """Return a fresh game at the same difficulty."""
        return main()
''',
        "fixed": '''class Game:
    sizes = {"Beginner": (9, 9, 10), "Expert": (30, 16, 99)}

    def __init__(self, size=None):
        self.size = size or self.sizes["Beginner"]

    def change_difficulty(self, name):
        self.size = self.sizes[name]

    def restart_game(self):
        return Game(self.size)
''',
    },
}


class Clock:
    """Stands in for Tkinter's timer, with time we can move by hand."""

    def __init__(self):
        self.now, self.jobs, self.next_id = 0, {}, 0

    def after(self, ms, call):
        self.next_id += 1
        self.jobs[self.next_id] = (self.now + ms, call)
        return self.next_id

    def after_cancel(self, job):
        self.jobs.pop(job, None)

    def run(self, ms):
        end = self.now + ms
        for _ in range(10_000):
            due = [(t, j) for j, (t, _) in self.jobs.items() if t <= end]
            if not due:
                break
            self.now, job = min(due)
            self.jobs.pop(job)[1]()
        self.now = end


class State:
    def __init__(self, **values):
        self.__dict__.update(values)


def _checks(name, s):
    """Yield (what is checked, True or False). Raising counts as a failure."""
    if name == "recursion":
        small = [[0, 1], [1, 1]]
        opened = set()
        s["reveal"](small, opened, 0, 0)
        yield "small", opened == {(0, 0), (0, 1), (1, 0), (1, 1)}
        opened = set()
        s["reveal"]([[1, 0], [1, 0]], opened, 0, 0)
        yield "stops", opened == {(0, 0)}
        opened = set()
        s["reveal"]([[0] * 60 for _ in range(60)], opened, 0, 0)
        yield "large", len(opened) == 3600
    elif name == "first-click":
        runs = [s["place_mines"](9, 9, 10, (4, 4)) for _ in range(300)]
        yield "count", all(len(m) == 10 for m in runs)
        yield "safe", all((4, 4) not in m for m in runs)
        yield "spread", len(set().union(*runs)) == 80 if all((4, 4) not in m for m in runs) else False
    elif name == "flag":
        game = State(game_over=False, opened=set(), flags={(0, 0)}, mines={(0, 0)})
        yield "flagged", not s["reveal_cell"](game, 0, 0) and not game.game_over
        yield "normal", s["reveal_cell"](game, 1, 1) and (1, 1) in game.opened
        game.flags.clear()
        s["reveal_cell"](game, 0, 0)
        yield "mine", game.game_over
    elif name == "timer":
        clock = Clock()
        game = s["Game"](clock)
        clock.run(5000)
        yield "normal", game.timer == 6
        for _ in range(3):
            game.change_difficulty()
        clock.run(10000)
        yield "changed", game.timer == 11
    elif name == "frozen":
        game = s["Game"]()
        game.game_over = True
        yield "stays", not game.can_click()
        game.change_difficulty("Expert")
        yield "click", game.can_click()
        yield "size", (game.rows, game.cols, game.mines) == (30, 16, 99)
    elif name == "save":
        import json

        game = {"board": [[1, -1]], "texts": [["1", ""]], "opened": {(0, 0)}}
        back = s["load_game"](json.loads(json.dumps(s["save_game"](game))))
        yield "board", back["board"] == game["board"] and back["texts"] == game["texts"]
        yield "opened", back["opened"] == game["opened"]
    elif name == "size":
        for rows, cols in ((9, 9), (16, 16), (5, 7)):
            saved = [[f"{r},{c}" for c in range(cols)] for r in range(rows)]
            yield f"{rows}x{cols}", s["load_buttons"]({"buttons": saved}, 9, 9) == saved
    elif name == "restart":
        game = s["Game"]()
        yield "default", game.restart_game().size == (9, 9, 10)
        game.change_difficulty("Expert")
        again = game.restart_game()
        yield "same", again.size == (30, 16, 99) and again is not game


def run_exhibit(name, code):
    printed, tests = io.StringIO(), []
    with contextlib.redirect_stdout(printed):
        space = {"__name__": "student"}
        try:
            exec(compile(code, "your code", "exec"), space)  # the student's own sandbox
            for label, ok in _checks(name, space):
                tests.append({"name": label, "ok": bool(ok), "note": ""})
        except Exception as err:
            tests.append({"name": "error", "ok": False, "note": explain(err)[:300]})
    return {"passed": bool(tests) and all(t["ok"] for t in tests), "tests": tests, "printed": printed.getvalue()[:2000]}
