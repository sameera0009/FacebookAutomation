"""Fetch real news items from RSS so Gemini only summarises verified source text."""
from __future__ import annotations

import html
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import feedparser

log = logging.getLogger(__name__)
_TAG = re.compile(r"<[^>]+>")


@dataclass
class Article:
    title: str
    url: str
    text: str
    published: datetime | None


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG.sub(" ", s or ""))).strip()


def fetch_articles(feeds: list[str], max_age_hours: int = 48) -> list[Article]:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
    out: list[Article] = []
    for url in feeds:
        try:
            feed = feedparser.parse(url, agent="content-bot/1.0")
        except Exception as e:  # one bad feed must not stop the run
            log.warning("Feed failed %s: %s", url, e)
            continue
        for e in feed.entries[:15]:
            pub = None
            if getattr(e, "published_parsed", None):
                pub = datetime(*e.published_parsed[:6], tzinfo=timezone.utc)
                if pub < cutoff:
                    continue
            text = _clean(e.get("summary", "")) or _clean(
                (e.get("content") or [{}])[0].get("value", ""))
            if len(text) < 150 or not e.get("link"):
                continue  # not enough real material to summarise safely
            out.append(Article(_clean(e.title), e.link, text, pub))
    out.sort(key=lambda a: a.published or cutoff, reverse=True)
    return out
