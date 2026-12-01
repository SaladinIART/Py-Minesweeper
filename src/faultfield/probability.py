"""Exact fault probabilities, by counting every layout that fits the readings.

Listing the layouts one by one would be hopeless: an Expert board has more than
10**100 of them. Three ideas make the count quick and still exact:

1. Hidden cells touched by exactly the same sensors are interchangeable: a *box*.
   Choosing k faults inside a box of n cells can be done in C(n, k) ways.
2. Sensors that share no cells are independent: separate *components*.
3. Inside a component we visit one box at a time and remember only the running
   total of the sensors not finished yet. Partial layouts with the same running
   totals can be counted together.

Each sensor brings a *factor*: a dict of weight for each possible true count. A
perfect sensor reading 2 is {2: 1}. A noisy sensor has several entries.
"""

from fractions import Fraction
from math import comb

from .grid import hidden_cells, sensors_in

WORK_LIMIT = 250_000  # about 2 s in the browser on the 2026 development PC


class TooLarge(ValueError):
    """The exact answer would take too long. We say so instead of estimating."""


class Impossible(ValueError):
    """No layout of faults fits these readings."""


def fault_probabilities(view, faults, work_limit=WORK_LIMIT):
    """Return {hidden cell: Fraction} for perfect sensors."""
    sensors = [(set(cells), {reading: 1}) for _, reading, cells in sensors_in(view)]
    return solve(hidden_cells(view), sensors, faults, work_limit)


def solve(hidden, sensors, faults, work_limit=WORK_LIMIT):
    """Exact probability of a fault in each hidden cell.

    ``sensors`` is a list of (set of hidden cells touched, factor). ``faults`` is the
    number of faults among all hidden cells. None means any number, with every layout
    counted once; then cells that no sensor touches are left out of the answer.
    """
    constant = [f for cells, f in sensors if not cells]
    sensors = [(cells, f) for cells, f in sensors if cells]
    if not all(f.get(0) for f in constant):
        raise Impossible("the readings don't fit any layout")

    touched = {}
    for i, (cells, _) in enumerate(sensors):
        for cell in cells:
            touched.setdefault(cell, set()).add(i)
    boxes = {}
    for cell, ids in touched.items():
        boxes.setdefault(frozenset(ids), []).append(cell)
    free = [cell for cell in hidden if cell not in touched]

    budget = [work_limit]
    parts = [
        _count_component(names, boxes, [f for _, f in sensors], faults, budget)
        for names in _components(boxes)
    ]
    return _combine(parts, boxes, free, faults)


def _components(boxes):
    """Groups of boxes linked by shared sensors."""
    left, groups = set(boxes), []
    while left:
        group, seen = [], set()
        stack = [min(left, key=sorted)]
        left.remove(stack[0])
        while stack:
            box = stack.pop()
            group.append(box)
            seen |= box
            linked = [b for b in left if b & seen]
            left.difference_update(linked)
            stack.extend(linked)
        groups.append(group)
    return groups


def _visit_order(names):
    """Visit boxes so that few sensors are unfinished at any time."""
    left, order, active = set(names), [], set()
    while left:

        def cost(box):
            rest = left - {box}
            now = active | box
            return (len([s for s in now if any(s in b for b in rest)]), sorted(box))

        near = [b for b in left if b & active] or left
        box = min(near, key=cost)
        left.remove(box)
        order.append(box)
        active = {s for s in active | box if any(s in b for b in left)}
    return order


def _add(poly, other, shift=0, times=1):
    for n, ways in other.items():
        poly[n + shift] = poly.get(n + shift, 0) + ways * times


