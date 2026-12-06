"""
Cortex Lite, Telegram bot entry point.

Commands:
    /log sleep=7.5 energy=6 workout   log metrics and habits for today
    /journal <text>                   add a journal note
    /today                            today's log + Todoist tasks due today
    /insight [days]                   AI insight on the last N days
    /digest                           send the daily digest now

The daily digest also runs automatically at DIGEST_TIME (JobQueue).
"""

import asyncio
from html import escape

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from modules import database_handler, todoist_handler
from modules.ai_handler import LLMError, get_provider
from modules.constants import DEFAULT_INSIGHT_DAYS, DIGEST_TIME, OWNER_CHAT_ID, TELEGRAM_BOT_TOKEN, logger
from modules.digest_handler import build_digest, generate_insight
from modules.tracker_handler import (
    format_saved_summary,
    format_tracker_help,
    load_tracker_config,
    parse_log_args,
    save_parsed_log,
)
from modules.utils import split_message, today_str

# --- HELPERS ---

def is_owner(update: Update) -> bool:
    # personal bot, only the owner can use it
    return update.effective_user is not None and update.effective_user.id == OWNER_CHAT_ID


async def reply_long(update: Update, text: str) -> None:
    for chunk in split_message(text):
        await update.message.reply_text(chunk, parse_mode="HTML")


# --- COMMAND HANDLERS ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/start and /help command handler"""
    if not is_owner(update):
        return

    config = load_tracker_config()
    await update.message.reply_text(
        "<b>🧠 Cortex Lite</b>\n\n"
        "/log sleep=7.5 energy=6 workout - log today\n"
        "/journal text - add a note\n"
        "/today - today's log and tasks\n"
        f"/insight [days] - AI insight (default {DEFAULT_INSIGHT_DAYS})\n"
        "/digest - daily digest now\n\n"
        f"<pre>{escape(format_tracker_help(config))}</pre>",
        parse_mode="HTML",
    )


async def log_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/log command handler"""
    if not is_owner(update):
        return

    config = load_tracker_config()
    if not context.args:
        await update.message.reply_text(
            f"Usage: /log sleep=7.5 energy=6 workout\n\n<pre>{escape(format_tracker_help(config))}</pre>",
            parse_mode="HTML",
        )
        return

    parsed = parse_log_args(context.args, config)
    save_parsed_log(today_str(), parsed)

    message = ""
    if parsed.metrics or parsed.habits:
        message += "<b>Saved</b>\n" + escape(format_saved_summary(parsed, config))
    if parsed.errors:
        message += "\n\n<b>Skipped</b>\n" + escape("\n".join(parsed.errors))
    await update.message.reply_text(message.strip(), parse_mode="HTML")


async def journal_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/journal command handler"""
    if not is_owner(update):
        return

    text = " ".join(context.args).strip()
    if not text:
        await update.message.reply_text("Usage: /journal what happened today")
        return

    database_handler.save_journal_entry(today_str(), text)
    await update.message.reply_text("📝 Journal entry saved.")


async def today_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/today command handler"""
    if not is_owner(update):
        return

    config = load_tracker_config()
    day = today_str()
    metrics = database_handler.get_metrics(day, day).get(day, {})
    habits = database_handler.get_habits(day, day).get(day, [])
    tasks = await asyncio.to_thread(todoist_handler.get_tasks, "today | overdue")

    lines = [f"<b>Today</b> <code>{day}</code>", ""]
    for key, metric in config.metrics.items():
        value = metrics.get(key)
        lines.append(f"• {escape(metric['label'])}: {f'<b>{value:g}</b>' if value is not None else '-'}")
    for key, label in config.habits.items():
        lines.append(f"{'✅' if key in habits else '⬜'} {escape(label)}")

    lines += ["", f"<b>Todoist</b> ({len(tasks)} open)"]
    lines += [f"• {escape(task.get('content', ''))}" for task in tasks[:15]]
    await reply_long(update, "\n".join(lines))


async def insight_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/insight command handler"""
    if not is_owner(update):
        return

    days = DEFAULT_INSIGHT_DAYS
    if context.args and context.args[0].isdigit():
        days = max(1, min(int(context.args[0]), 90))

    info_message = await update.message.reply_text(f"Analyzing the last {days} days... ⏳")
    try:
        # the CLI call blocks, run it in a thread so the bot stays responsive
        insight = await asyncio.to_thread(generate_insight, get_provider(), days)
        await reply_long(update, f"<b>🧠 Insight ({days} days)</b>\n\n{escape(insight)}")
    except LLMError as e:
        logger.error(f"/insight failed: {e}")
        await update.message.reply_text(f"Insight failed: {e}")
    finally:
        await info_message.delete()


async def send_digest(context: ContextTypes.DEFAULT_TYPE):
    """Builds the daily digest and sends it to the owner. Used by the job and /digest."""
    digest = await asyncio.to_thread(build_digest, get_provider(), DEFAULT_INSIGHT_DAYS)
    for chunk in split_message(digest):
        await context.bot.send_message(chat_id=OWNER_CHAT_ID, text=chunk, parse_mode="HTML")
    logger.info("Daily digest sent")


async def digest_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/digest command handler"""
    if not is_owner(update):
        return
    await send_digest(context)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Update {update} caused error {context.error}")


# --- MAIN ---

def main():
    if not TELEGRAM_BOT_TOKEN or not OWNER_CHAT_ID:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN and OWNER_CHAT_ID in .env (see .env.example)")

    database_handler.init_db()

    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    application.add_handler(CommandHandler(["start", "help"], start))
    application.add_handler(CommandHandler("log", log_command))
    application.add_handler(CommandHandler("journal", journal_command))
    application.add_handler(CommandHandler("today", today_command))
    application.add_handler(CommandHandler("insight", insight_command))
    application.add_handler(CommandHandler("digest", digest_command))
    application.add_error_handler(error_handler)

    # the automation part: digest every day at DIGEST_TIME
    application.job_queue.run_daily(send_digest, time=DIGEST_TIME, name="daily_digest")

    logger.info(f"Cortex Lite started, daily digest at {DIGEST_TIME.strftime('%H:%M')}")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
