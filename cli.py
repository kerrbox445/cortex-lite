"""
Cortex Lite, command line interface. Same features as the bot, no Telegram needed.

    python cli.py log sleep=7.5 energy=6 workout
    python cli.py journal "Shipped the first version"
    python cli.py insight --days 7
    python cli.py digest            # prints the digest
    python cli.py digest --send     # sends it to Telegram
"""

import argparse
import asyncio
import re
import sys
from html import unescape

from modules import database_handler
from modules.ai_handler import LLMError, get_provider
from modules.constants import DEFAULT_INSIGHT_DAYS
from modules.digest_handler import build_digest, generate_insight
from modules.tracker_handler import (
    format_saved_summary,
    format_tracker_help,
    load_tracker_config,
    parse_log_args,
    save_parsed_log,
)
from modules.utils import split_message, today_str


def strip_html(text: str) -> str:
    return unescape(re.sub(r"<[^>]+>", "", text))


# --- COMMANDS ---

def cmd_log(args) -> int:
    config = load_tracker_config()
    if not args.entries:
        print(format_tracker_help(config))
        return 1

    parsed = parse_log_args(args.entries, config)
    save_parsed_log(today_str(), parsed)

    if parsed.metrics or parsed.habits:
        print("Saved:\n" + format_saved_summary(parsed, config))
    for error in parsed.errors:
        print(f"Skipped: {error}")
    return 0 if not parsed.errors else 1


def cmd_journal(args) -> int:
    database_handler.save_journal_entry(today_str(), args.text)
    print("Journal entry saved.")
    return 0


def cmd_insight(args) -> int:
    try:
        print(generate_insight(get_provider(), args.days))
        return 0
    except LLMError as e:
        print(f"Insight failed: {e}", file=sys.stderr)
        return 1


def cmd_digest(args) -> int:
    digest = build_digest(get_provider(), args.days)

    if not args.send:
        print(strip_html(digest))
        return 0

    # imported here so the CLI works without Telegram configured
    from telegram import Bot

    from modules.constants import OWNER_CHAT_ID, TELEGRAM_BOT_TOKEN

    async def send():
        async with Bot(TELEGRAM_BOT_TOKEN) as bot:
            for chunk in split_message(digest):
                await bot.send_message(chat_id=OWNER_CHAT_ID, text=chunk, parse_mode="HTML")

    asyncio.run(send())
    print("Digest sent to Telegram.")
    return 0


# --- MAIN ---

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cortex", description="Cortex Lite personal ops assistant")
    sub = parser.add_subparsers(dest="command", required=True)

    log_parser = sub.add_parser("log", help="log metrics and habits for today")
    log_parser.add_argument("entries", nargs="*", help="e.g. sleep=7.5 energy=6 workout")
    log_parser.set_defaults(func=cmd_log)

    journal_parser = sub.add_parser("journal", help="add a journal note")
    journal_parser.add_argument("text")
    journal_parser.set_defaults(func=cmd_journal)

    insight_parser = sub.add_parser("insight", help="AI insight on recent days")
    insight_parser.add_argument("--days", type=int, default=DEFAULT_INSIGHT_DAYS)
    insight_parser.set_defaults(func=cmd_insight)

    digest_parser = sub.add_parser("digest", help="build the daily digest")
    digest_parser.add_argument("--days", type=int, default=DEFAULT_INSIGHT_DAYS)
    digest_parser.add_argument("--send", action="store_true", help="send to Telegram instead of printing")
    digest_parser.set_defaults(func=cmd_digest)

    return parser


def main() -> int:
    # Windows consoles default to cp1252 and crash on emojis
    sys.stdout.reconfigure(encoding="utf-8")
    database_handler.init_db()
    args = build_parser().parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