def _count_component(names, boxes, factors, faults, budget):
    """Count weighted layouts of one component.

    Returns (totals, per_box). ``totals[n]`` is the weight of all layouts with n
    faults. ``per_box[box][n]`` is the same, counting only layouts where one chosen
    cell of that box is faulty.
    """
    order = _visit_order(names)
    last = {}
    room_after = []
    for i, box in enumerate(order):
        for s in box:
            last[s] = i
    for i in range(len(order)):
        room_after.append(
            {s: sum(len(boxes[b]) for b in order[i + 1 :] if s in b) for s in last}
        )

    # forward[i] maps a state (running totals before box i) to {faults so far: weight}
    active = []
    forward = [{(): {0: 1}}]
    edges = []
    for i, box in enumerate(order):
        size = len(boxes[box])
        both = active + [s for s in sorted(box) if s not in active]
        keep = [s for s in both if last[s] > i]
        layer, out = {}, []
        for state, poly in forward[i].items():
            before = dict(zip(active, state))
            for k in range((size if faults is None else min(size, faults)) + 1):
                budget[0] -= 1 + len(poly)
                if budget[0] < 0:
                    raise TooLarge("this position is too large for an exact answer")
                now = {s: before.get(s, 0) + (k if s in box else 0) for s in both}
                weight = 1
                for s in both:
                    if last[s] == i:
                        weight *= factors[s].get(now[s], 0)
                    elif not any(
                        now[s] <= t <= now[s] + room_after[i][s] and w
                        for t, w in factors[s].items()
                    ):
                        weight = 0
                    if not weight:
                        break
                if not weight:
                    continue
                after = tuple(now[s] for s in keep)
                out.append((state, k, weight, after))
                _add(layer.setdefault(after, {}), poly, k, weight * comb(size, k))
        forward.append(layer)
        edges.append(out)
        active = keep

    if not forward[-1]:
        raise Impossible("the readings don't fit any layout")

    # Walk back the same way, so each box knows what can still follow it.
    per_box = {}
    backward = {(): {0: 1}}
    for i in range(len(order) - 1, -1, -1):
        size = len(boxes[order[i]])
        here, earlier = {}, {}
        for state, k, weight, after in edges[i]:
            later = backward.get(after)
            if not later:
                continue
            _add(earlier.setdefault(state, {}), later, k, weight * comb(size, k))
            if k:
                chosen = weight * comb(size - 1, k - 1)
                for n, ways in forward[i][state].items():
                    budget[0] -= len(later)
                    if budget[0] < 0:
                        raise TooLarge("this position is too large for an exact answer")
                    _add(here, later, n + k, ways * chosen)
        per_box[order[i]] = here
        backward = earlier
    return forward[-1][()], per_box


def _times(a, b):
    out = {}
    for n, ways in a.items():
        _add(out, b, n, ways)
    return out


def _combine(parts, boxes, free, faults):
    """Join the components and share out the faults that no sensor can see."""
    before = [{0: 1}]
    for totals, _ in parts:
        before.append(_times(before[-1], totals))
    after = [{0: 1}]
    for totals, _ in reversed(parts):
        after.append(_times(totals, after[-1]))
    after.reverse()

    def ways_free(n):
        if faults is None:
            return 1
        return comb(len(free), n) if 0 <= n <= len(free) else 0

    def left(n):
        return None if faults is None else faults - n

    everything = before[-1]
    total = sum(w * ways_free(left(n)) for n, w in everything.items())
    if not total:
        raise Impossible("the readings don't fit any layout")

    result = {}
    for i, (_, per_box) in enumerate(parts):
        others = _times(before[i], after[i + 1])
        rest = {}  # faults inside this component -> weight of everything outside it
        for n in {n for poly in per_box.values() for n in poly}:
            rest[n] = sum(w * ways_free(left(n + m)) for m, w in others.items())
        for box, poly in per_box.items():
            p = Fraction(sum(w * rest[n] for n, w in poly.items()), total)
            for cell in boxes[box]:
                result[cell] = p
    if free and faults is not None:
        hits = sum(w * ways_free(faults - n) * (faults - n) for n, w in everything.items())
        p = Fraction(hits, total * len(free))
        result.update((cell, p) for cell in free)
    return result


def as_number(p):
    """A fraction for display: numerator and denominator can be huge, so also a float."""
    return {"n": str(p.numerator), "d": str(p.denominator), "value": float(p)}
