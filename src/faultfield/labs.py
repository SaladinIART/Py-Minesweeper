"""The levels of the Logic, Prediction and Noisy sensor labs, and how they are marked.

Every lab has items "1" to "8" and "class". ``show`` gives what the student sees.
``mark`` replays an attempt and returns the score, so a Teacher page can check a
result file without trusting the score written in it.
"""

from fractions import Fraction
from functools import lru_cache
from itertools import combinations

from .board import Config
from .deduce import solve_without_guessing
from .game import Game
from .grid import hidden_cells, is_open, neighbours, sensors_in
from .noisy import Plant
from .probability import as_number, fault_probabilities
from .rng import SplitMix64, seed_number

MAX_MOVES = 1000
ITEMS = ("1", "2", "3", "4", "5", "6", "7", "8", "class")
LABS = ("logic", "prediction", "noisy", "algorithms")


def class_code(text):
    code = str(text or "PRACTICE").strip().upper()
    if not 1 <= len(code) <= 24 or not all(ch.isalnum() or ch in "-_" for ch in code):
        raise ValueError("a class code has 1 to 24 letters, digits, - or _")
    return code


def check_item(item):
    if item not in ITEMS:
        raise ValueError("no such level")
    return item


def check_percents(answers, count):
    if not isinstance(answers, list) or len(answers) != count:
        raise ValueError("wrong number of answers")
    for a in answers:
        if type(a) is not int or not 0 <= a <= 100:
            raise ValueError("an answer must be a whole percentage from 0 to 100")
    return answers


# --- Logic ---

# rows, cols, faults, seed, hardest rule. Found by tools/find_levels.py and tested.
LOGIC_LEVELS = {
    "1": (5, 5, 5, "L1-2", "single"),
    "2": (6, 6, 5, "L2-13", "single"),
    "3": (6, 6, 6, "L3-4", "pair"),
    "4": (7, 7, 9, "L4-1", "pair"),
    "5": (8, 8, 12, "L5-0", "pair"),
    "6": (6, 6, 7, "L6-66", "total"),
    "7": (7, 7, 10, "L7-0", "cases"),
    "8": (9, 9, 14, "L8-0", "cases"),
}


