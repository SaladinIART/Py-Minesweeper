"""One door between the web pages and the engine: JSON in, JSON out."""

import json

from . import labs, results
from .board import Config
from .deduce import each_deduction
from .game import LOST, WON, Game
from .probability import TooLarge, as_number, fault_probabilities


def game_state(game, changed=True):
    over = game.status in (WON, LOST)
    return {
        "save": game.save(),
        "view": game.view(),
        "status": game.status,
        "faultsLeft": game.faults_left,
        "changed": changed,
        "faults": sorted(map(list, game.board.faults)) if over else None,
    }


def game_new(rows, cols, faults, seed, start=None):
    return game_state(Game(Config(rows, cols, faults, seed, start)))


def game_load(save):
    return game_state(Game.load(save))


def game_move(save, kind, cell):
    game = Game.load(save)
    return game_state(game, game.inspect(cell) if kind == "inspect" else game.flag(cell))


def hint(save):
    """The easiest step that tells the player something new.

    A step whose faults are all flagged already is skipped, so hints move on.
    """
    game = Game.load(save)
    if game.status != "playing":
        return None
    for step in each_deduction(game.view(), game.config.faults):
        if step.safe or not game.flags.issuperset(step.faulty):
            return step.as_data()
    return None


def move_is_proven(save, cell):
    return tuple(cell) in labs.proven_safe(Game.load(save))


def chances(view, faults):
    return [[list(c), as_number(p)] for c, p in fault_probabilities(view, faults).items()]


def noisy_read(code, item, repeats):
    plant, budget, _ = labs.noisy_plant(code, item)
    return labs.show_readings(plant, labs.check_repeats(plant, budget, repeats))


def prediction_naive(code, item):
    view, faults, targets, _ = labs.prediction_position(code, item)
    return [float(labs.naive_guess(view, faults, t)) for t in targets]


# --- bot matches: the board stays on this side, only the view goes out ---

BOT_SIZE = (8, 8, 10)
BOT_GAMES = 30
_bot_game = None


def bot_config(code, number):
    rows, cols, faults = BOT_SIZE
    return Config(rows, cols, faults, f"{labs.class_code(code)}/BOT/{number}", (rows // 2, cols // 2))


def bot_open(code, number):
    global _bot_game
    _bot_game = Game(bot_config(code, number))
    return bot_view()


def bot_view():
    view = [[None if v == "flag" else v for v in row] for row in _bot_game.view()]
    return {"view": view, "faults": _bot_game.config.faults, "status": _bot_game.status}


def bot_step(cell):
    """A move that isn't a hidden cell on the board loses the game."""
    try:
        legal = _bot_game.inspect(cell)
    except ValueError:
        legal = False
    return {**bot_view(), "legal": legal}


def bot_baseline(code, name, games=BOT_GAMES):
    from .tasks import BOTS

    wins = 0
    for n in range(games):
        game = Game(bot_config(code, n))
        while game.status == "playing":
            game.inspect(BOTS[name](game.view(), game.config.faults))
        wins += game.status == WON
    return {"wins": wins, "games": games}


def results_check(texts):
    checked = [results.check(t) for t in texts]
    pairs = []
    for c in checked:
        for m in c["marks"].values():
            pairs += [(row["answer"], row["fault"]) for row in m.get("rows", [])]
    return {"files": checked, "csv": results.to_csv(checked), "calibration": labs.calibration(pairs)}


def calibration(pairs):
    return labs.calibration([tuple(p) for p in pairs])


OPS = {
    f.__name__: f
    for f in (
        game_new, game_load, game_move, hint, move_is_proven, chances, noisy_read,
        prediction_naive, bot_open, bot_step, bot_baseline, results_check, calibration,
    )
}
OPS.update(show=labs.show, mark=labs.mark, build=results.build, class_code=labs.class_code)


def call(op, args):
    try:
        data = {"ok": True, "data": OPS[op](*json.loads(args))}
    except TooLarge:
        data = {"ok": False, "error": "too-large"}
    except (ValueError, KeyError, TypeError, IndexError) as err:
        data = {"ok": False, "error": str(err)}
    return json.dumps(data)
