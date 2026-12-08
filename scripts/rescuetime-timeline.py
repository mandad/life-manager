#!/usr/bin/env python3
"""Render a RescueTime hourly activity JSON dump as a compact timeline.

Input: JSON output from `rescuetime_query_activity_data` with kind='activity'
       and resolution='hour'. Read from stdin (no argument, or "-"), or from a file path.

Output (stdout):
    07:00 — Obsidian (35m), Claude (15m)
    08:00 — email (40m)
    09:00 — Claude (50m) ← deep work block
    ...

    cat rt.json | python3 scripts/rescuetime-timeline.py
    python3 scripts/rescuetime-timeline.py rt.json
    python3 scripts/rescuetime-timeline.py rt.json --alaska-from-offset -7
    python3 scripts/rescuetime-timeline.py --self-test

--alaska-from-offset HOURS adds Alaska time to each label: "19:00 (17:00 AKST) — ...". The hour labels
follow the laptop's clock and carry no zone, so HOURS is the laptop's UTC offset for that day (Tucson -7,
Eastern -5 in winter, Central -6); it is never guessed.

Used by /daily routine Step 5. Pure transform — no API calls.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

DEEP_WORK_APPS = {"claude", "obsidian", "Visual Studio Code", "Windows Terminal", "lightroom", "Google Documents"}
DEEP_WORK_MIN_SECONDS = 30 * 60  # 30 minutes of one app in an hour
TOP_N_PER_HOUR = 2  # show this many top apps per hour


def fmt_minutes(seconds: int) -> str:
    minutes = round(seconds / 60)
    if minutes < 1:
        return f"{seconds}s"
    if minutes < 60:
        return f"{minutes}m"
    h, m = divmod(minutes, 60)
    return f"{h}h{m:02d}m" if m else f"{h}h"


def alaska_label(ts: str, local_offset_h: float) -> str:
    """'17:00 AKST' for a laptop-local hour stamp ('2026-11-22T19:00:00') and the laptop's UTC offset."""
    utc = datetime.fromisoformat(ts[:19]).replace(tzinfo=timezone.utc) - timedelta(hours=local_offset_h)
    return f"{utc.astimezone(ZoneInfo('America/Anchorage')):%H:%M %Z}"


def render(payload: dict, local_offset_h: float | None = None) -> str:
    rows = payload.get("rows", [])
    by_hour: dict[str, list[tuple[int, str]]] = defaultdict(list)
    stamp: dict[str, str] = {}  # hour label -> a full timestamp for it (the date decides AKST vs AKDT)
    for r in rows:
        ts = r.get("date", "")
        # ts format: "2026-05-02T14:00:00"
        try:
            hour = ts.split("T", 1)[1][:5]
        except IndexError:
            continue
        secs = int(r.get("time_seconds", 0))
        act = r.get("activity", "?")
        if secs > 0:
            by_hour[hour].append((secs, act))
            stamp.setdefault(hour, ts)

    out_lines: list[str] = []
    for hour in sorted(by_hour):
        items = sorted(by_hour[hour], key=lambda x: x[0], reverse=True)
        top = items[:TOP_N_PER_HOUR]
        rendered = ", ".join(f"{act} ({fmt_minutes(secs)})" for secs, act in top)
        annotation = ""
        if any(secs >= DEEP_WORK_MIN_SECONDS and act in DEEP_WORK_APPS for secs, act in top):
            annotation = " ← deep work block"
        also = f" ({alaska_label(stamp[hour], local_offset_h)})" if local_offset_h is not None else ""
        out_lines.append(f"{hour}{also} — {rendered}{annotation}")

    return "\n".join(out_lines)


def self_test() -> int:
    row = lambda ts: {"rows": [{"date": ts, "time_seconds": 2400, "activity": "obsidian"}]}
    assert render(row("2026-11-22T19:00:00")) == "19:00 — obsidian (40m) ← deep work block"  # default unchanged
    assert render(row("2026-11-22T19:00:00"), -7).startswith("19:00 (17:00 AKST) — ")  # Tucson
    assert render(row("2026-11-27T01:00:00"), -5).startswith("01:00 (21:00 AKST) — ")  # Eastern, previous day
    assert render(row("2026-07-10T09:00:00"), -8).startswith("09:00 (09:00 AKDT) — ")  # aboard in summer
    print("self-test OK")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", default="-", help='JSON file; stdin when omitted or "-"')
    ap.add_argument("--alaska-from-offset", type=float, metavar="HOURS",
                    help="also print each hour in Alaska time; HOURS = the laptop's UTC offset for these labels (e.g. -7)")
    ap.add_argument("--self-test", action="store_true", help="run the label self-test and exit")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    text = sys.stdin.read() if args.file == "-" else open(args.file).read()
    payload = json.loads(text)
    print(render(payload, args.alaska_from_offset))
    return 0


if __name__ == "__main__":
    sys.exit(main())
