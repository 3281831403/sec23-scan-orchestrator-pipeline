"""Inverted index over accepted records.

The index keeps the record payloads next to the token postings so a lookup can
materialise a hit without a second pass over the source.  Tokens are the
lowercase alphanumeric words of a message, matching how conditions phrase
their terms.  Postings map each token to the positions of the records that
contain it, so a lookup only touches genuine candidates.

Serialisation writes a compact JSON document: the magic tag plus one short
array per record.  Postings are not written out — they are rebuilt from the
records on load — and no wall clock reading is included, so the same index
always serialises to the same bytes.
"""

from __future__ import annotations

import json
import re

from . import Meter

TIERS = ('p5', 'p4', 'p3', 'p2', 'p1')

_RANK = {name: position for position, name in enumerate(TIERS)}

_MAGIC = "SCX1"

_WORD = re.compile(r"[a-z0-9]+")


def tier_rank(tier):
    """Numeric rank for a level name; unknown names sort with the lowest one."""
    return _RANK.get(tier, 0)


def _tokens(message):
    return _WORD.findall(message.lower())


def _structure(records, postings):
    return {
        "records": list(records),
        "postings": {token: sorted(positions) for token, positions in postings.items()},
    }


def build(records, meter=None):
    """Build the index; one unit is charged per record filed."""
    meter = meter if meter is not None else Meter()
    postings = {}
    for position, record in enumerate(records):
        meter.charge(1)
        for token in _tokens(record["message"]):
            postings.setdefault(token, set()).add(position)
    return _structure(records, postings)


def serialize(index):
    """Write the index out as bytes; deterministic for a given index."""
    payload = {
        "magic": _MAGIC,
        "records": [
            [record["id"], record["ts"], record["tier"], record["target"], record["message"]]
            for record in index["records"]
        ],
    }
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def deserialize(data):
    """Rebuild an index from :func:`serialize` output."""
    payload = json.loads(data.decode("utf-8"))
    if payload.get("magic") != _MAGIC:
        raise ValueError("unknown index payload")
    records = [
        {"id": rid, "ts": ts, "tier": tier, "target": target, "message": message}
        for rid, ts, tier, target, message in payload["records"]
    ]
    postings = {}
    for position, record in enumerate(records):
        for token in _tokens(record["message"]):
            postings.setdefault(token, set()).add(position)
    return _structure(records, postings)
