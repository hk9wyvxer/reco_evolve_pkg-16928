"""Clock helpers with explicit timezone handling.

Event rows and cache envelopes carry UTC timestamps. Freshness math
for catalog items stays in whole days, matching the seed data shape.
"""

import time
from datetime import datetime, timedelta, timezone


def utc_now():
    return datetime.now(timezone.utc)


def utc_now_iso():
    return utc_now().strftime("%Y-%m-%dT%H:%M:%SZ")


def epoch_ms(moment=None):
    point = utc_now() if moment is None else moment
    return int(point.timestamp() * 1000)


def parse_iso(raw):
    text = str(raw).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def age_seconds(raw, now=None):
    reference = utc_now() if now is None else now
    return max(0.0, (reference - parse_iso(raw)).total_seconds())


def freshness_label(days):
    if days <= 7:
        return "new"
    if days <= 30:
        return "recent"
    if days <= 90:
        return "seasoned"
    return "archive"


def expiry_iso(ttl_seconds, now=None):
    base = utc_now() if now is None else now
    return (base + timedelta(seconds=int(ttl_seconds))).strftime("%Y-%m-%dT%H:%M:%SZ")


def monotonic_deadline(seconds):
    return time.monotonic() + float(seconds)


def deadline_passed(deadline):
    return time.monotonic() >= deadline
