"""Quota tracking for the Gemini free tier.

RPM is enforced in-process (a single Actions run is one process).
RPD is persisted through a pluggable store so separate runner jobs share the count:
LocalQuotaStore for dev now, SupabaseQuotaStore added in Stage 4.
Daily quota resets at midnight US Pacific time, so the day key uses that zone.
"""
from __future__ import annotations

import json
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Protocol
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")


class QuotaExhausted(Exception):
    """Raised when the daily free quota is used up. Callers must pause, never switch to paid."""


class QuotaStore(Protocol):
    def get_count(self, model: str, day: str) -> int: ...
    def increment(self, model: str, day: str) -> int: ...


class LocalQuotaStore:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)

    def _load(self) -> dict:
        return json.loads(self.path.read_text()) if self.path.exists() else {}

    def get_count(self, model: str, day: str) -> int:
        return self._load().get(f"{day}:{model}", 0)

    def increment(self, model: str, day: str) -> int:
        data = self._load()
        k = f"{day}:{model}"
        data[k] = data.get(k, 0) + 1
        self.path.write_text(json.dumps(data))
        return data[k]


class QuotaGuard:
    def __init__(self, store: QuotaStore, rpm: int, rpd: int):
        self.store, self.rpm, self.rpd = store, rpm, rpd
        self._recent: deque[float] = deque()

    @staticmethod
    def day_key() -> str:
        return datetime.now(PACIFIC).strftime("%Y-%m-%d")

    def remaining_today(self, model: str) -> int:
        return max(0, self.rpd - self.store.get_count(model, self.day_key()))

    def acquire(self, model: str) -> None:
        if self.remaining_today(model) <= 0:
            raise QuotaExhausted(f"Daily budget for {model} reached ({self.rpd})")
        now = time.monotonic()
        while self._recent and now - self._recent[0] > 60:
            self._recent.popleft()
        if len(self._recent) >= self.rpm:
            time.sleep(60 - (now - self._recent[0]) + 0.5)
        self._recent.append(time.monotonic())
        self.store.increment(model, self.day_key())
