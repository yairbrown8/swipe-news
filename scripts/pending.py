#!/usr/bin/env python3
"""Compact view of state/pending.json, so the summarizer reads only what it needs.

  python3 scripts/pending.py list          # one line per candidate: number, source, title, subtitle
  python3 scripts/pending.py show 3 7 12   # full text of the chosen candidates
"""
import json
import sys
from pathlib import Path

PENDING = Path(__file__).resolve().parent.parent / "state" / "pending.json"


def main():
    items = json.loads(PENDING.read_text(encoding="utf-8")) if PENDING.exists() else []
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        print(f"{len(items)} candidates")
        for i, a in enumerate(items):
            paid = " [בתשלום]" if a.get("paywalled") else " [כותרת בלבד]" if a.get("headline_only") else ""
            print(f"{i}. [{a['source']}]{paid} {a['title']} | {a['subtitle'][:160]}")
    elif cmd == "show":
        for n in sys.argv[2:]:
            a = items[int(n)]
            print(f"=== {n} | id: {a['id']}\n[{a['source']}] {a['title']}\n{a['subtitle']}\n\n{a.get('text') or '(אין טקסט מלא)'}\n")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
