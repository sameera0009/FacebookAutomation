"""Content pipeline: topic -> (research) -> Gemini draft -> validate -> dedupe -> Post.

One Gemini call per post in the normal case; at most `max_attempts` on validation failure.
"""
from __future__ import annotations

import logging
import random
from pathlib import Path

import yaml

from app.ai.gemini_client import GeminiClient
from app.content import prompts
from app.content.dedupe import fingerprint, is_near_duplicate
from app.content.history import HistoryStore
from app.content.models import (Category, CreativeDraft, InfographicDraft, NewsDraft, Post,
                                QuizDraft, StoryDraft)
from app.content.news import fetch_articles
from app.content.validator import validate_caption, validate_news, validate_quiz
from app.core.config import ROOT, PageConfig, get_settings

log = logging.getLogger(__name__)
LETTERS = "ABCD"


class GenerationFailed(Exception):
    pass


def _tags(tags: list[str]) -> str:
    return " ".join("#" + t.lstrip("#").replace(" ", "") for t in tags[:6])


class ContentGenerator:
    def __init__(self, gemini: GeminiClient, history: HistoryStore,
                 topics_path: Path = ROOT / "config" / "topics.yaml", max_attempts: int = 2):
        self.ai, self.history, self.max_attempts = gemini, history, max_attempts
        self.topics = yaml.safe_load(topics_path.read_text(encoding="utf-8"))

    # ---------- topic selection ----------
    def _pick(self, page: PageConfig, category: str, pool: list[str]) -> str:
        used = self.history.recent_topics(page.key, category, limit=len(pool))
        fresh = [t for t in pool if t not in used]
        return random.choice(fresh or pool)

    # ---------- per-category builders: return (topic, caption, image_spec, sources, extra_issues) ----------
    def _story(self, page, avoid):
        topic = self._pick(page, "educational_story", self.topics["educational_story"])
        d: StoryDraft = self.ai.generate_json(prompts.story_prompt(topic, page.language, avoid),
                                              StoryDraft, system=prompts.style(page.language))
        cap = f"{d.title}\n\n{d.hook}\n\n{d.body}\n\n💡 {d.lesson}\n\n{d.cta}\n\n{_tags(d.hashtags)}"
        spec = {"template": "story", "headline": d.image_headline, "points": d.image_points}
        return topic, cap, spec, [], []

    def _news(self, page, avoid):
        for art in fetch_articles(self.topics["news_feeds"]):
            if self.history.used_source(page.key, art.url):
                continue
            d: NewsDraft = self.ai.generate_json(
                prompts.news_prompt(art.title, art.text, art.url, page.language), NewsDraft,
                system=prompts.style(page.language), temperature=0.4)
            src = "මූලාශ්‍රය" if page.language == "si" else "Source"
            cap = (f"📰 {d.title}\n\n{d.summary}\n\n{d.why_it_matters}\n\n🔗 {src}: {art.url}\n\n"
                   f"{d.cta}\n\n{_tags(d.hashtags)}")
            spec = {"template": "news", "headline": d.image_headline, "points": d.image_points}
            return art.title, cap, spec, [art.url], validate_news(cap, [art.url])
        raise GenerationFailed("No fresh news articles available")

    def _infographic(self, page, avoid):
        topic = self._pick(page, "infographic", self.topics["infographic"])
        d: InfographicDraft = self.ai.generate_json(prompts.infographic_prompt(topic, page.language, avoid),
                                                    InfographicDraft, system=prompts.style(page.language),
                                                    temperature=0.6)
        cap = f"{d.title}\n\n{d.intro}\n\n{d.caption}\n\n{d.cta}\n\n{_tags(d.hashtags)}"
        spec = {"template": "infographic", "headline": d.title, "points": d.steps}
        return topic, cap, spec, [], []

    def _quiz(self, page, avoid):
        topic = self._pick(page, "quiz", self.topics["quiz"])
        d: QuizDraft = self.ai.generate_json(prompts.quiz_prompt(topic, page.language, avoid),
                                             QuizDraft, system=prompts.style(page.language), temperature=0.7)
        opts = "\n".join(f"{LETTERS[i]}) {o}" for i, o in enumerate(d.options))
        cap = f"🧠 {d.caption}\n\n❓ {d.question}\n\n{opts}\n\n{_tags(d.hashtags)}"
        spec = {"template": "quiz", "headline": d.question, "points": d.options,
                "answer": LETTERS[d.correct_index] if 0 <= d.correct_index < 4 else None,
                "explanation": d.explanation}  # explanation can be posted as a comment later
        return d.question, cap, spec, [], validate_quiz(d)

    def _creative(self, page, avoid):
        pools: dict = self.topics["creative"]
        kind = random.choice(list(pools))
        topic = self._pick(page, "creative", pools[kind])
        d: CreativeDraft = self.ai.generate_json(prompts.creative_prompt(topic, kind, page.language, avoid),
                                                 CreativeDraft, system=prompts.style(page.language))
        issues = []
        if kind == "prediction" and len(d.disclaimer.strip()) < 10:
            issues.append("prediction post missing speculation disclaimer")
        disc = f"\n\n⚠️ {d.disclaimer}" if d.disclaimer.strip() else ""
        cap = f"{d.title}\n\n{d.body}{disc}\n\n{d.cta}\n\n{_tags(d.hashtags)}"
        spec = {"template": "creative", "kind": kind, "headline": d.image_headline, "points": d.image_points}
        return topic, cap, spec, [], issues

    # ---------- public API ----------
    def generate(self, page: PageConfig, category: Category) -> Post:
        builder = {"educational_story": self._story, "tech_news": self._news,
                   "infographic": self._infographic, "quiz": self._quiz, "creative": self._creative}[category]
        recent = self.history.recent_captions(page.key)
        avoid = self.history.recent_topics(page.key, category, limit=10)
        issues: list[str] = []
        for attempt in range(1, self.max_attempts + 1):
            topic, caption, spec, sources, issues = builder(page, avoid)
            # Quiz/infographic captions are naturally shorter
            min_len = 80 if category in ("quiz", "infographic") else 150
            issues = issues + validate_caption(caption, page.language, min_len=min_len)
            fp = fingerprint(caption)
            if self.history.fingerprint_exists(page.key, fp) or is_near_duplicate(caption, recent):
                issues.append("duplicate of recent post")
            if not issues:
                post = Post(page_key=page.key, category=category, language=page.language, topic=topic,
                            caption=caption, image_spec=spec, sources=sources,
                            model_used=self.ai.last_model_used, fingerprint=fp,
                            status="pending_approval" if get_settings().approval_mode == "manual" else "approved")
                self.history.save(post)
                return post
            log.warning("Attempt %d for %s/%s failed validation: %s", attempt, page.key, category, issues)
            avoid = avoid + [topic]
        raise GenerationFailed(f"{page.key}/{category}: {issues}")
