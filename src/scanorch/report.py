"""Run summary.

The summary is flat and fixed at eleven fields so every build of the same
batch renders the same text.  ``top_targets`` lists up to the three most
frequent targets, ties broken by name for stability, and ``terms`` is the size
of the indexed vocabulary.  Rendering is canonical JSON (sorted keys, compact
separators) with no wall clock reading, so two identical batches compare byte
for byte.
"""

from __future__ import annotations

import json


def _top_targets(index):
    targets = index["targets"]
    counts = [0] * len(targets)
    for record in index["records"]:
        counts[record[3]] += 1
    ordered = sorted(
        ((targets[slot], counts[slot]) for slot in range(len(targets))),
        key=lambda item: (-item[1], item[0]),
    )
    return [name for name, _count in ordered[:3]]


def build(state):
    """Collect the counters for a run."""
    stats = state["stats"]
    index = state["index"]
    return {
        "accepted": int(stats.get("accepted", 0)),
        "rejected": int(stats.get("rejected", 0)),
        "reject_reasons": dict(stats.get("reject_reasons", {})),
        "records": int(stats.get("accepted", 0)),
        "terms": len(index["postings"]),
        "requests": int(stats.get("requests", 0)),
        "hits": int(stats.get("hits", 0)),
        "cache_hits": int(stats.get("cache_hits", 0)),
        "cache_misses": int(stats.get("cache_misses", 0)),
        "top_targets": _top_targets(index),
        "version": "1",
    }


def render(report):
    """Render a summary as canonical JSON text."""
    return json.dumps(report, sort_keys=True, separators=(",", ":"))
