"""Find moves that are certain, and say why in steps a student can follow.

Rules, easiest first:

- ``single``: one sensor settles its own neighbours.
- ``pair``: comparing two sensors settles the cells that only one of them touches.
- ``total``: the number of faults left settles everything.
- ``cases``: trying both options for a cell, only one fits.

``cases`` uses the exact probabilities, so nothing certain is ever missed.
"""

from dataclasses import dataclass

from .grid import hidden_cells, sensors_in
from .probability import TooLarge, fault_probabilities, solve

RULES = ("single", "pair", "total", "cases")


@dataclass(frozen=True)
class Step:
    rule: str
    safe: tuple  # cells proven healthy
    faulty: tuple  # cells proven faulty
    sensors: tuple  # opened cells whose readings were used
    uses_total: bool = False  # did it need the number of faults on the whole board?
    known: tuple = ()  # faults proven by earlier steps that this step relied on

    def as_data(self):
        data = {k: [list(c) for c in getattr(self, k)] for k in ("safe", "faulty", "sensors", "known")}
        return {"rule": self.rule, "usesTotal": self.uses_total, **data}


def deductions(view, faults, known=(), rules=RULES):
    """Every Step for this view, easiest first, each adding something new."""
    return list(each_deduction(view, faults, known, rules))


def each_deduction(view, faults, known=(), rules=RULES):
    """Like ``deductions``, but only works out the next step when asked.

    ``known`` is faults already proven. Later steps may rely on earlier ones.
    """
    facts = {cell: True for cell in known}
    while (step := _next_step(view, faults, facts, rules)) is not None:
        yield step
        facts.update(dict.fromkeys(step.safe, False))
        facts.update(dict.fromkeys(step.faulty, True))


def next_hint(view, faults):
    """The easiest first step, or None when no move is certain."""
    return _next_step(view, faults, {}, RULES)


def _next_step(view, faults, facts, rules):
    groups = []  # (sensor, unknown cells, faults still to find, faults relied on)
    for sensor, reading, cells in sensors_in(view):
        found = [c for c in cells if facts.get(c) is True]
        unknown = frozenset(c for c in cells if c not in facts)
        if unknown:
            groups.append((sensor, unknown, reading - len(found), found))
    if "single" in rules:
        for sensor, unknown, left, found in groups:
            if left in (0, len(unknown)):
                return _step("single", unknown, left, (sensor,), found)
    if "pair" in rules:
        for a, cells_a, left_a, found_a in groups:
            for b, cells_b, left_b, found_b in groups:
                only_a, only_b = cells_a - cells_b, cells_b - cells_a
                # a has so many more faults than b that all a's own cells are faulty
                if only_a | only_b and left_a - left_b == len(only_a) and cells_a & cells_b:
                    return Step(
                        "pair",
                        tuple(sorted(only_b)),
                        tuple(sorted(only_a)),
                        (a, b),
                        known=tuple(sorted({*found_a, *found_b})),
                    )
    unknown = [c for c in hidden_cells(view) if c not in facts]
    known = [c for c, fault in facts.items() if fault]
    left = faults - len(known)
    if "total" in rules and unknown and left in (0, len(unknown)):
        return _step("total", unknown, left, (), known, True)
    if "cases" in rules and unknown:
        return _cases(view, faults, facts)
    return None


def _step(rule, cells, left, sensors, known, uses_total=False):
    cells = tuple(sorted(cells))
    safe, faulty = ((), cells) if left else (cells, ())
    return Step(rule, safe, faulty, sensors, uses_total, tuple(sorted(known)))


def _cases(view, faults, facts):
    try:
        chances = fault_probabilities(view, faults)
    except TooLarge:
        return None
    certain = [c for c in sorted(chances) if c not in facts and chances[c] in (0, 1)]
    if not certain:
        return None
    cell = certain[0]
    sensors = [(s, r, set(cells)) for s, r, cells in sensors_in(view) if cells]
    hidden = hidden_cells(view)

    def settles(chosen, use_total):
        seen = [(c, {r: 1}) for _, r, c in chosen]
        try:
            return solve(hidden, seen, faults if use_total else None).get(cell) == chances[cell]
        except TooLarge:
            return False

    def distance(sensor):
        return max(abs(sensor[0][0] - cell[0]), abs(sensor[0][1] - cell[1]))

    # Start from the sensors close by, then drop each one the proof doesn't need, so the
    # student sees a short list.
    use_total = not settles(sensors, False)
    for reach in range(1, max(len(view), len(view[0])) + 1):
        needed = [s for s in sensors if distance(s) <= reach]
        if settles(needed, use_total):
            break
    else:
        needed = sensors
    trim = sorted(needed, key=distance, reverse=True) if len(needed) <= 16 else []
    for sensor in trim:  # with more sensors this takes seconds, and no one reads the list
        fewer = [s for s in needed if s is not sensor]
        if settles(fewer, use_total):
            needed = fewer
    used = tuple(sorted(s for s, _, _ in needed))
    if chances[cell]:
        return Step("cases", (), (cell,), used, use_total)
    return Step("cases", (cell,), (), used, use_total)


def solve_without_guessing(game, rules=RULES):
    """Play only certain moves. Returns the hardest rule needed, or None if stuck.

    The game must already have an opened area (a start cell). It is changed.
    """
    hardest = 0
    while game.status == "playing":
        for size in range(1, len(rules) + 1):
            safe = {
                cell
                for step in deductions(game.view(), game.config.faults, rules=rules[:size])
                for cell in step.safe
            }
            if safe:
                hardest = max(hardest, size - 1)
                break
        else:
            return None
        for cell in safe:
            game.inspect(cell)
    return rules[hardest] if game.status == "won" else None
