"""
The AI workflow: collect > build prompt > ask the LLM > format for Telegram.

    collect_context()   pulls trackers, journal and Todoist into one dict
    build_prompt()      turns that dict into compact text for the LLM
    generate_insight()  calls the provider
    build_digest()      the daily message, works even if the LLM fails
"""

from collections import Counter
from html import escape

from modules import database_handler, todoist_handler
from modules.ai_handler import LLMError, LLMProvider
from modules.constants import PROMPTS_DIR, logger
from modules.tracker_handler import TrackerConfig, load_tracker_config
from modules.utils import day_bounds, day_range

# --- COLLECT ---

def collect_context(days: int) -> dict:
    day_list = day_range(days)
    start_day, end_day = day_list[0], day_list[-1]

    since, _ = day_bounds(start_day)
    _, until = day_bounds(end_day)
    completed = todoist_handler.get_completed_tasks(since, until)

    # completed_at is UTC ISO, the first 10 chars are close enough for a per-day count
    completed_per_day = Counter(task.get("completed_at", "")[:10] for task in completed)

    return {
        "days": day_list,
        "metrics": database_handler.get_metrics(start_day, end_day),
        "habits": database_handler.get_habits(start_day, end_day),
        "journal": database_handler.get_journal_entries(start_day, end_day),
        "completed_per_day": dict(completed_per_day),
        "completed_today": [t.get("content", "") for t in completed if t.get("completed_at", "")[:10] == end_day],
        "overdue": [t.get("content", "") for t in todoist_handler.get_tasks("overdue")],
    }


# --- PROMPT ---

def format_context_as_text(context: dict, config: TrackerConfig) -> str:
    lines = []
    for day in context["days"]:
        metrics = context["metrics"].get(day, {})
        habits = context["habits"].get(day, [])
        journal = context["journal"].get(day, [])
        completed = context["completed_per_day"].get(day, 0)

        metric_part = ", ".join(f"{k}={v:g}" for k, v in metrics.items()) or "no metrics"
        habit_part = ", ".join(config.habits.get(h, h) for h in habits) or "none"

        lines.append(f"{day} | {metric_part} | habits: {habit_part} | tasks done: {completed}")
        for entry in journal:
            lines.append(f"    journal: {entry}")

    if context["overdue"]:
        lines.append(f"\nCurrently overdue tasks ({len(context['overdue'])}): " + "; ".join(context["overdue"][:10]))

    return "\n".join(lines)


def build_prompt(context: dict, config: TrackerConfig) -> str:
    template = (PROMPTS_DIR / "daily_insight.md").read_text(encoding="utf-8")
    return template.format(days=len(context["days"]), data=format_context_as_text(context, config))


# --- INSIGHT ---

def generate_insight(provider: LLMProvider, days: int) -> str:
    config = load_tracker_config()
    context = collect_context(days)
    return provider.complete(build_prompt(context, config))


# --- DIGEST ---

def build_digest(provider: LLMProvider, days: int) -> str:
    """Daily Telegram message (HTML). The LLM part is optional, the rest always sends."""
    config = load_tracker_config()
    context = collect_context(days)
    today = context["days"][-1]

    metrics = context["metrics"].get(today, {})
    habits = context["habits"].get(today, [])

    lines = [f"<b>🧠 Cortex Daily Digest</b> <code>{today}</code>", ""]

    # trackers
    lines.append("<b>Trackers</b>")
    if metrics:
        for key, value in metrics.items():
            label = config.metrics.get(key, {}).get("label", key)
            lines.append(f"• {escape(label)}: <b>{value:g}</b>")
    else:
        lines.append("• Nothing logged today. Use /log")

    done = [config.habits[h] for h in habits if h in config.habits]
    missed = [label for key, label in config.habits.items() if key not in habits]
    lines.append(f"• Habits: {len(done)}/{len(config.habits)}")
    if missed:
        lines.append(f"• Missed: {escape(', '.join(missed))}")

    # todoist
    lines += ["", "<b>Todoist</b>", f"• Completed today: <b>{len(context['completed_today'])}</b>"]
    if context["overdue"]:
        lines.append(f"• Overdue: <b>{len(context['overdue'])}</b>")
        lines += [f"   - {escape(task)}" for task in context["overdue"][:5]]

    # ai insight
    lines += ["", "<b>Insight</b>"]
    try:
        insight = provider.complete(build_prompt(context, config))
        lines.append(escape(insight))
    except LLMError as e:
        logger.error(f"Insight generation failed: {e}")
        lines.append("<i>AI insight unavailable today.</i>")

    return "\n".join(lines)
