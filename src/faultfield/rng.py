"""A small random generator that gives the same numbers in every Python version.

Python's own ``random`` may change how it picks samples between versions, so a class
seed could give two students different boards. SplitMix64 is short enough to read in
a lesson. It is not for security.
"""

_MASK = (1 << 64) - 1


def seed_number(text):
    """Turn a class code such as "PUMP-7" into a 64-bit number (FNV-1a hash).

    Case and outer spaces don't matter, so a code copied off a whiteboard still works.
    """
    code = str(text).strip().upper()
    if not code:
        raise ValueError("the seed must not be empty")
    value = 0xCBF29CE484222325
    for byte in code.encode("utf-8"):
        value = ((value ^ byte) * 0x100000001B3) & _MASK
    return value


class SplitMix64:
    def __init__(self, seed):
        self._state = seed & _MASK

    def next(self):
        """Return the next whole number from 0 to 2**64 - 1."""
        self._state = (self._state + 0x9E3779B97F4A7C15) & _MASK
        z = self._state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _MASK
        return z ^ (z >> 31)

    def below(self, n):
        """Return a whole number from 0 to n - 1, each equally likely."""
        if n < 1:
            raise ValueError("n must be at least 1")
        limit = (1 << 64) - (1 << 64) % n  # drop the uneven tail
        while True:
            value = self.next()
            if value < limit:
                return value % n

    def sample(self, items, k):
        """Pick k different items; every set of k is equally likely."""
        pool = list(items)
        if not 0 <= k <= len(pool):
            raise ValueError("k must be between 0 and the number of items")
        for i in range(k):
            j = i + self.below(len(pool) - i)
            pool[i], pool[j] = pool[j], pool[i]
        return pool[:k]
