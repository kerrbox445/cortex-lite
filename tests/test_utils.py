from datetime import date

from modules.utils import day_range, split_message


def test_day_range_oldest_first_and_inclusive():
    assert day_range(3, end=date(2026, 12, 6)) == ["2026-12-04", "2026-12-05", "2026-12-06"]


def test_split_message_respects_limit():
    text = "\n".join(f"line {i}" for i in range(200))
    chunks = split_message(text, limit=100)

    assert all(len(chunk) <= 100 for chunk in chunks)
    assert "\n".join(chunks) == text
