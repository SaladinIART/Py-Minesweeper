"""Find Logic lab seeds whose hardest needed rule is the one the level teaches."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from faultfield.board import Config  # noqa: E402
from faultfield.deduce import solve_without_guessing  # noqa: E402
from faultfield.game import Game  # noqa: E402
from faultfield.labs import LOGIC_LEVELS  # noqa: E402

for item, (rows, cols, faults, _, rule) in LOGIC_LEVELS.items():
    for n in range(20000):
        seed = f"L{item}-{n}"
        game = Game(Config(rows, cols, faults, seed, (rows // 2, cols // 2)))
        if len(game.opened) > rows * cols * 3 // 5:
            continue  # too much given away
        if solve_without_guessing(game) == rule:
            print(f'    "{item}": ({rows}, {cols}, {faults}, "{seed}", "{rule}"),')
            break
    else:
        print("none found for", item)
