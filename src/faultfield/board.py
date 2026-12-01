"""The hidden truth: which stations are faulty, and what each sensor reads."""

from dataclasses import dataclass

from .rng import SplitMix64, seed_number

MAX_SIDE = 100


def _whole(value, name, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be a whole number from {low} to {high}")
    return value


def neighbours(rows, cols, cell):
    """The up to 8 cells that touch this one."""
    r, c = cell
    return [
        (nr, nc)
        for nr in range(max(0, r - 1), min(rows, r + 2))
        for nc in range(max(0, c - 1), min(cols, c + 2))
        if (nr, nc) != cell
    ]


@dataclass(frozen=True)
class Config:
    """Everything needed to rebuild a board.

    ``start`` is the cell opened for everyone in a class puzzle. Without it, the
    board is made at the first inspection, so it also depends on that choice.
    """

    rows: int
    cols: int
    faults: int
    seed: str
    start: tuple | None = None

    def __post_init__(self):
        _whole(self.rows, "rows", 1, MAX_SIDE)
        _whole(self.cols, "cols", 1, MAX_SIDE)
        _whole(self.faults, "faults", 0, self.rows * self.cols - 1)
        if not isinstance(self.seed, str):
            raise ValueError("seed must be text")
        seed_number(self.seed)  # raises if empty
        if self.start is not None:
            object.__setattr__(self, "start", self.check_cell(self.start))

    def check_cell(self, cell):
        """Return the cell as (row, col), or raise ValueError if it isn't on the board."""
        try:
            r, c = cell
        except (TypeError, ValueError):
            raise ValueError("a cell must be (row, col)") from None
        return _whole(r, "row", 0, self.rows - 1), _whole(c, "col", 0, self.cols - 1)

    def cells(self):
        return [(r, c) for r in range(self.rows) for c in range(self.cols)]


@dataclass(frozen=True)
class Board:
    rows: int
    cols: int
    faults: frozenset

    def neighbours(self, cell):
        return neighbours(self.rows, self.cols, cell)

    def reading(self, cell):
        """How many faults touch this cell."""
        return sum(n in self.faults for n in self.neighbours(cell))


def make_board(config, first):
    """Build the board for a seed so that the first inspected cell is safe.

    The cells around it are safe too when there is room, so the first inspection
    opens an area. Every layout of faults outside the safe zone is equally likely;
    the probability labs rely on that.
    """
    first = config.check_cell(first)
    zone = {first, *neighbours(config.rows, config.cols, first)}
    if config.rows * config.cols - len(zone) < config.faults:
        zone = {first}
    free = [cell for cell in config.cells() if cell not in zone]
    rng = SplitMix64(seed_number(config.seed))
    return Board(config.rows, config.cols, frozenset(rng.sample(free, config.faults)))
