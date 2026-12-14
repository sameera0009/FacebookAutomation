"""Stage 1 smoke test: python -m scripts.check_gemini"""
from pydantic import BaseModel

from app.ai.gemini_client import GeminiClient
from app.core.config import get_settings, load_pages
from app.core.logging import setup_logging


class Hello(BaseModel):
    sinhala: str
    english: str


def main() -> None:
    setup_logging(get_settings().log_level)
    print("Pages:", [p.name for p in load_pages()])
    c = GeminiClient()
    r = c.generate_json("Write one short friendly sentence introducing Machine Learning, in Sinhala and English.",
                        Hello, temperature=0.5)
    print("Model:", c.last_model_used)
    print(r.sinhala, "\n", r.english)
    print("Remaining today:", c.quota.remaining_today(c.last_model_used))


if __name__ == "__main__":
    main()
