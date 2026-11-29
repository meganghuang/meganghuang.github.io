#!/usr/bin/env python3
"""make_busy.py -- turn a Google Calendar private iCal feed into a busy-only JSON file.

Only start/end timestamps leave this script. Titles, descriptions, locations,
attendees and organizers are never written out. Overlapping and adjacent blocks
are merged, so the output does not reveal how many meetings a busy stretch holds.

Get the feed URL from Google Calendar: Settings -> your calendar -> Integrate
calendar -> "Secret address in iCal format". Treat it like a password and keep
it out of the published page; this script should be the only thing that sees it.

Any number of calendars can be combined: repeat --url / --file and the busy
blocks are pooled and merged, which further obscures what any single block is.

Usage:
    python make_busy.py --url "https://.../basic.ics" -o busy.json
    python make_busy.py --url "https://.../teaching.ics" --url "https://.../personal.ics"
    python make_busy.py --file exported.ics --file lab.ics -o busy.json
"""
import argparse
import json
import sys
import urllib.request
from datetime import datetime, timedelta, date, time, timezone
from zoneinfo import ZoneInfo

import icalendar
import recurring_ical_events


def load_ics(url=None, path=None):
    if url:
        with urllib.request.urlopen(url, timeout=60) as r:
            return r.read()
    with open(path, "rb") as f:
        return f.read()


def to_aware(value, tz):
    """Normalise a DTSTART/DTEND value to an aware datetime in tz."""
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=tz)
        return value.astimezone(tz)
    if isinstance(value, date):
        return datetime.combine(value, time.min, tzinfo=tz)
    raise TypeError(f"unsupported date value: {value!r}")


def merge(blocks):
    """Merge overlapping or touching (start, end) pairs."""
    out = []
    for s, e in sorted(blocks):
        if out and s <= out[-1][1]:
            if e > out[-1][1]:
                out[-1][1] = e
        else:
            out.append([s, e])
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description="Build a busy-only JSON feed from an iCal calendar.")
    p.add_argument("--url", action="append", default=[], metavar="URL",
                   help="secret iCal URL; repeat for several calendars")
    p.add_argument("--file", action="append", default=[], metavar="PATH",
                   help="path to a local .ics file; repeat for several calendars")
    p.add_argument("-o", "--out", default="busy.json", help="output file (default busy.json)")
    p.add_argument("--weeks", type=int, default=8, help="weeks ahead to publish (default 8)")
    p.add_argument("--back", type=int, default=1, help="weeks back to keep (default 1)")
    p.add_argument("--tz", default="America/Los_Angeles", help="IANA timezone (default America/Los_Angeles)")
    p.add_argument("--busy-start", type=int, default=0, help="clip blocks to start at this hour")
    p.add_argument("--busy-end", type=int, default=24, help="clip blocks to end at this hour")
    p.add_argument("--min-minutes", type=int, default=0, help="drop blocks shorter than this")
    p.add_argument("--include-free", action="store_true",
                   help="also publish events Google marks as Free (default: skip them)")
    p.add_argument("--include-declined", action="store_true",
                   help="also publish events you have declined (default: skip them)")
    a = p.parse_args(argv)
    if not a.url and not a.file:
        p.error("give at least one --url or --file")

    tz = ZoneInfo(a.tz)
    now = datetime.now(tz)
    window_start = now - timedelta(weeks=a.back)
    window_end = now + timedelta(weeks=a.weeks)

    sources = [("url", u) for u in a.url] + [("path", f) for f in a.file]
    events, per_source = [], []
    for n, (kind, ref) in enumerate(sources, 1):
        # Never let the exception text escape: for a --url source it contains the
        # secret address, and this may be running in a public CI log.
        try:
            raw = load_ics(**{kind: ref})
            cal = icalendar.Calendar.from_ical(raw)
            found = recurring_ical_events.of(cal).between(window_start, window_end)
        except Exception as exc:
            where = ref if kind == "path" else f"--url #{a.url.index(ref) + 1}"
            raise SystemExit(
                f"calendar {n} ({where}) could not be read: {type(exc).__name__}"
            ) from None
        events.extend(found)
        per_source.append(len(found))

    blocks, skipped = [], 0
    for ev in events:
        if not a.include_free and str(ev.get("TRANSP", "OPAQUE")).upper() == "TRANSPARENT":
            skipped += 1
            continue
        if not a.include_declined and str(ev.get("STATUS", "")).upper() == "CANCELLED":
            skipped += 1
            continue

        start = to_aware(ev["DTSTART"].dt, tz)
        if "DTEND" in ev:
            end = to_aware(ev["DTEND"].dt, tz)
        elif "DURATION" in ev:
            end = start + ev["DURATION"].dt
        else:
            end = start + timedelta(hours=1)
        if end <= start:
            continue

        # split multi-day blocks at local midnight so the grid can draw them
        cursor = start
        while cursor < end:
            midnight = datetime.combine(cursor.date() + timedelta(days=1), time.min, tzinfo=tz)
            seg_end = min(end, midnight)
            day = cursor.date()
            lo = datetime.combine(day, time(min(a.busy_start, 23)), tzinfo=tz)
            hi = (datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz)
                  if a.busy_end >= 24 else datetime.combine(day, time(a.busy_end), tzinfo=tz))
            s, e = max(cursor, lo), min(seg_end, hi)
            if e > s and (e - s) >= timedelta(minutes=a.min_minutes):
                blocks.append([s, e])
            cursor = seg_end

    merged = merge(blocks)
    payload = {
        "generated": now.isoformat(timespec="seconds"),
        "timezone": a.tz,
        "range": {"from": window_start.date().isoformat(), "to": window_end.date().isoformat()},
        "busy": [{"start": s.isoformat(timespec="minutes"),
                  "end": e.isoformat(timespec="minutes")} for s, e in merged],
    }
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1)

    print(f"{len(sources)} calendar(s) {per_source}: {len(events)} occurrences read, "
          f"{skipped} skipped, {len(merged)} busy blocks written to {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
