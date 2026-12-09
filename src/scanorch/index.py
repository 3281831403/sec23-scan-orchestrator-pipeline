"""Inverted index over accepted records.

Records are stored as compact tuples ``(id, ts, rank, target, message)``; the
rank is the numeric position of the level name so a floor is an integer
comparison.  Postings map each lowercased token to the distinct record ids that
carry it, in id order.

Serialisation is canonical JSON: no timestamps, sorted keys, compact
separators.  Two builds of the same batch therefore produce byte identical
output, and serialize/deserialize round-trips to the same index.
"""

from __future__ import annotations

import json

from . import Meter
from .ingest import tokenize

TIERS = ('p5', 'p4', 'p3', 'p2', 'p1')

_RANK = {name: position for position, name in enumerate(TIERS)}

_MAGIC = "SCX1"


def tier_rank(tier):
    """Numeric rank for a level name; unknown names sort with the lowest one."""
    return _RANK.get(tier, 0)


def _structure(records):
    postings = {}
    targets = []
    target_index = {}
    compact = []
    ranks = []
    for record in records:
        rid = record["id"]
        target = record["target"]
        slot = target_index.get(target)
        if slot is None:
            slot = len(targets)
            target_index[target] = slot
            targets.append(target)
        rank = tier_rank(record["tier"])
        compact.append((rid, record["ts"], rank, slot, record["message"]))
        ranks.append(rank)
        seen = set()
        for token in tokenize(record["message"]):
            if token in seen:
                continue
            seen.add(token)
            postings.setdefault(token, []).append(rid)
    for ids in postings.values():
        ids.sort()
    return {
        "records": compact,
        "targets": targets,
        "ranks": ranks,
        "postings": postings,
    }


def build(records, meter=None):
    """Build the index; one unit is charged per record filed."""
    meter = meter if meter is not None else Meter()
    for record in records:
        meter.charge(1)
    return _structure(records)


def serialize(index):
    """Write the index out as canonical JSON bytes."""
    payload = {
        "magic": _MAGIC,
        "records": index["records"],
        "targets": index["targets"],
        "postings": index["postings"],
    }
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def deserialize(data):
    """Rebuild an index from :func:`serialize` output."""
    payload = json.loads(data.decode("utf-8"))
    if payload.get("magic") != _MAGIC:
        raise ValueError("unknown index payload")
    records = [tuple(record) for record in payload["records"]]
    targets = list(payload["targets"])
    postings = {token: list(ids) for token, ids in payload["postings"].items()}
    return {
        "records": records,
        "targets": targets,
        "ranks": [record[2] for record in records],
        "postings": postings,
    }
