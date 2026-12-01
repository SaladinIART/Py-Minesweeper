"""Sensors that can be wrong, and exact Bayesian answers about the faults.

A station that has been opened holds a sensor. Let t be the true number of faults
among the n hidden stations it touches.

- Noise: with probability ``noise`` one reading is off by 1. It goes up or down
  equally often, or the only way it can if t is 0 or n. Every reading is a fresh try.
- Stuck: with probability ``stuck`` a sensor is broken. It shows one value, picked
  evenly from 0 to n when it broke, every time.
"""

from fractions import Fraction
from math import lcm

from .grid import neighbours
from .probability import solve
from .rng import SplitMix64, seed_number


def reading_chance(value, true, n, noise):
    """Chance that a working sensor shows ``value``."""
    if value == true:
        return 1 - noise
    if abs(value - true) != 1 or not 0 <= value <= n:
        return Fraction(0)
    return noise if true in (0, n) else noise / 2


def sensor_chance(values, true, n, noise, stuck):
    """Chance of this whole list of readings from one sensor."""
    working = 1 - stuck
    for value in values:
        working *= reading_chance(value, true, n, noise)
    same = len(set(values)) == 1 and 0 <= values[0] <= n
    return working + (Fraction(stuck, n + 1) if same else 0)


def noisy_probabilities(rows, cols, faults, readings, noise=0, stuck=0):
    """Exact chance of a fault in each hidden cell.

    ``readings`` maps each opened cell to the list of readings taken there.
    """
    noise, stuck = Fraction(noise), Fraction(stuck)
    if not (0 <= noise < 1 and 0 <= stuck < 1):
        raise ValueError("noise and stuck must be from 0 up to 1")
    hidden = [(r, c) for r in range(rows) for c in range(cols) if (r, c) not in readings]
    sensors = []
    for cell, values in readings.items():
        cells = {x for x in neighbours(rows, cols, cell) if x not in readings}
        n = len(cells)
        if not values or not n:
            continue  # an unread sensor, or one with nothing to see, tells us nothing
        chances = {t: sensor_chance(values, t, n, noise, stuck) for t in range(n + 1)}
        scale = lcm(*(Fraction(p).denominator for p in chances.values()))
        sensors.append((cells, {t: int(p * scale) for t, p in chances.items() if p}))
    return solve(hidden, sensors, faults)


class Plant:
    """A hidden layout with sensors that answer when read.

    Everything follows from the seed, so every student in a class sees the same plant
    and the same readings, in any order they take them.
    """

    def __init__(self, rows, cols, faults, sensors, seed, noise=0, stuck=0):
        self.rows, self.cols, self.count = rows, cols, faults
        self.noise, self.stuck = Fraction(noise), Fraction(stuck)
        self.sensors, self.seed = list(sensors), seed
        self.hidden = [
            (r, c) for r in range(rows) for c in range(cols) if (r, c) not in set(sensors)
        ]
        self.faults = set(self._stream("layout").sample(self.hidden, faults))

    def _stream(self, label):
        return SplitMix64(seed_number(f"{self.seed}/{label}"))

    def _happens(self, rng, chance):
        return rng.below(chance.denominator) < chance.numerator

    def read(self, cell, number):
        """Reading number 0, 1, 2 ... of one sensor."""
        near = [x for x in neighbours(self.rows, self.cols, cell) if x in set(self.hidden)]
        true, n = sum(x in self.faults for x in near), len(near)
        rng = self._stream(f"stuck/{cell}")
        if self._happens(rng, self.stuck):
            return rng.below(n + 1)
        rng = self._stream(f"read/{cell}/{number}")
        if n and self._happens(rng, self.noise):
            if true == 0:
                return 1
            return true - 1 if true == n else true + 1 - 2 * rng.below(2)
        return true

    def readings(self, repeats=()):
        """One reading of every sensor, plus one more for each cell in ``repeats``."""
        out = {cell: [self.read(cell, 0)] for cell in self.sensors}
        for cell in repeats:
            out[cell].append(self.read(cell, len(out[cell])))
        return out

    def probabilities(self, readings):
        return noisy_probabilities(
            self.rows, self.cols, self.count, readings, self.noise, self.stuck
        )
