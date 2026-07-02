"""Тесты валидатора вывода LLM (ТЗ §8.4)."""
from app.generation.validator import HASHTAG, MAIN_PHRASE, validate_text

GOOD = (
    "Если коротко: сетевой инженер — это человек, без которого интернет не работает.\n"
    "Все думают, что он просто втыкает провода и пьёт кофе.\n"
    "На деле он держит связь для тысяч людей и чинит то, что боятся трогать другие.\n"
    "И поэтому ты влияешь на то, как живёт целый район.\n"
    f"{MAIN_PHRASE}.\n{HASHTAG}"
)


def test_valid_text_passes():
    assert validate_text(GOOD).ok


def test_missing_hashtag_fails():
    res = validate_text(GOOD.replace(HASHTAG, ""))
    assert not res.ok
    assert any("хештег" in m for m in res.missing)


def test_missing_main_phrase_fails():
    res = validate_text(GOOD.replace(MAIN_PHRASE, "что-то другое"))
    assert not res.ok


def test_too_short_fails():
    res = validate_text(f"{MAIN_PHRASE}. И поэтому ты влияешь на всё. {HASHTAG}")
    assert not res.ok
