#!/usr/bin/env python3
"""Collect new business articles from RSS feeds (no AI, no tokens).

Writes data/pending.json with the articles that still need a summary.
"""
import calendar
import html
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import feedparser
import trafilatura

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "docs" / "data"
ARTICLES = DATA / "articles.json"
SEEN = ROOT / "state" / "seen.json"
PENDING = ROOT / "state" / "pending.json"
UA = "news-swipe-personal-reader/1.0"
MAX_TEXT = 3000


def load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def clean(text):
    text = html.unescape(html.unescape(text or ""))
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def norm_url(url):
    return url.split("#")[0].split("?utm")[0].strip()


def get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")


def entry_image(e):
    for key in ("media_content", "media_thumbnail"):
        for m in e.get(key, []) or []:
            if m.get("url"):
                return m["url"]
    for l in e.get("links", []):
        if l.get("rel") == "enclosure" and "image" in (l.get("type") or "image"):
            return l.get("href")
    m = re.search(r'<img[^>]+src="([^"]+)"', e.get("summary", "") + str(e.get("content", "")))
    return m.group(1) if m else None


def upgrade_image(url):
    if not url:
        return url
    url = url.replace("http://", "https://")
    # TheMarker/Haaretz thumbnails are tiny: ask for a larger size.
    url = re.sub(r"width=\d+&(amp;)?height=\d+", "width=900", url)
    return url


def entry_time(e):
    raw = e.get("published", "")
    m = re.match(r"(\d{4})/(\d{2})/(\d{2}) (\d{2}):(\d{2})", raw)  # ice format, Israel time
    if m:
        y, mo, d, h, mi = map(int, m.groups())
        return datetime(y, mo, d, h, mi, tzinfo=timezone(timedelta(hours=2))).astimezone(timezone.utc)
    for key in ("published_parsed", "updated_parsed"):
        t = e.get(key)
        if t:
            return datetime.fromtimestamp(calendar.timegm(t), tz=timezone.utc)
    return datetime.now(timezone.utc)


def meta(page, prop):
    m = re.search(r'property="%s"\s+content="([^"]*)"' % re.escape(prop), page) or \
        re.search(r'content="([^"]*)"\s+property="%s"' % re.escape(prop), page)
    return html.unescape(m.group(1)).strip() if m else ""


def homepage_items(src, seen, pending, cutoff):
    """For sites without RSS: read article links from the homepage, then each new article's page."""
    page = get(src["url"])
    links = []
    for u in re.findall(src["link_pattern"], page):
        u = norm_url(u)
        if u not in links:
            links.append(u)
    items = []
    for url in links[: src.get("max_links", 30)]:
        if url in seen or url in pending:
            continue
        if len(items) >= src.get("max_new", 12):
            break
        try:
            art = get(url)
        except Exception as ex:
            print(f"! article failed {url}: {ex}", file=sys.stderr)
            continue
        time.sleep(0.5)
        raw = meta(art, "article:published_time")
        try:
            ts = datetime.fromisoformat(raw.replace("Z", "+00:00")) if raw else datetime.now(timezone.utc)
        except ValueError:
            ts = datetime.now(timezone.utc)
        if ts < cutoff:
            seen.add(url)  # old article: never look at it again this run
            continue
        title = meta(art, "og:title")
        if src.get("strip_suffix") and title.endswith(src["strip_suffix"]):
            title = title[: -len(src["strip_suffix"])]
        if not title:
            continue
        items.append({
            "id": url, "url": url, "source": src["name"], "source_id": src["id"],
            "title": title, "subtitle": meta(art, "og:description")[:1200],
            "image": upgrade_image(meta(art, "og:image")) or None,
            "published": ts.isoformat(), "paywalled": False, "headline_only": False,
            "text": (trafilatura.extract(art) or "")[:MAX_TEXT],
        })
    return items


def main():
    cfg = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    seen = set(load(SEEN, []))
    pending = {a["id"]: a for a in load(PENDING, [])}
    cutoff = datetime.now(timezone.utc) - timedelta(hours=cfg["max_age_hours"])
    found = []

    for src in cfg["sources"]:
        if src.get("type") == "homepage":
            try:
                for a in homepage_items(src, seen, pending, cutoff):
                    found.append(a)
                    pending[a["id"]] = None
            except Exception as ex:
                print(f"! homepage failed {src['url']}: {ex}", file=sys.stderr)
            continue
        try:
            feed = feedparser.parse(get(src["url"]))
        except Exception as ex:  # one broken feed must not stop the run
            print(f"! feed failed {src['url']}: {ex}", file=sys.stderr)
            continue
        for e in feed.entries:
            url = norm_url(e.get("link", ""))
            if not url or url in seen or url in pending:
                continue
            inc = src.get("include_paths")
            if inc and not any(p in url for p in inc):
                continue
            ts = entry_time(e)
            if ts < cutoff:
                continue
            title = clean(e.get("title"))
            if src.get("strip_suffix") and title.endswith(src["strip_suffix"]):
                title = title[: -len(src["strip_suffix"])]
            if not title.strip(" -"):
                continue
            found.append({
                "id": url,
                "url": url,
                "source": src["name"],
                "source_id": src["id"],
                "title": title,
                "subtitle": "" if src.get("headline_only") else re.split(r"\s*\[(?:…|&#8230;|\.\.\.)\]|The post ", clean(e.get("summary")))[0][:1200],
                "image": upgrade_image(entry_image(e)),
                "published": ts.isoformat(),
                "paywalled": bool(src.get("paywalled_marker") and src["paywalled_marker"] in url),
                "headline_only": bool(src.get("headline_only")),
            })
            pending[url] = None  # dedupe across feeds

    # Newest first, but take turns between sources so one site can't fill the run.
    found.sort(key=lambda a: a["published"], reverse=True)
    by_src = {}
    for a in found:
        by_src.setdefault(a["source_id"], []).append(a)
    picked = []
    while len(picked) < cfg["max_new_per_run"] and any(by_src.values()):
        for lst in by_src.values():
            if lst and len(picked) < cfg["max_new_per_run"]:
                picked.append(lst.pop(0))
    found = sorted(picked, key=lambda a: a["published"], reverse=True)

    for a in found:
        if "text" in a:  # already read (homepage sources)
            continue
        if a["paywalled"] or a["headline_only"]:
            a["text"] = ""
        else:
            try:
                page = get(a["url"])
                a["text"] = (trafilatura.extract(page) or "")[:MAX_TEXT]
                if not a["image"]:
                    m = re.search(r'property="og:image"\s+content="([^"]+)"', page) or \
                        re.search(r'content="([^"]+)"\s+property="og:image"', page)
                    if m:
                        a["image"] = upgrade_image(html.unescape(m.group(1)))
            except Exception as ex:
                print(f"! article failed {a['url']}: {ex}", file=sys.stderr)
                a["text"] = ""
        time.sleep(0.5)

    old = [p for p in load(PENDING, [])]
    PENDING.parent.mkdir(parents=True, exist_ok=True)
    PENDING.write_text(json.dumps(old + found, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"new articles: {len(found)}, pending total: {len(old) + len(found)}")


if __name__ == "__main__":
    main()
