#!/usr/bin/env python3
"""One clock for the routines: local time with its zone, ship time, UTC (automation #70).

The laptop follows the local time zone and the zone moves with travel, so a bare "19:52" in a jot or a
log is ambiguous. The zone seen on the last run is kept in ~/.cache/llm-land/clock-zone.json; when it
differs, one line is printed:  ZONE CHANGED: AKST (UTC-09:00) to MST (UTC-07:00) since the last run

  python3 scripts/clock.py             print the three times; report a zone change; update the cache
  python3 scripts/clock.py --no-cache  same, but leave the cache alone (a later run still reports the change)
  python3 scripts/clock.py --self-test
"""
import datetime as dt
import json
import sys
import tempfile
from pathlib import Path

CACHE = Path.home() / ".cache/llm-land/clock-zone.json"
SHIP = dt.timezone(dt.timedelta(hours=-9))  # ship's clock is fixed at UTC-9; change here when it moves


def zone_label(t):
    """'EST (UTC-05:00)' for an aware datetime."""
    z = t.strftime("%z")
    return f"{t.tzname()} (UTC{z[:3]}:{z[3:5]})"


def zone_change(cache, zone, update=True):
    """The ZONE CHANGED line when `zone` differs from the cached one, else "". No cache yet = no line."""
    try:
        old = json.loads(cache.read_text())["zone"]
    except (OSError, ValueError, KeyError, TypeError):
        old = None
    if update and old != zone:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"zone": zone}))
    return f"ZONE CHANGED: {old} to {zone} since the last run" if old and old != zone else ""


def self_test():
    with tempfile.TemporaryDirectory() as d:
        c = Path(d) / "sub/clock-zone.json"
        ak, mst = "AKST (UTC-09:00)", "MST (UTC-07:00)"
        assert zone_change(c, ak) == "", "first run with no cache must print no line"
        assert zone_change(c, ak) == "", "same zone must print no line"
        line = f"ZONE CHANGED: {ak} to {mst} since the last run"
        assert zone_change(c, mst, update=False) == line, "different zone must print the line"
        assert zone_change(c, mst) == line, "--no-cache must not have used the change up"
        assert zone_change(c, mst) == "", "the change is reported once, then the cache holds the new zone"
        c.write_text("not json")
        assert zone_change(c, mst) == "", "an unreadable cache counts as no cache"
    print("self-test OK")
    return 0


def main():
    if "--self-test" in sys.argv:
        return self_test()
    utc = dt.datetime.now(dt.timezone.utc)
    local = utc.astimezone()
    fmt = "%a %Y-%m-%d %H:%M"
    print(f"Local:     {local:{fmt}} {zone_label(local)}")
    print(f"Ship time: {utc.astimezone(SHIP):{fmt}} (UTC-09:00)")
    print(f"UTC:       {utc:{fmt}}Z")
    changed = zone_change(CACHE, zone_label(local), update="--no-cache" not in sys.argv)
    if changed:
        print(changed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
