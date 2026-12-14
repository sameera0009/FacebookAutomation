"""Gemini client restricted to free-tier usage.

- Only models listed in config (primary + optional free fallback) are ever used.
- 429 RESOURCE_EXHAUSTED on daily quota -> QuotaExhausted (pause, retry next run).
- Transient 429/5xx per-minute errors -> exponential backoff.
- Structured JSON output via response_schema to cut retries from malformed output.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Type

from google import genai
from google.genai import errors, types
from pydantic import BaseModel
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.ai.cache import ResponseCache
from app.ai.quota import LocalQuotaStore, QuotaExhausted, QuotaGuard, QuotaStore
from app.core.config import Settings, get_settings

log = logging.getLogger(__name__)


class TransientError(Exception):
    pass


class GeminiClient:
    def __init__(self, settings: Settings | None = None, store: QuotaStore | None = None):
        self.s = settings or get_settings()
        if not self.s.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is not set")
        self.client = genai.Client(api_key=self.s.gemini_api_key)
        self.quota = QuotaGuard(store or LocalQuotaStore(self.s.cache_dir / "quota.json"),
                                self.s.gemini_rpm_limit, self.s.gemini_rpd_limit)
        self.cache = ResponseCache(self.s.cache_dir / "responses")
        self.last_model_used: str | None = None

    def _models(self) -> list[str]:
        return [m for m in (self.s.gemini_model, self.s.gemini_fallback_model) if m]

    @retry(retry=retry_if_exception_type(TransientError),
           wait=wait_exponential(multiplier=2, min=4, max=60), stop=stop_after_attempt(4), reraise=True)
    def _call(self, model: str, prompt: str, config: types.GenerateContentConfig) -> str:
        self.quota.acquire(model)
        try:
            resp = self.client.models.generate_content(model=model, contents=prompt, config=config)
        except errors.ClientError as e:
            if e.code == 429:
                msg = str(e).lower()
                if "per day" in msg or "perday" in msg or "daily" in msg:
                    raise QuotaExhausted(f"{model}: daily quota exhausted") from e
                raise TransientError(str(e)) from e
            raise
        except errors.ServerError as e:
            raise TransientError(str(e)) from e
        if not resp.text:
            raise TransientError(f"Empty response (finish={resp.candidates[0].finish_reason if resp.candidates else None})")
        return resp.text

    def generate(self, prompt: str, *, system: str = "", schema: Type[BaseModel] | None = None,
                 temperature: float = 0.9, use_cache: bool = True) -> str:
        schema_name = schema.__name__ if schema else ""
        cfg = types.GenerateContentConfig(
            system_instruction=system or None,
            temperature=temperature,
            response_mime_type="application/json" if schema else "text/plain",
            response_schema=schema,
        )
        last_exc: Exception | None = None
        for model in self._models():  # fallback is ALSO a free-tier model, never paid
            key = ResponseCache.key(model, prompt, system, schema_name)
            if use_cache and (hit := self.cache.get(key)):
                self.last_model_used = model
                return hit
            try:
                text = self._call(model, prompt, cfg)
                self.cache.set(key, text)
                self.last_model_used = model
                return text
            except QuotaExhausted as e:
                log.warning("%s — trying next free model", e)
                last_exc = e
        raise QuotaExhausted("All configured free-tier models exhausted for today") from last_exc

    def generate_json(self, prompt: str, schema: Type[BaseModel], **kw: Any) -> BaseModel:
        return schema.model_validate(json.loads(self.generate(prompt, schema=schema, **kw)))
