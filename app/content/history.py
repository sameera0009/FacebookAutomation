"""Recent-content store used for topic rotation and duplicate checks.
LocalHistory (JSON) now; Stage 4 swaps in a Supabase-backed implementation."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

from app.content.models import Post


class HistoryStore(Protocol):
    def recent_captions(self, page_key: str, limit: int = 60) -> list[str]: ...
    def recent_topics(self, page_key: str, category: str, limit: int = 30) -> list[str]: ...
    def fingerprint_exists(self, page_key: str, fp: str) -> bool: ...
    def used_source(self, page_key: str, url: str) -> bool: ...
    def save(self, post: Post) -> None: ...


class LocalHistory:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)

    def _all(self) -> list[dict]:
        return json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else []

    def _page(self, page_key: str) -> list[dict]:
        return [p for p in self._all() if p["page_key"] == page_key]

    def recent_captions(self, page_key, limit=60):
        return [p["caption"] for p in self._page(page_key)[-limit:]]

    def recent_topics(self, page_key, category, limit=30):
        return [p["topic"] for p in self._page(page_key) if p["category"] == category][-limit:]

    def fingerprint_exists(self, page_key, fp):
        return any(p["fingerprint"] == fp for p in self._page(page_key))

    def used_source(self, page_key, url):
        return any(url in p.get("sources", []) for p in self._page(page_key))

    def save(self, post):
        data = self._all()
        data.append(json.loads(post.model_dump_json()))
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
