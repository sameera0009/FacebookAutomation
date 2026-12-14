"""Duplicate detection: exact fingerprint + fuzzy similarity against recent posts."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from difflib import SequenceMatcher


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFC", text.lower())
    text = re.sub(r"#\S+|https?://\S+", " ", text)
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s\u0D80-\u0DFF\u200d]", " ", text)).strip()


def fingerprint(text: str) -> str:
    return hashlib.sha256(normalise(text).encode()).hexdigest()


def is_near_duplicate(text: str, recent: list[str], threshold: float = 0.6) -> bool:
    n = normalise(text)[:1500]
    return any(SequenceMatcher(None, n, normalise(r)[:1500]).quick_ratio() >= threshold
               and SequenceMatcher(None, n, normalise(r)[:1500]).ratio() >= threshold for r in recent)
