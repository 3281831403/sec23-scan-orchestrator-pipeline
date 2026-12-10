"""Run summary.

The summary is the only thing most operators look at, so it stays small and
flat: intake counters, the reject breakdown, the request tally, the cache
tally, the busiest targets and the format version.  It carries no wall clock
reading, so the same run always renders the same text.
"""

from __future__ import annotations

import json

TOP_TARGETS_MAX = 3


def build(state):
    """Collect the counters for a run."""
    stats = state["stats"]
    cache = state["cache"]
    counts = {}
    for record in state["records"]:
        target = record["target"]
        counts[target] = counts.get(target, 0) + 1
    top = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:TOP_TARGETS_MAX]
    return {
        "accepted": int(stats.get("accepted", 0)),
        "rejected": int(stats.get("rejected", 0)),
        "reject_reasons": dict(stats.get("reject_reasons", {})),
        "records": int(stats.get("accepted", 0)),
        "terms": len(state["index"]["postings"]),
        "requests": int(stats.get("requests", 0)),
        "hits": int(stats.get("hits", 0)),
        "cache_hits": int(cache.hits),
        "cache_misses": int(cache.misses),
        "top_targets": [{"target": target, "count": count} for target, count in top],
        "version": "1",
    }


def render(report):
    """Render a summary as text."""
    return json.dumps(report, indent=1, sort_keys=True)
