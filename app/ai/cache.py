"""Prompt-hash response cache so identical prompts never hit the API twice."""
import hashlib
import json
from pathlib import Path


class ResponseCache:
    def __init__(self, directory: Path):
        self.dir = directory
        directory.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def key(model: str, prompt: str, system: str, schema: str) -> str:
        return hashlib.sha256(f"{model}\x00{system}\x00{schema}\x00{prompt}".encode()).hexdigest()

    def get(self, key: str) -> str | None:
        p = self.dir / f"{key}.json"
        return json.loads(p.read_text(encoding="utf-8"))["text"] if p.exists() else None

    def set(self, key: str, text: str) -> None:
        (self.dir / f"{key}.json").write_text(json.dumps({"text": text}, ensure_ascii=False), encoding="utf-8")
