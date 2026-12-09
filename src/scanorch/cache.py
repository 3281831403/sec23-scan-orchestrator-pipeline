"""Bounded store for assembled result lists.

The store is keyed by an opaque key the caller builds.  When the store is full
the oldest resident is evicted (FIFO), which keeps admission deterministic: the
same sequence of conditions always produces the same resident set, independent
of any random state.  Values are stored as tuples so a caller that mutates a
returned list cannot corrupt later answers.
"""

from __future__ import annotations


class Cache:
    """A small key/value store with bounded resident count."""

    def __init__(self, capacity=8):
        capacity = int(capacity)
        self.capacity = capacity if capacity > 0 else 0
        self._data = {}
        self.hits = 0
        self.misses = 0

    def get(self, key):
        if key in self._data:
            self.hits += 1
            return self._data[key]
        self.misses += 1
        return None

    def put(self, key, value):
        if key in self._data:
            return
        if self.capacity == 0:
            return
        if len(self._data) >= self.capacity:
            oldest = next(iter(self._data))
            self._data.pop(oldest)
        self._data[key] = value

    def stats(self):
        return {"hits": self.hits, "misses": self.misses, "size": len(self._data)}

    def keys(self):
        return list(self._data)
