"""A fingerprint of many boards, to prove two Python versions build the same ones."""

import hashlib
import json

from .board import Config, make_board

# Changing this means every existing class seed gives a different board.
EXPECTED = "9dd8fd3a1c3e51b32b9b9e3a32b4d10ce3c98e1085a768af95f7c6be963ccf32"


def fingerprint():
    boards = []
    for rows, cols, faults in ((9, 9, 10), (16, 16, 40), (16, 30, 99), (2, 2, 3)):
        for n in range(25):
            config = Config(rows, cols, faults, f"CHECK-{n}")
            board = make_board(config, (n % rows, n % cols))
            boards.append(sorted(board.faults))
    return hashlib.sha256(json.dumps(boards).encode()).hexdigest()
