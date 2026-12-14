"""Central configuration: secrets from env, page settings from config/pages.yaml."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_fallback_model: str = "gemini-2.5-flash-lite"
    gemini_rpm_limit: int = 8
    gemini_rpd_limit: int = 200

    supabase_url: str = ""
    supabase_service_key: str = ""

    app_timezone: str = "Asia/Colombo"
    approval_mode: Literal["auto", "manual"] = "auto"
    log_level: str = "INFO"
    cache_dir: Path = ROOT / ".cache"


class SlotConfig(BaseModel):
    time: str
    categories: list[str]


class Branding(BaseModel):
    primary: str = "#0F172A"
    accent: str = "#22D3EE"
    text: str = "#F8FAFC"
    logo: str | None = None
    handle: str = ""


class PageConfig(BaseModel):
    key: str
    page_id: str
    name: str
    access_token_env: str
    language: Literal["si", "en"] = "si"
    enabled: bool = True
    slots: dict[str, SlotConfig]
    branding: Branding = Field(default_factory=Branding)

    def access_token(self) -> str:
        """Resolved at runtime only; never logged or stored."""
        token = os.environ.get(self.access_token_env, "")
        if not token:
            raise RuntimeError(f"Missing secret {self.access_token_env} for page {self.key}")
        return token


@lru_cache
def get_settings() -> Settings:
    return Settings()


def load_pages(path: Path = ROOT / "config" / "pages.yaml") -> list[PageConfig]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return [PageConfig(**p) for p in data.get("pages", [])]
