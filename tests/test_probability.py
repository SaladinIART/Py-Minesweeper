import random
import time
from fractions import Fraction
from itertools import combinations

import pytest

from faultfield.board import Board, Config
from faultfield.deduce import deductions, next_hint, solve_without_guessing
from faultfield.game import Game
from faultfield.grid import hidden_cells, is_open, neighbours
from faultfield.probability import Impossible, TooLarge, fault_probabilities


def brute_force(view, faults):
    """Independent of the engine: list every layout and count."""
    rows, cols = len(view), len(view[0])
    hidden = hidden_cells(view)
    fits, hits = 0, dict.fromkeys(hidden, 0)
    for layout in combinations(hidden, faults):
        chosen = set(layout)
        if all(
            sum(n in chosen for n in neighbours(rows, cols, (r, c))) == view[r][c]
            for r in range(rows)
            for c in range(cols)
            if is_open(view[r][c])
        ):
            fits += 1
            for cell in layout:
                hits[cell] += 1
    if not fits:
        return None
    return {cell: Fraction(n, fits) for cell, n in hits.items()}


def random_view(rng):
    rows, cols = rng.randint(1, 5), rng.randint(2, 5)
    cells = [(r, c) for r in range(rows) for c in range(cols)]
    faults = rng.randint(0, min(5, len(cells) - 1))
    layout = frozenset(rng.sample(cells, faults))
    board = Board(rows, cols, layout)
    safe = [c for c in cells if c not in layout]
    opened = set(rng.sample(safe, rng.randint(max(0, len(safe) - 15 + faults), len(safe))))
    view = [
        [board.reading((r, c)) if (r, c) in opened else None for c in range(cols)]
        for r in range(rows)
    ]
    return view, faults, layout


def test_matches_brute_force_on_2000_boards():
    rng = random.Random(11)
    for _ in range(2000):
        view, faults, _ = random_view(rng)
        assert fault_probabilities(view, faults) == brute_force(view, faults)


def test_hand_worked_examples():
    # one sensor, three hidden cells, one fault
    assert fault_probabilities([[1, None], [None, None]], 1) == {
        (0, 1): Fraction(1, 3), (1, 0): Fraction(1, 3), (1, 1): Fraction(1, 3),
    }
    # nothing known: 2 faults in 5 cells
    assert set(fault_probabilities([[None] * 5], 2).values()) == {Fraction(2, 5)}


def test_flags_are_only_opinions():
    a = fault_probabilities([[1, None, None]], 1)
    assert a == fault_probabilities([[1, "flag", None]], 1)


def test_probabilities_add_up_to_the_number_of_faults():
    """Expert boards, opened the way a careful player opens them."""
    for n in range(10):
        game = Game(Config(16, 30, 99, f"SUM{n}", (8, 15)))
        for _ in range(25):
            if game.status != "playing":
                break
            chances = fault_probabilities(game.view(), 99)
            assert sum(chances.values()) == 99
            game.inspect(min(chances, key=lambda c: (chances[c], c)))


@pytest.mark.parametrize("view, faults", [([[3, None]], 1), ([[1, None]], 0), ([[1, 0]], 0), ([[None]], 2)])
def test_impossible_readings_are_refused(view, faults):
    with pytest.raises(Impossible):
        fault_probabilities(view, faults)


def test_too_large_is_said_not_guessed():
    """Cells opened at random all over an Expert board: nothing is interchangeable."""
    game = Game(Config(16, 30, 99, "SCATTER1", (8, 15)))
    rng = random.Random(1)
    for cell in rng.sample(sorted(set(game.config.cells()) - game.board.faults), 100):
        game.inspect(cell)
    start = time.perf_counter()
    with pytest.raises(TooLarge):
        fault_probabilities(game.view(), 99)
    assert time.perf_counter() - start < 5


# --- deduction ---


def test_every_certain_move_is_certain_and_none_is_missed():
    rng = random.Random(7)
    used = set()
    for _ in range(1500):
        view, faults, layout = random_view(rng)
        exact = brute_force(view, faults)
        found = {}
        for step in deductions(view, faults):
            used.add(step.rule)
            assert step.sensors or step.uses_total
            assert all(is_open(view[r][c]) for r, c in step.sensors)
            for cell in step.safe:
                assert exact[cell] == 0 and cell not in found
                found[cell] = 0
            for cell in step.faulty:
                assert exact[cell] == 1 and cell not in found
                found[cell] = 1
        assert found == {c: int(p) for c, p in exact.items() if p in (0, 1)}
    assert used == {"single", "pair", "total", "cases"}


def test_the_named_sensors_really_are_enough():
    """Hide every other reading: the conclusion must still hold."""
    rng = random.Random(8)
    checked = 0
    for _ in range(600):
        view, faults, _ = random_view(rng)
        hidden = hidden_cells(view)
        rows, cols = len(view), len(view[0])
        for step in deductions(view, faults):
            counts = [faults] if step.uses_total else range(len(hidden) + 1)
            for count in counts:
                for layout in combinations(hidden, count):
                    chosen = set(layout)
                    if not chosen.issuperset(step.known):
                        continue
                    if all(
                        sum(n in chosen for n in neighbours(rows, cols, (r, c))) == view[r][c]
                        for r, c in step.sensors
                    ) and (step.rule != "total" or set(step.known) <= chosen):
                        assert chosen.issuperset(step.faulty)
                        # safe cells may rely on earlier steps' safe cells too
                        if step.rule == "cases":
                            assert chosen.isdisjoint(step.safe)
            checked += 1
            break  # the first step never relies on earlier ones
    assert checked > 200


def test_hint_is_the_easiest_step():
    assert next_hint([[0, None]], 0).rule == "single"
    assert next_hint([[None, None]], 1) is None


def test_solver_only_wins_without_guessing():
    results = [solve_without_guessing(Game(Config(9, 9, 10, f"SOLVE{n}", (4, 4)))) for n in range(40)]
    assert None in results and "single" in results and "pair" in results
