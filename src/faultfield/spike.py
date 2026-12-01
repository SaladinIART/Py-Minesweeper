"""CP-1 spike: one small function to prove the engine runs in the browser.

CP-2 replaces this with the real board.
"""


def neighbour_counts(grid):
    """Return the sensor reading of each healthy cell; -1 marks a fault."""
    rows = len(grid)
    cols = len(grid[0]) if rows else 0
    out = []
    for r in range(rows):
        row = []
        for c in range(cols):
            if grid[r][c]:
                row.append(-1)
                continue
            row.append(
                sum(
                    bool(grid[nr][nc])
                    for nr in range(max(0, r - 1), min(rows, r + 2))
                    for nc in range(max(0, c - 1), min(cols, c + 2))
                )
            )
        out.append(row)
    return out
