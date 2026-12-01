"""The engine reads the same numbers as the owner's three original scripts."""

import random
import runpy
from pathlib import Path

import pytest

from faultfield.board import Board

LEGACY = sorted((Path(__file__).parents[1] / "legacy").glob("*.py"))


def test_legacy_found():
    assert len(LEGACY) == 3


@pytest.mark.parametrize("path", LEGACY, ids=lambda p: p.name)
def test_matches_legacy(path):
    pytest.importorskip("tkinter")
    cls = runpy.run_path(str(path), run_name="legacy")["Minesweeper"]
    rng = random.Random(1)
    for _ in range(50):
        rows, cols = rng.randint(1, 12), rng.randint(1, 12)
        faults = {(r, c) for r in range(rows) for c in range(cols) if rng.random() < 0.2}
        old = cls.__new__(cls)  # skip the window
        old.rows, old.cols = rows, cols
        old.board = [[-1 if (r, c) in faults else 0 for c in range(cols)] for r in range(rows)]
        old.calculate_numbers()
        board = Board(rows, cols, frozenset(faults))
        assert old.board == [
            [-1 if (r, c) in faults else board.reading((r, c)) for c in range(cols)]
            for r in range(rows)
        ]
