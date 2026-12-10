"""Condition validation and hit assembly.

A condition carries exactly three keys: a term, a level name and a limit.
Validation is strict because anything malformed must be turned away before it
can touch the run counters: the term must be a single lowercase alphanumeric
word (the shape tokens are stored in), the level must be one of p5..p1, and
the limit must be an integer between 1 and LIMIT_MAX.

Assembly answers from the inverted index: only the records on the term's
posting list are touched, one unit charged per candidate.  The result is
filtered by the level floor, ordered newest first, trimmed to the limit, and
then cached under the full (term, level, limit) key.  Callers always receive
fresh copies, so mutating a returned list never poisons later answers.
"""

from __future__ import annotations

import re

from . import Meter
from .index import tier_rank

TIERS = ('p5', 'p4', 'p3', 'p2', 'p1')
LIMIT_MAX = 50

_SPEC_KEYS = frozenset({"term", "min_priority", "limit"})
_TERM = re.compile(r"[a-z0-9]+\Z")


def validate(spec):
    """Return ``(ok, reason)`` for a condition."""
    if not isinstance(spec, dict):
        return False, "bad_spec"
    if frozenset(spec) != _SPEC_KEYS:
        return False, "bad_spec"
    term = spec["term"]
    if not isinstance(term, str) or not _TERM.match(term):
        return False, "bad_term"
    level = spec["min_priority"]
    if not isinstance(level, str) or level not in TIERS:
        return False, "bad_level"
    limit = spec["limit"]
    if isinstance(limit, bool) or not isinstance(limit, int):
        return False, "bad_limit"
    if not 1 <= limit <= LIMIT_MAX:
        return False, "bad_limit"
    return True, ""


def _hit(record):
    return {
        "id": record["id"],
        "ts": record["ts"],
        "tier": record["tier"],
        "target": record["target"],
    }


def run(index, cache, spec, meter=None):
    """Assemble the hits for an already validated condition."""
    meter = meter if meter is not None else Meter()
    key = (spec["term"], spec["min_priority"], spec["limit"])
    hits = cache.get(key)
    if hits is None:
        floor = tier_rank(spec["min_priority"])
        records = index["records"]
        hits = []
        for position in index["postings"].get(spec["term"], ()):
            meter.charge(1)
            record = records[position]
            if tier_rank(record["tier"]) >= floor:
                hits.append(_hit(record))
        hits.sort(key=lambda item: (-item["ts"], item["id"]))
        del hits[spec["limit"]:]
        cache.put(key, hits)
    return [dict(item) for item in hits]
