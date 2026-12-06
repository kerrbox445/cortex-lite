from datetime import date, datetime, time, timedelta

from modules.constants import TELEGRAM_MESSAGE_LIMIT, TIMEZONE


def now() -> datetime:
    return datetime.now(TIMEZONE)


def today_str() -> str:
    return now().date().isoformat()


def day_range(days: int, end: date | None = None) -> list[str]:
    """Last `days` days as ISO strings, oldest first, ending today (inclusive)."""
    end = end or now().date()
    return [(end - timedelta(days=offset)).isoformat() for offset in range(days - 1, -1, -1)]


def day_bounds(day: str) -> tuple[datetime, datetime]:
    """Start and end of a day in the configured timezone."""
    d = date.fromisoformat(day)
    return (
        datetime.combine(d, time.min, tzinfo=TIMEZONE),
        datetime.combine(d, time.max, tzinfo=TIMEZONE),
    )


def split_message(text: str, limit: int = TELEGRAM_MESSAGE_LIMIT) -> list[str]:
    """Split on line breaks so we never cut an HTML tag in half."""
    chunks: list[str] = []
    current = ""
    for line in text.split("\n"):
        if len(current) + len(line) + 1 > limit and current:
            chunks.append(current.rstrip())
            current = ""
        current += line + "\n"
    if current.strip():
        chunks.append(current.rstrip())
    return chunks
