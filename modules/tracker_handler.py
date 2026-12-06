"""
Loads the tracker config and turns user input into metric values and habits.

Trackers are defined in config/trackers.json, so adding a new habit or metric
is a config change, not a code change.

Input format (same for Telegram and the CLI):
    sleep=7.5 energy=6 workout reading
      - key=value  -> metric
      - bare word  -> habit done today
"""

import json
from dataclasses import dataclass, field

from modules import constants, database_handler


@dataclass
class TrackerConfig:
    metrics: dict[str, dict]  # key -> {"label", "min", "max"}
    habits: dict[str, str]    # key -> label


@dataclass
class ParsedLog:
    metrics: dict[str, float] = field(default_factory=dict)
    habits: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def load_tracker_config(path=None) -> TrackerConfig:
    path = path or constants.TRACKERS_CONFIG_PATH
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)

    metrics = {m["key"]: m for m in raw.get("metrics", [])}
    habits = {h["key"]: h["label"] for h in raw.get("habits", [])}
    return TrackerConfig(metrics=metrics, habits=habits)


def parse_log_args(args: list[str], config: TrackerConfig) -> ParsedLog:
    result = ParsedLog()

    for arg in args:
        arg = arg.strip().lower()
        if not arg:
            continue

        # metric: key=value
        if "=" in arg:
            key, _, raw_value = arg.partition("=")
            if key not in config.metrics:
                result.errors.append(f"Unknown metric '{key}'")
                continue

            try:
                value = float(raw_value)
            except ValueError:
                result.errors.append(f"'{raw_value}' is not a number for {key}")
                continue

            metric = config.metrics[key]
            if not metric["min"] <= value <= metric["max"]:
                result.errors.append(f"{key} must be between {metric['min']} and {metric['max']}")
                continue

            result.metrics[key] = value
            continue

        # habit: bare word
        if arg in config.habits:
            if arg not in result.habits:
                result.habits.append(arg)
        else:
            result.errors.append(f"Unknown habit '{arg}'")

    return result


def save_parsed_log(day: str, parsed: ParsedLog) -> None:
    for key, value in parsed.metrics.items():
        database_handler.save_metric(day, key, value)
    for key in parsed.habits:
        database_handler.save_habit(day, key)


def format_saved_summary(parsed: ParsedLog, config: TrackerConfig) -> str:
    parts = [f"{config.metrics[k]['label']}: {v:g}" for k, v in parsed.metrics.items()]
    parts += [f"✅ {config.habits[h]}" for h in parsed.habits]
    return "\n".join(parts)


def format_tracker_help(config: TrackerConfig) -> str:
    metric_lines = [f"  {key}=N  ({m['label']}, {m['min']}-{m['max']})" for key, m in config.metrics.items()]
    habit_lines = [f"  {key}  ({label})" for key, label in config.habits.items()]
    return "Metrics:\n" + "\n".join(metric_lines) + "\n\nHabits:\n" + "\n".join(habit_lines)
