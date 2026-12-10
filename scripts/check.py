#!/usr/bin/env python3
"""Check state/summaries.json before merging. Prints every problem; exit code 1 if any.

Problems: a full-text article with no names, a missing essence, or a summary
that mostly repeats the subtitle.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
pending = {a["id"]: a for a in json.loads((ROOT / "state" / "pending.json").read_text(encoding="utf-8"))}
sums = json.loads((ROOT / "state" / "summaries.json").read_text(encoding="utf-8"))


def words(t):
    return [w for w in re.sub(r"[^\w%]+", " ", t or "").split() if len(w) > 1]


def overlap(text, other):
    w, have = words(text), set(words(other))
    return sum(x in have for x in w) / len(w) if w else 0


problems = []
for s in sums:
    a = pending.get(s.get("id"))
    if not a:
        problems.append(f"unknown id: {s.get('id')}")
        continue
    if s.get("skip"):
        continue
    t = a["title"][:60]
    full = bool(a.get("text"))
    if full and not s.get("names"):
        problems.append(f"[{t}] names is empty: find the companies and people in the full text (pending.py show)")
    if not a.get("headline_only") and not s.get("essence"):
        problems.append(f"[{t}] essence is missing")
    if full and (not s.get("summary") or overlap(s["summary"], a["subtitle"]) > 0.6):
        problems.append(f"[{t}] summary is missing or repeats the subtitle: add details from the full text")

META = ("הכתבה מציינת", "לפי הכתבה", "הכתבה עוסקת", "הכתבה מתארת", "בכתבה מצוין", "הכתבה מזכירה")
for s in sums:
    text = " ".join([s.get("essence") or "", s.get("summary") or ""] + list(s.get("key_points") or []))
    hit = [m for m in META if m in text]
    if hit:
        problems.append(f"[{s.get('id')}] describes the article ('{hit[0]}') instead of stating the facts: write what was actually said")

print("\n".join(problems) if problems else "OK")
sys.exit(1 if problems else 0)
