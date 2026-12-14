from app.content.dedupe import fingerprint, is_near_duplicate
from app.content.models import QuizDraft
from app.content.validator import sinhala_ratio, validate_caption, validate_news, validate_quiz

SI = "කෘත්‍රිම බුද්ධිය (AI) කියන්නේ පරිගණකයකට මිනිසෙක් වගේ ඉගෙන ගන්න පුළුවන් කරන තාක්ෂණයක්. " * 4


def test_sinhala_ratio():
    assert sinhala_ratio(SI) > 0.8
    assert sinhala_ratio("Hello world") == 0


def test_caption_rules():
    assert validate_caption(SI, "si") == []
    assert any("Sinhala" in i for i in validate_caption("English only text " * 20, "si"))
    assert any("banned" in i for i in validate_caption(SI + " As an AI language model", "si"))


def test_quiz_rules():
    q = QuizDraft(question="?", options=["a", "b", "c", "c"], correct_index=5, explanation="", caption="", hashtags=[])
    assert len(validate_quiz(q)) == 2


def test_news_requires_source():
    assert validate_news("text", [])
    assert validate_news("see https://x.com/a", ["https://x.com/a"]) == []


def test_dedupe():
    assert fingerprint("Hello, World! #ai") == fingerprint("hello world")
    assert is_near_duplicate(SI + "අවසානය", [SI])
    assert not is_near_duplicate("completely different text about quizzes", [SI])
