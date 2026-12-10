"""Intake for raw collector output.

The collector hands over one text line per event, four pipe separated segments:
timestamp, level, target and message.  Intake is strict: a line is only kept
when every segment validates, and each dropped line is filed under exactly one
reason code so the reject tally always sums to the number of dropped lines.

The checks, in the order they are applied:

    bad_fields   the line does not split into exactly four segments
    bad_ts       the timestamp is not ten digits or falls outside the
                 [1600000000, 1900000000] window
    bad_tier     the level name is not one of p5..p1 (case insensitive)
    bad_target   the target is not a lowercase slug of 2..16 characters
    empty_text   the message collapses to nothing
    long_text    the cleaned message is longer than 120 characters

Accepted records store the level lowercased and the message with whitespace
runs collapsed.  Each line is charged one unit, accepted or not.
"""

from __future__ import annotations

import re

from . import Meter

TIERS = ('p5', 'p4', 'p3', 'p2', 'p1')

REASONS = ("bad_fields", "bad_ts", "bad_tier", "bad_target", "empty_text", "long_text")

TS_MIN = 1600000000
TS_MAX = 1900000000
MESSAGE_MAX = 120

_TS = re.compile(r"[0-9]{10}\Z")
_TARGET = re.compile(r"[a-z][a-z0-9_-]{1,15}\Z")


def clean_message(message):
    """Collapse runs of whitespace inside a message."""
    return " ".join(message.split())


def parse_lines(lines, meter=None):
    """Split raw lines into records.

    Returns ``(records, reasons)``.  ``reasons`` maps every reason code to the
    number of lines dropped for it (zero included), so its values always sum
    to the number of rejected lines.  Record ids are assigned in acceptance
    order starting at 0.
    """
    meter = meter if meter is not None else Meter()
    records = []
    reasons = {code: 0 for code in REASONS}
    tiers = {}
    targets = {}
    for line in lines:
        meter.charge(1)
        parts = line.strip().split("|")
        if len(parts) != 4:
            reasons["bad_fields"] += 1
            continue
        ts_text, tier, entity, message = parts
        if not _TS.match(ts_text):
            reasons["bad_ts"] += 1
            continue
        ts = int(ts_text)
        if not TS_MIN <= ts <= TS_MAX:
            reasons["bad_ts"] += 1
            continue
        tier = tier.lower()
        if tier not in TIERS:
            reasons["bad_tier"] += 1
            continue
        if not _TARGET.match(entity):
            reasons["bad_target"] += 1
            continue
        message = clean_message(message)
        if not message:
            reasons["empty_text"] += 1
            continue
        if len(message) > MESSAGE_MAX:
            reasons["long_text"] += 1
            continue
        # Intern the repeated short strings so a large batch does not keep
        # thousands of copies of the same few levels and targets.
        tier = tiers.setdefault(tier, tier)
        entity = targets.setdefault(entity, entity)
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
