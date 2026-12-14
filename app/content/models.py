"""Structured shapes Gemini must return, plus the finished Post object."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

Category = Literal["educational_story", "tech_news", "infographic", "quiz", "creative"]


class StoryDraft(BaseModel):
    title: str = Field(description="Short catchy title")
    hook: str = Field(description="1-2 sentence attention-grabbing opening")
    body: str = Field(description="Story paragraphs, newline separated")
    lesson: str = Field(description="The AI/data science concept explained, 2-3 sentences")
    cta: str = Field(description="Follow/share call to action")
    hashtags: list[str]
    image_headline: str = Field(description="<= 8 words for the image")
    image_points: list[str] = Field(description="2-4 short key points for the image")


class NewsDraft(BaseModel):
    title: str
    summary: str = Field(description="What happened — only facts from the supplied article")
    why_it_matters: str = Field(description="Clearly labelled analysis/opinion")
    cta: str
    hashtags: list[str]
    image_headline: str
    image_points: list[str]


class InfographicDraft(BaseModel):
    title: str
    intro: str
    steps: list[str] = Field(description="3-6 short steps or facts, each <= 12 words")
    caption: str
    cta: str
    hashtags: list[str]


class QuizDraft(BaseModel):
    question: str
    options: list[str] = Field(description="Exactly 4 options, no letter prefixes")
    correct_index: int = Field(description="0-3")
    explanation: str = Field(description="Answer explanation, posted later or as first comment")
    caption: str = Field(description="Intro text inviting comments with A/B/C/D")
    hashtags: list[str]


class CreativeDraft(BaseModel):
    kind: Literal["prediction", "myth_vs_fact", "discovery", "ai_tool"]
    title: str
    body: str
    disclaimer: str = Field(description="Required for predictions: says this is speculation; else empty")
    cta: str
    hashtags: list[str]
    image_headline: str
    image_points: list[str]


class Post(BaseModel):
    page_key: str
    category: Category
    language: str
    topic: str
    caption: str
    image_spec: dict  # consumed by the graphics engine (Stage 3)
    sources: list[str] = []
    model_used: str | None = None
    status: Literal["draft", "pending_approval", "approved", "rejected"] = "draft"
    fingerprint: str = ""
    validation_notes: list[str] = []
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
