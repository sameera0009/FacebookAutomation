"""Rule-based quality checks (free, no API calls). Returns problems; empty list = pass."""
from __future__ import annotations

import re

from app.content.models import QuizDraft

SINHALA = re.compile(r"[\u0D80-\u0DFF]")
LETTERS = re.compile(r"[^\W\d_]", re.UNICODE)
BANNED = ["as an ai language model", "i cannot", "lorem ipsum", "[insert", "{", "}"]


def sinhala_ratio(text: str) -> float:
    letters = LETTERS.findall(text)
    return len(SINHALA.findall(text)) / len(letters) if letters else 0.0


def validate_caption(caption: str, language: str, min_len: int = 150, max_len: int = 2500) -> list[str]:
    issues = []
    if not (min_len <= len(caption) <= max_len):
        issues.append(f"length {len(caption)} outside {min_len}-{max_len}")
    if language == "si" and (r := sinhala_ratio(caption)) < 0.55:
        issues.append(f"Sinhala ratio too low ({r:.0%})")
    if "\ufffd" in caption:
        issues.append("contains broken characters")
    low = caption.lower()
    issues += [f"banned phrase: {b}" for b in BANNED if b in low]
    return issues


def validate_quiz(q: QuizDraft) -> list[str]:
    issues = []
    if len(q.options) != 4:
        issues.append("quiz needs exactly 4 options")
    if not 0 <= q.correct_index < len(q.options):
        issues.append("correct_index out of range")
    if len({o.strip().lower() for o in q.options}) != len(q.options):
        issues.append("duplicate options")
    return issues


def validate_news(caption: str, sources: list[str]) -> list[str]:
    issues = []
    if not sources or not all(s.startswith("https://") for s in sources):
        issues.append("news must have https source links")
    elif not any(s in caption for s in sources):
        issues.append("source link missing from caption")
    return issues
