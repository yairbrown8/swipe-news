#!/usr/bin/env python3
"""Merge AI summaries (state/summaries.json) into docs/data/articles.json."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARTICLES = ROOT / "docs" / "data" / "articles.json"
SEEN = ROOT / "state" / "seen.json"
PENDING = ROOT / "state" / "pending.json"
SUMMARIES = ROOT / "state" / "summaries.json"
KEEP_DAYS = 7
FIELDS = ("essence", "summary", "key_points", "names", "why_it_matters", "topic")


def load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def main():
    pending = load(PENDING, [])
    sums = {s["id"]: s for s in load(SUMMARIES, []) if s.get("id")}
    articles = load(ARTICLES, [])
    seen = load(SEEN, [])

    done, still, skipped = [], [], []
    for a in pending:
        s = sums.get(a["id"])
        if not s:
            still.append(a)
            continue
        if s.get("skip"):  # not business news: remember it, don't show it
            skipped.append(a["id"])
            continue
        item = {k: v for k, v in a.items() if k != "text"}
        item.update({k: s[k] for k in FIELDS if k in s})
        done.append(item)

    have = {a["id"] for a in articles}
    articles = [d for d in done if d["id"] not in have] + articles
    cutoff = (datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)).isoformat()
    articles = [a for a in articles if a["published"] >= cutoff]
    articles.sort(key=lambda a: a["published"], reverse=True)

    seen = (seen + [d["id"] for d in done] + skipped)[-5000:]

    ARTICLES.parent.mkdir(parents=True, exist_ok=True)
    ARTICLES.write_text(json.dumps(articles, ensure_ascii=False, indent=1), encoding="utf-8")
    SEEN.write_text(json.dumps(seen, ensure_ascii=False), encoding="utf-8")
    PENDING.write_text(json.dumps(still, ensure_ascii=False, indent=1), encoding="utf-8")
    SUMMARIES.unlink(missing_ok=True)
    print(f"merged {len(done)}, skipped {len(skipped)}, still pending {len(still)}, total articles {len(articles)}")


if __name__ == "__main__":
    main()
