import json
import random
from collections import Counter
from itertools import combinations

import pytest

from faultfield.board import Config, make_board
from faultfield.game import LOST, PLAYING, READY, WON, Game
from faultfield.rng import SplitMix64, seed_number
from faultfield.selfcheck import EXPECTED, fingerprint

BEGINNER = Config(9, 9, 10, "PUMP-7")
EXPERT = Config(16, 30, 99, "PUMP-7")


def play(game, rng):
    """Random play until the game ends."""
    while game.status in (READY, PLAYING):
        cell = rng.randrange(game.config.rows), rng.randrange(game.config.cols)
        game.flag(cell) if rng.random() < 0.1 else game.inspect(cell)
    return game


def finish_safely(game, first=(0, 0)):
    game.inspect(first)
    for cell in game.config.cells():
        if cell not in game.board.faults:
            game.inspect(cell)
    return game


# --- random generator ---


def test_splitmix_matches_published_values():
    rng = SplitMix64(1234567)
    assert [rng.next() for _ in range(5)] == [
        6457827717110365317,
        3203168211198807973,
        9817491932198370423,
        4593380528125082431,
        16408922859458223821,
    ]


def test_fnv_matches_published_value():
    assert seed_number("A") == 0xAF63FC4C860222EC


def test_seed_ignores_case_and_outer_spaces():
    assert seed_number(" pump-7 ") == seed_number("PUMP-7") != seed_number("PUMP-8")


def test_every_sample_equally_likely():
    rng, n = SplitMix64(1), 60_000
    seen = Counter(frozenset(rng.sample(range(6), 3)) for _ in range(n))
    assert set(seen) == {frozenset(x) for x in combinations(range(6), 3)}
    expected = n / 20
    chi2 = sum((v - expected) ** 2 / expected for v in seen.values())
    assert chi2 < 43.8  # 19 degrees of freedom, 0.1 % level


# --- boards ---


def test_same_boards_in_every_python():
    assert fingerprint() == EXPECTED


def test_same_seed_same_board_and_other_seed_differs():
    a = make_board(EXPERT, (3, 4))
    assert a == make_board(EXPERT, (3, 4))
    assert a != make_board(Config(16, 30, 99, "PUMP-8"), (3, 4))


@pytest.mark.parametrize("config", [BEGINNER, EXPERT, Config(1, 1, 0, "x"), Config(2, 2, 3, "x")])
def test_first_inspection_is_safe_everywhere(config):
    for n in range(20):
        config = Config(config.rows, config.cols, config.faults, f"S{n}")
        for cell in config.cells():
            board = make_board(config, cell)
            assert cell not in board.faults
            assert len(board.faults) == config.faults


def test_first_inspection_opens_an_area_when_there_is_room():
    game = Game(BEGINNER)
    game.inspect((4, 4))
    assert len(game.opened) >= 9


def test_safe_zone_is_always_open_after_first_inspection():
    """So the unopened cells are a fair draw; CP-3 depends on it."""
    for rows, cols, faults in ((3, 3, 1), (3, 3, 8), (4, 4, 7), (4, 4, 8), (9, 9, 10)):
        for cell in Config(rows, cols, faults, "x").cells():
            config = Config(rows, cols, faults, "x")
            game = Game(config)
            game.inspect(cell)
            zone = {cell, *game.board.neighbours(cell)}
            if rows * cols - len(zone) < faults:
                zone = {cell}
            assert zone <= game.opened


def test_readings_match_the_definition():
    board = make_board(EXPERT, (0, 0))
    for r in range(16):
        for c in range(30):
            want = sum(
                (r + dr, c + dc) in board.faults
                for dr in (-1, 0, 1)
                for dc in (-1, 0, 1)
                if (dr, dc) != (0, 0)
            )
            assert board.reading((r, c)) == want


@pytest.mark.parametrize(
    "args",
    [
        (0, 9, 1, "x"),
        (9, 101, 1, "x"),
        (9, 9, 81, "x"),
        (9, 9, -1, "x"),
        (9, 9, 1.0, "x"),
        (9, True, 1, "x"),
        (9, 9, 1, "  "),
        (9, 9, 1, 7),
        (9, 9, 1, "x", (9, 0)),
        (9, 9, 1, "x", "ab"),
    ],
)
def test_bad_config_is_refused(args):
    with pytest.raises(ValueError):
        Config(*args)


@pytest.mark.parametrize("cell", [(-1, 0), (9, 0), (0, 9), (0,), None, (0, "1")])
def test_bad_cell_is_refused(cell):
    for action in (Game(BEGINNER).inspect, Game(BEGINNER).flag):
        with pytest.raises(ValueError):
            action(cell)


