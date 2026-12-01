import random
import runpy
from pathlib import Path

import pytest

from faultfield.spike import neighbour_counts

LEGACY = sorted((Path(__file__).parents[1] / "legacy").glob("*.py"))


def test_known_board():
    assert neighbour_counts([[1, 0, 0], [0, 0, 0], [0, 0, 1]]) == [
        [-1, 1, 0],
        [1, 2, 1],
        [0, 1, -1],
    ]


def test_empty_board():
    assert neighbour_counts([]) == []


def test_legacy_found():
    assert len(LEGACY) == 3


@pytest.mark.parametrize("path", LEGACY, ids=lambda p: p.name)
def test_matches_legacy(path):
    pytest.importorskip("tkinter")
    cls = runpy.run_path(str(path), run_name="legacy")["Minesweeper"]
    rng = random.Random(1)
    for _ in range(50):
        rows, cols = rng.randint(1, 12), rng.randint(1, 12)
        grid = [[rng.random() < 0.2 for _ in range(cols)] for _ in range(rows)]
        old = cls.__new__(cls)  # skip the window
        old.rows, old.cols = rows, cols
        old.board = [[-1 if x else 0 for x in row] for row in grid]
        old.calculate_numbers()
        assert neighbour_counts(grid) == old.board
