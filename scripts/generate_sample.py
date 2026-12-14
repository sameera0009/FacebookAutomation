"""Stage 2 test: python -m scripts.generate_sample <category> [page_key]
Categories: educational_story tech_news infographic quiz creative"""
import sys

from app.ai.gemini_client import GeminiClient
from app.content.generator import ContentGenerator
from app.content.history import LocalHistory
from app.core.config import get_settings, load_pages
from app.core.logging import setup_logging


def main() -> None:
    s = get_settings()
    setup_logging(s.log_level)
    category = sys.argv[1] if len(sys.argv) > 1 else "educational_story"
    pages = load_pages()
    page = next(p for p in pages if len(sys.argv) < 3 or p.key == sys.argv[2])
    gen = ContentGenerator(GeminiClient(), LocalHistory(s.cache_dir / "history.json"))
    post = gen.generate(page, category)
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"--- {post.category} | {post.status} | {post.model_used} ---\n{post.caption}\n")
    print("IMAGE SPEC:", post.image_spec)


if __name__ == "__main__":
    main()
