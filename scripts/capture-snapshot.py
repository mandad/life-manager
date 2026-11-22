#!/usr/bin/env python3
"""Timestamped copies of Inbox.md and My Day.md, so an overwrite can be undone (automation #68).

hub-pickup.py calls this at the start of every run (every 15 minutes). Each file is copied to
~/.cache/llm-land/snapshots/ only when its content changed since the last copy; copies older than
14 days are deleted (the newest of each file is always kept). When a changed Inbox.md has lost its
shape, one WARNING line is printed; hub-pickup writes it to hub-pickup.log and /daily Step 3 reads it.

  python3 scripts/capture-snapshot.py              take the copies
  python3 scripts/capture-snapshot.py --last-good  print the newest Inbox copy that still has its shape
  python3 scripts/capture-snapshot.py --selftest
"""
import datetime as dt
import re
import sys
import tempfile
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent / "AI Scratchpad"
SNAP = Path.home() / ".cache/llm-land/snapshots"
KEEP_DAYS = 14
FILES = ("Inbox.md", "My Day.md")


def inbox_problem(text):
    """Why this text is not a usable Inbox.md, or "" when it is."""
    if not text.lstrip("﻿").startswith("# Inbox"):
        return 'first line is not "# Inbox"'
    if "Last triaged:" not in text:
        return 'no "Last triaged" line'
    if not re.search(r"^## New items", text, re.M):
        return 'no "## New items" heading'
    return ""


def copies(snap, name):
    return sorted(snap.glob(f"{name[:-3].replace(' ', '-')}.*.md"))  # timestamped names sort oldest first


def snapshot(vault=VAULT, snap=SNAP, now=None):
    now = now or dt.datetime.now()
    snap.mkdir(parents=True, exist_ok=True)
    warnings = []
    for name in FILES:
        src = vault / name
        if not src.exists():
            warnings.append(f"WARNING: {name} is missing from the vault")
            continue
        data = src.read_bytes()
        old = copies(snap, name)
        if not old or old[-1].read_bytes() != data:
            (snap / f"{name[:-3].replace(' ', '-')}.{now:%Y%m%d-%H%M%S}.md").write_bytes(data)
            why = inbox_problem(data.decode("utf-8", "replace")) if name == "Inbox.md" else ""
            if why:  # only on a changed file, so the log gets one line per overwrite, not one per run
                warnings.append(f"WARNING: Inbox.md looks overwritten ({why}); restore from `capture-snapshot.py --last-good`")
        for f in copies(snap, name)[:-1]:
            if f.stat().st_mtime < now.timestamp() - KEEP_DAYS * 86400:
                f.unlink()
    return warnings


def last_good(snap=SNAP):
    for f in reversed(copies(snap, "Inbox.md")):
        if not inbox_problem(f.read_text(encoding="utf-8", errors="replace")):
            return f
    return None


def selftest():
    good = "# Inbox\n\nLast triaged: 2026-01-01 08:00\n\n## New items\n- \n"
    with tempfile.TemporaryDirectory() as d:
        vault, snap = Path(d) / "vault", Path(d) / "snap"
        vault.mkdir()
        (vault / "Inbox.md").write_text(good)
        (vault / "My Day.md").write_text("# My Day\n")
        t = dt.datetime(2026, 1, 1, 8, 0, 0)
        assert snapshot(vault, snap, t) == [] and len(list(snap.glob("*.md"))) == 2
        assert snapshot(vault, snap, t + dt.timedelta(minutes=15)) == []
        assert len(list(snap.glob("*.md"))) == 2, "an unchanged file must not be copied again"
        (vault / "Inbox.md").write_text("# My Day\n\nnot an inbox\n")
        w = snapshot(vault, snap, t + dt.timedelta(minutes=30))
        assert len(w) == 1 and "first line" in w[0], w
        assert snapshot(vault, snap, t + dt.timedelta(minutes=45)) == [], "warn once per overwrite"
        assert last_good(snap).read_text() == good
        assert inbox_problem("# Inbox\n## New items\n") and inbox_problem("# Inbox\nLast triaged: x\n")
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    elif "--last-good" in sys.argv:
        f = last_good()
        print(f if f else "no good Inbox copy in the snapshot folder")
        sys.exit(0 if f else 1)
    else:
        print("\n".join(snapshot()), end="")
