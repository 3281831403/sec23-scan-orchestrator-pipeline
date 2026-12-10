"""Bounded store for assembled result lists.

The store is keyed by an opaque key the caller builds.  When the store is full
the oldest resident is dropped so a burst of distinct conditions cannot grow
it without bound; evicting in insertion order keeps the behaviour fully
deterministic, which matters when summaries are compared run to run.  A
capacity of zero disables storage entirely while still counting misses.

Values are handed back exactly as they were stored.
"""

from __future__ import annotations


class Cache:
    """A small key/value store with bounded resident count."""

    def __init__(self, capacity=8):
        self.capacity = int(capacity)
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
        if self.capacity <= 0:
            return
        if key not in self._data:
            while len(self._data) >= self.capacity:
                self._data.pop(next(iter(self._data)))
        self._data[key] = value

    def stats(self):
        return {"hits": self.hits, "misses": self.misses, "size": len(self._data)}

    def keys(self):
        return sorted(self._data, key=repr)