# --- rules ---


def test_class_puzzle_is_the_same_for_everyone():
    config = Config(9, 9, 10, "CLASS", (4, 4))
    a, b = Game(config), Game(config)
    assert a.status == PLAYING and a.view() == b.view()
    a.inspect((0, 0))
    b.inspect((8, 8))
    assert a.board == b.board


def test_win_and_lose():
    assert finish_safely(Game(BEGINNER)).status == WON
    game = Game(BEGINNER)
    game.inspect((0, 0))
    game.inspect(min(game.board.faults))
    assert game.status == LOST
    assert not game.inspect((8, 8)) and not game.flag((8, 8))


def test_view_never_shows_a_fault():
    rng = random.Random(3)
    for n in range(50):
        game = play(Game(Config(9, 9, 10, f"V{n}")), rng)
        view = game.view()
        for r, c in game.board.faults:
            assert view[r][c] in (None, "flag")


def test_flag_toggles_and_counts():
    game = Game(BEGINNER)
    assert not game.flag((0, 0))  # no board yet
    game.inspect((0, 0))
    cell = min(game.board.faults)
    assert game.flag(cell) and game.faults_left == 9
    assert game.flag(cell) and game.faults_left == 10


# --- one test for each legacy bug that the engine can have ---


def test_legacy_recursion_crash():
    game = Game(Config(100, 100, 0, "EMPTY"))
    game.inspect((50, 50))
    assert game.status == WON and len(game.opened) == 10_000


def test_legacy_first_click_could_lose():
    for n in range(500):
        game = Game(Config(9, 9, 10, f"F{n}"))
        game.inspect((0, 0))
        assert game.status != LOST


def test_legacy_flagged_cell_could_be_opened():
    game = Game(BEGINNER)
    game.inspect((0, 0))
    fault = min(game.board.faults)
    game.flag(fault)
    assert not game.inspect(fault) and game.status == PLAYING


def test_legacy_spreading_opened_flagged_cells():
    for n in range(200):
        game = Game(Config(9, 9, 5, f"P{n}"))
        game.inspect((0, 0))
        zeros = [
            c for c in game.config.cells()
            if c not in game.opened | game.board.faults and game.board.reading(c) == 0
        ]
        if zeros:
            near = next(
                (x for x in game.board.neighbours(zeros[0]) if x not in game.opened), None
            )
            assert near and game.flag(near)
            game.inspect(zeros[0])
            assert near not in game.opened
            return
    pytest.fail("no board with a second empty area")


def test_legacy_new_board_frozen_after_a_loss():
    game = Game(BEGINNER)
    game.inspect((0, 0))
    game.inspect(min(game.board.faults))
    fresh = Game(EXPERT)
    assert fresh.status == READY and fresh.inspect((0, 0))


def test_legacy_restart_lost_the_difficulty():
    game = play(Game(EXPERT), random.Random(1))
    again = game.restart()
    assert again.config == EXPERT and again.status == READY and not again.opened


def test_legacy_save_lost_opened_cells_and_board_size():
    rng = random.Random(5)
    for n in range(50):
        config = Config(8, 11, 12, f"L{n}", (2, 2) if n % 2 else None)
        game = play(Game(config), rng)
        back = Game.load(json.loads(json.dumps(game.save())))
        assert vars(back) == vars(game)
    unstarted = Game(BEGINNER)
    assert vars(Game.load(unstarted.save())) == vars(unstarted)


# --- broken or edited saves ---


def good_save():
    game = Game(BEGINNER)
    game.inspect((0, 0))
    return game.save()


@pytest.mark.parametrize(
    "change",
    [
        {"format": 2},
        {"rows": 5000},
        {"rows": "9"},
        {"seed": None},
        {"start": "here"},
        {"moves": None},
        {"moves": [["inspect", 0]]},
        {"moves": [["explode", 0, 0]]},
        {"moves": [["inspect", 0, 99]]},
        {"moves": [["inspect", 0, 0], ["inspect", 0, 0]]},
        {"moves": [["flag", 0, 0]]},
        {"moves": [[["x"], 0, 0]]},
    ],
)
def test_edited_save_is_refused(change):
    with pytest.raises(ValueError):
        Game.load({**good_save(), **change})


@pytest.mark.parametrize("data", [None, [], "x", {}, {"format": 1}])
def test_not_a_save(data):
    with pytest.raises(ValueError):
        Game.load(data)
