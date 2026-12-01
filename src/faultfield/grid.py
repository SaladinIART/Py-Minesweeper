"""Which cells touch which. Knows nothing about faults."""


def neighbours(rows, cols, cell):
    """The up to 8 cells that touch this one."""
    r, c = cell
    return [
        (nr, nc)
        for nr in range(max(0, r - 1), min(rows, r + 2))
        for nc in range(max(0, c - 1), min(cols, c + 2))
        if (nr, nc) != cell
    ]


def sensors_in(view):
    """Yield (cell, reading, hidden neighbours) for each opened cell with hidden neighbours.

    ``view`` is what the player sees: a number for an opened cell, anything else
    (None or "flag") for a hidden one. Flags are opinions, so they count as hidden.
    """
    rows, cols = len(view), len(view[0])
    for r in range(rows):
        for c in range(cols):
            if is_open(view[r][c]):
                hidden = [
                    (nr, nc)
                    for nr, nc in neighbours(rows, cols, (r, c))
                    if not is_open(view[nr][nc])
                ]
                yield (r, c), view[r][c], hidden


def is_open(value):
    return type(value) is int


def hidden_cells(view):
    return [
        (r, c) for r, row in enumerate(view) for c, v in enumerate(row) if not is_open(v)
    ]
