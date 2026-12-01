"""The rules: inspect, flag, win, lose, save and load. No screen code, no clock."""

from collections import deque

from .board import Config, make_board

READY, PLAYING, WON, LOST = "ready", "playing", "won", "lost"
SAVE_FORMAT = 1


class Game:
    """One attempt at one board.

    ``inspect`` and ``flag`` return True if they changed anything. Only moves that
    did are kept in ``moves``, so a saved game can be replayed and checked.
    """

    def __init__(self, config):
        self.config = config
        self.board = None
        self.opened = set()
        self.flags = set()
        self.moves = []
        self.status = READY
        if config.start is not None:
            self._begin(config.start)
            self._open(config.start)

    def restart(self):
        """A fresh attempt at the same size, fault count and seed."""
        return Game(self.config)

    @property
    def faults_left(self):
        """Faults minus flags. Below zero means too many flags."""
        return self.config.faults - len(self.flags)

    def inspect(self, cell):
        cell = self.config.check_cell(cell)
        if self.status in (WON, LOST) or cell in self.opened or cell in self.flags:
            return False
        if self.board is None:
            self._begin(cell)
        self.moves.append(("inspect", *cell))
        if cell in self.board.faults:
            self.status = LOST
        else:
            self._open(cell)
        return True

    def flag(self, cell):
        """Put a flag on a hidden cell, or take it off. Not before the first inspection."""
        cell = self.config.check_cell(cell)
        if self.status != PLAYING or cell in self.opened:
            return False
        self.moves.append(("flag", *cell))
        self.flags ^= {cell}
        return True

    def view(self):
        """What the player may see: a reading, "flag", or None for hidden."""
        return [
            [
                self.board.reading((r, c))
                if (r, c) in self.opened
                else "flag"
                if (r, c) in self.flags
                else None
                for c in range(self.config.cols)
            ]
            for r in range(self.config.rows)
        ]

    def _begin(self, cell):
        self.board = make_board(self.config, cell)
        self.status = PLAYING

    def _open(self, cell):
        """Open a safe cell, spreading from cells that read 0.

        Uses a queue, not recursion, so a large empty area can't overflow the stack.
        Flagged cells stay closed.
        """
        self.opened.add(cell)
        queue = deque([cell])
        while queue:
            here = queue.popleft()
            if self.board.reading(here):
                continue
            for n in self.board.neighbours(here):
                if n not in self.opened and n not in self.flags:
                    self.opened.add(n)
                    queue.append(n)
        total = self.config.rows * self.config.cols
        if len(self.opened) == total - self.config.faults:
            self.status = WON

    def save(self):
        """Plain data, ready for json.dumps."""
        c = self.config
        return {
            "format": SAVE_FORMAT,
            "rows": c.rows,
            "cols": c.cols,
            "faults": c.faults,
            "seed": c.seed,
            "start": None if c.start is None else list(c.start),
            "moves": [list(m) for m in self.moves],
        }

    @classmethod
    def load(cls, data):
        """Rebuild a game by replaying its moves. Raises ValueError if they don't fit."""
        if not isinstance(data, dict) or data.get("format") != SAVE_FORMAT:
            raise ValueError("not a FaultField save")
        try:
            config = Config(*(data[k] for k in ("rows", "cols", "faults", "seed", "start")))
            moves = data["moves"]
        except KeyError as err:
            raise ValueError(f"save is missing {err}") from None
        if not isinstance(moves, list):
            raise ValueError("moves must be a list")
        game = cls(config)
        for number, move in enumerate(moves, 1):
            if not isinstance(move, (list, tuple)) or len(move) != 3:
                raise ValueError(f"move {number} is broken")
            kind, *cell = move
            if kind not in ("inspect", "flag"):
                raise ValueError(f"move {number} is broken")
            if not (game.inspect(cell) if kind == "inspect" else game.flag(cell)):
                raise ValueError(f"move {number} is not possible here")
        return game