@lru_cache(64)
def logic_config(code, item):
    check_item(item)
    if item != "class":
        rows, cols, faults, seed, _ = LOGIC_LEVELS[item]
        return Config(rows, cols, faults, seed, (rows // 2, cols // 2))
    for n in range(500):
        config = Config(9, 9, 11, f"{class_code(code)}/LOGIC/{n}", (4, 4))
        if solve_without_guessing(Game(config)) in ("pair", "total", "cases"):
            return config
    raise ValueError("no fair board found for this class code")


def mark_logic(code, item, attempt):
    """100 for a win using only proven moves; less for guesses, hints and retries."""
    save, config = attempt["save"], logic_config(code, item)
    # Check the board and the number of moves before replaying anything.
    claimed = Config(*(save[k] for k in ("rows", "cols", "faults", "seed", "start")))
    if claimed != config:
        raise ValueError("this is not the board for this level")
    if len(save["moves"]) > MAX_MOVES:
        raise ValueError("too many moves")
    game = Game.load(save)
    hints, tries = attempt.get("hints", 0), attempt.get("tries", 1)
    if type(hints) is not int or type(tries) is not int or hints < 0 or tries < 1:
        raise ValueError("hints and tries must be whole numbers")
    again, guesses = Game(game.config), 0
    for kind, r, c in game.moves:
        if kind == "inspect":
            guesses += (r, c) not in proven_safe(again)
            again.inspect((r, c))
        else:
            again.flag((r, c))
    points = max(0, 100 - 15 * guesses - 5 * hints - 10 * (tries - 1))
    won = game.status == "won"
    return {
        "points": points if won else 0,
        "done": won,
        "guesses": guesses,
        "hints": hints,
        "tries": tries,
    }


def proven_safe(game):
    """Cells that must be healthy. The deduction engine finds exactly these (tested)."""
    chances = fault_probabilities(game.view(), game.config.faults)
    return {cell for cell, p in chances.items() if p == 0}


# --- Prediction ---

# picture, faults, cells to predict. "?" is hidden, a digit is a sensor reading.
PREDICTION_LEVELS = {
    "1": (["1?", "??"], 1, [(0, 1)]),
    "2": (["1???", "????"], 2, [(0, 1), (0, 3)]),
    "3": (["?2?", "???", "???"], 3, [(0, 0), (2, 1)]),
    "4": (["?1?1????????"], 2, [(0, 2), (0, 0), (0, 8)]),
    "5": (["?1?1????????"], 6, [(0, 2), (0, 0), (0, 8)]),
    "6": (["?????", "?1???", "?????"], 5, [(0, 0), (1, 4)]),
    "7": (["?????", "?2?1?", "?????"], 3, [(1, 2), (0, 0), (0, 4)]),
    "8": (["?????", "?1?2?", "?????", "?1???", "?????"], 5, [(0, 4), (1, 2), (3, 2), (4, 4)]),
}


def read_picture(rows):
    return [[int(ch) if ch.isdigit() else None for ch in row] for row in rows]


def naive_guess(view, faults, cell):
    """The common shortcut: reading divided by hidden neighbours, averaged."""
    rates = [Fraction(v, len(cells)) for _, v, cells in sensors_in(view) if cell in cells]
    if rates:
        return sum(rates) / len(rates)
    return Fraction(faults, len(hidden_cells(view)))


def draw_layout(view, faults, seed):
    """Pick one layout that fits the readings, each equally likely."""
    rows, cols = len(view), len(view[0])
    sensors = [
        (view[r][c], neighbours(rows, cols, (r, c)))
        for r in range(rows)
        for c in range(cols)
        if is_open(view[r][c])
    ]
    fits = [
        set(layout)
        for layout in combinations(hidden_cells(view), faults)
        if all(sum(n in layout for n in near) == v for v, near in sensors)
    ]
    return fits[SplitMix64(seed_number(seed)).below(len(fits))]


@lru_cache(64)
def prediction_position(code, item):
    """Return (view, faults, targets, faulty cells)."""
    check_item(item)
    code = class_code(code)
    if item != "class":
        picture, faults, targets = PREDICTION_LEVELS[item]
        view = read_picture(picture)
        return view, faults, targets, draw_layout(view, faults, f"{code}/PREDICT/{item}")
    for n in range(500):
        # Which board is used depends only on what can be seen, so the hidden part stays fair.
        game = Game(Config(9, 9, 12, f"{code}/PREDICT/{n}", (4, 4)))
        while game.status == "playing" and (safe := proven_safe(game)):
            for cell in sorted(safe):
                game.inspect(cell)
        if game.status != "playing":
            continue
        chances = fault_probabilities(game.view(), 12)
        unsure = [c for c in sorted(chances) if 0 < chances[c] < 1]
        if len(unsure) < 12:
            continue
        near = [c for c in unsure if any(c in cells for _, _, cells in sensors_in(game.view()))]
        rng = SplitMix64(seed_number(f"{code}/TARGETS"))
        targets = sorted(rng.sample(near if len(near) >= 10 else unsure, 10))
        return game.view(), 12, targets, set(game.board.faults)
    raise ValueError("no fair board found for this class code")


def forecast_score(answers, chances, outcomes):
    """Compare percentages with the exact chance and with what really happened."""
    rows = []
    for a, p, fault in zip(answers, chances, outcomes):
        guess = Fraction(a, 100)
        rows.append(
            {
                "answer": a,
                "exact": as_number(p),
                "fault": bool(fault),
                "brier": float((guess - int(bool(fault))) ** 2),
                "gap": float(abs(guess - p)),
            }
        )
    gap = sum(r["gap"] for r in rows) / len(rows)
    return {
        "rows": rows,
        "brier": sum(r["brier"] for r in rows) / len(rows),
        "gap": gap,
        # 0 to 100: full marks for the exact chance, none for being 50 points out
        "points": round(max(0.0, 1 - gap / 0.5) * 100),
        "done": True,
    }


def calibration(pairs):
    """Group (percentage, happened) pairs into bands of 20 for a calibration chart."""
    bands = []
    for low in range(0, 100, 20):
        here = [(a, f) for a, f in pairs if low <= a < low + 20 or (a == 100 and low == 80)]
        if here:
            bands.append(
                {
                    "low": low,
                    "high": low + 20,
                    "count": len(here),
                    "said": sum(a for a, _ in here) / len(here),
                    "happened": 100 * sum(bool(f) for _, f in here) / len(here),
                }
            )
    return bands


def mark_prediction(code, item, attempt):
    view, faults, targets, layout = prediction_position(code, item)
    answers = check_percents(attempt.get("answers"), len(targets))
    chances = fault_probabilities(view, faults)
    return forecast_score(answers, [chances[t] for t in targets], [t in layout for t in targets])


# --- Noisy sensor ---

# picture ("s" sensor, "?" hidden), faults, noise, stuck, repeat budget, targets,
# first readings the plant must show (so the story holds; the maths allows for it)
NOISY_LEVELS = {
    "1": (["?s????"], 2, "0", "0", 0, [(0, 0), (0, 4)], {(0, 1): 1}),
    "2": (["s??????????"], 1, "1/10", "0", 0, [(0, 1)], {(0, 0): 1}),
    "3": (["s??????????"], 1, "1/10", "0", 3, [(0, 1)], {(0, 0): 1}),
    "4": (["s?s???????"], 2, "1/5", "0", 2, [(0, 1), (0, 3)], {}),
    "5": (["s????", "s????"], 2, "1/5", "0", 2, [(0, 1), (0, 4)], {(0, 0): 0, (1, 0): 1}),
    "6": (["s??s??s??s??s??"], 1, "1/10", "0", 3, [(0, 2), (0, 8), (0, 13)], {(0, 3): 1, (0, 9): 1}),
    "7": (["s??????????"], 1, "0", "3/10", 3, [(0, 1)], {(0, 0): 1}),
    "8": (["?s??", "??s?", "s???", "??s?"], 3, "1/10", "1/10", 4, [(0, 0), (1, 1), (2, 3)], {}),
}
NOISY_CLASS = (
    ["?s??s", "???s?", "s????", "??s??"], 4, "3/20", "1/10", 4,
    [(0, 0), (0, 3), (1, 1), (1, 4), (3, 1)], {},
)


def noisy_plant(code, item):
    """Return (plant, repeat budget, targets)."""
    check_item(item)
    level = NOISY_CLASS if item == "class" else NOISY_LEVELS[item]
    picture, faults, noise, stuck, budget, targets, first = level
    sensors = [(r, c) for r, row in enumerate(picture) for c, ch in enumerate(row) if ch == "s"]
    for n in range(5000):
        seed = f"{class_code(code)}/NOISY/{item}/{n}"
        plant = Plant(len(picture), len(picture[0]), faults, sensors, seed, noise, stuck)
        if all(plant.read(cell, 0) == value for cell, value in first.items()):
            return plant, budget, targets
    raise ValueError("no plant fits this story")


def check_repeats(plant, budget, repeats):
    if not isinstance(repeats, list) or len(repeats) > budget:
        raise ValueError("too many repeat readings")
    cells = [tuple(c) if isinstance(c, (list, tuple)) else c for c in repeats]
    if any(c not in plant.sensors for c in cells):
        raise ValueError("only a sensor can be read")
    return cells


def mark_noisy(code, item, attempt):
    plant, budget, targets = noisy_plant(code, item)
    repeats = check_repeats(plant, budget, attempt.get("repeats", []))
    answers = check_percents(attempt.get("answers"), len(targets))
    chances = plant.probabilities(plant.readings(repeats))
    score = forecast_score(answers, [chances[t] for t in targets], [t in plant.faults for t in targets])
    return {**score, "repeats": len(repeats)}


# --- Algorithms: code can't be replayed safely on the Teacher page ---


def mark_algorithms(code, item, attempt):
    """Records what the student's own page reported. Not checked by re-running."""
    check_item(item)
    text = attempt.get("code")
    if not isinstance(text, str) or len(text) > 20_000:
        raise ValueError("code must be text of at most 20,000 characters")
    if item == "class":
        wins, games = attempt.get("wins"), attempt.get("games")
        if type(wins) is not int or type(games) is not int or not 0 <= wins <= games <= 1000 or not games:
            raise ValueError("wins and games must be whole numbers")
        return {"points": round(100 * wins / games), "done": True, "wins": wins, "games": games, "unchecked": True}
    passed = attempt.get("passed") is True
    return {"points": 100 if passed else 0, "done": passed, "unchecked": True}


MARKERS = {
    "logic": mark_logic,
    "prediction": mark_prediction,
    "noisy": mark_noisy,
    "algorithms": mark_algorithms,
}


def mark(lab, code, item, attempt):
    if lab not in MARKERS:
        raise ValueError("no such lab")
    if not isinstance(attempt, dict):
        raise ValueError("a broken attempt")
    try:
        return MARKERS[lab](code, item, attempt)
    except (KeyError, TypeError, AttributeError, OverflowError) as err:
        raise ValueError("a broken attempt") from err


# --- what the student sees ---


def show(lab, code, item):
    check_item(item)
    if lab == "logic":
        config = logic_config(code, item)
        rule = LOGIC_LEVELS[item][4] if item in LOGIC_LEVELS else None
        return {"save": Game(config).save(), "rule": rule}
    if lab == "prediction":
        view, faults, targets, _ = prediction_position(code, item)
        return {"view": view, "faults": faults, "targets": targets}
    if lab == "noisy":
        plant, budget, targets = noisy_plant(code, item)
        return {
            "rows": plant.rows,
            "cols": plant.cols,
            "faults": plant.count,
            "noise": float(plant.noise),
            "stuck": float(plant.stuck),
            "budget": budget,
            "targets": targets,
            "readings": show_readings(plant, []),
        }
    raise ValueError("no such lab")


def show_readings(plant, repeats):
    return [[list(c), values] for c, values in plant.readings(repeats).items()]
