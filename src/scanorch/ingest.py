"""Intake for raw collector output.

The collector hands over one text line per event, four pipe separated segments:
timestamp, level, target and message.  A line is accepted only when every
segment matches the documented contract; anything else is dropped under one of
the six reason codes and never reaches the index.

Each touched line is charged one unit, accepted or rejected, so the intake cost
of a batch is exactly its line count.
"""

from __future__ import annotations

import re

from . import Meter

TIERS = ('p5', 'p4', 'p3', 'p2', 'p1')

# Fixed order so reject_reasons is populated deterministically and every build
# of the same batch renders identical text.
REASON_CODES = ('bad_fields', 'bad_ts', 'bad_tier', 'bad_target',
                'empty_text', 'long_text')

_TS = re.compile(r"[0-9]{10}\Z")
_ENTITY = re.compile(r"[a-z][a-z0-9_-]{1,15}\Z")
_WORD = re.compile(r"[a-z0-9]+")

_TS_MIN = 1600000000
_TS_MAX = 1900000000
_MESSAGE_MAX = 120
_TIER_SET = frozenset(TIERS)


def clean_message(message):
    """Collapse runs of whitespace inside a message."""
    return " ".join(message.split())


def tokenize(message):
    """Extract the queryable tokens of a message."""
    return _WORD.findall(message.lower())


def parse_lines(lines, meter=None):
    """Split raw lines into records.

    Returns ``(records, reasons)``.  ``reasons`` maps every reason code to its
    count (zero included); ids are assigned in acceptance order starting at 0.
    """
    meter = meter if meter is not None else Meter()
    records = []
    reasons = {code: 0 for code in REASON_CODES}
    for line in lines:
        meter.charge(1)
        text = line.strip()
        parts = text.split("|")
        if len(parts) != 4:
            reasons["bad_fields"] += 1
            continue
        ts_text, tier_text, entity, message_text = parts

        if not _TS.match(ts_text):
            reasons["bad_ts"] += 1
            continue
        ts = int(ts_text)
        if not _TS_MIN <= ts <= _TS_MAX:
            reasons["bad_ts"] += 1
            continue

        tier = tier_text.lower()
        if tier not in _TIER_SET:
            reasons["bad_tier"] += 1
            continue

        if not _ENTITY.match(entity):
            reasons["bad_target"] += 1
            continue

        message = clean_message(message_text)
        if not message:
            reasons["empty_text"] += 1
            continue
        if len(message) > _MESSAGE_MAX:
            reasons["long_text"] += 1
            continue

        records.append(
            {
                "id": len(records),
                "ts": ts,
                "tier": tier,
                "target": entity,
                "message": message,
            }
        )
    return records, reasons
