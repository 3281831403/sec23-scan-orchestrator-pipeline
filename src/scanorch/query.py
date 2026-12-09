"""Condition validation and hit assembly.

A condition carries a term, a level floor and a limit.  Validation is strict:
the term must be a non-empty lowercase string, the floor a known level name and
the limit a real integer (booleans are rejected) in ``1..LIMIT_MAX`` with no
extra keys.  A rejected condition is reported as ``{"ok": False}`` by the entry
point without touching counters, cache or meter.

Assembly walks the token postings, keeps the records whose rank clears the
floor, sorts newest first (id breaks ties) and only then trims to the limit.
One unit is charged per candidate examined on a cache miss; a cache hit is
free so repeated questions stay well under the warm-run budget.  Returned lists
are fresh objects and stored answers are tuples, so caller mutation can never
reach the cache.
"""

from __future__ import annotations

from . import Meter
from .index import TIERS

LIMIT_MAX = 50
_FLOOR_KEY = "min_priority"
_RANK = {name: position for position, name in enumerate(TIERS)}
_SPEC_KEYS = frozenset(("term", _FLOOR_KEY, "limit"))


def validate(spec):
    """Return ``(ok, reason)`` for a condition."""
    if not isinstance(spec, dict) or set(spec) != _SPEC_KEYS:
        return False, "bad_spec"
    term = spec["term"]
    if not isinstance(term, str) or not term:
        return False, "bad_term"
    if term != term.lower():
        return False, "bad_term"
    level = spec[_FLOOR_KEY]
    if not isinstance(level, str) or level not in _RANK:
        return False, "bad_level"
    limit = spec["limit"]
    if isinstance(limit, bool) or not isinstance(limit, int):
        return False, "bad_limit"
    if not 1 <= limit <= LIMIT_MAX:
        return False, "bad_limit"
    return True, ""


def _materialise(chosen, targets):
    return [
        {
            "id": _id,
            "ts": ts,
            "tier": TIERS[rank],
            "target": targets[target_slot],
        }
        for _id, ts, rank, target_slot in chosen
    ]


def run(index, cache, spec, meter=None):
    """Assemble the hits for an already validated condition."""
    meter = meter if meter is not None else Meter()
    term = spec["term"]
    limit = spec["limit"]
    floor = _RANK[spec[_FLOOR_KEY]]
    key = (term, floor, limit)

    cached = cache.get(key)
    if cached is not None:
        return _materialise(cached, index["targets"])

    targets = index["targets"]
    records = index["records"]
    ranks = index["ranks"]
    candidates = []
    for rid in index["postings"].get(term, ()):  # tuple: never stored/aliased
        meter.charge(1)
        if ranks[rid] >= floor:
            candidates.append(records[rid])
    candidates.sort(key=lambda record: (-record[1], record[0]))
    chosen = tuple(
        (_id, ts, rank, target_slot)
        for _id, ts, rank, target_slot, _message in candidates[:limit]
    )
    cache.put(key, chosen)
    return _materialise(chosen, targets)
