"""
Thin wrapper around the Todoist API v1.

Only reads data: open tasks for a filter (today, overdue) and tasks completed
in a date range. If no token is set, every function returns an empty list so
the rest of the app keeps working without Todoist.
"""

from datetime import datetime

import requests

from modules.constants import TODOIST_API_TOKEN, logger

BASE_URL = "https://api.todoist.com/api/v1"
REQUEST_TIMEOUT = 15


def _get(path: str, params: dict) -> dict:
    response = requests.get(
        f"{BASE_URL}{path}",
        headers={"Authorization": f"Bearer {TODOIST_API_TOKEN}"},
        params=params,
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    return response.json()


def _get_all_pages(path: str, params: dict, items_key: str) -> list[dict]:
    """Todoist v1 paginates with next_cursor, keep fetching until it's empty."""
    items: list[dict] = []
    cursor = None

    while True:
        page_params = {**params, "cursor": cursor} if cursor else params
        data = _get(path, page_params)
        items.extend(data.get(items_key, []))
        cursor = data.get("next_cursor")
        if not cursor:
            return items


def get_tasks(filter_query: str) -> list[dict]:
    """Open tasks matching a Todoist filter, e.g. 'today' or 'overdue'."""
    if not TODOIST_API_TOKEN:
        logger.warning("TODOIST_API_TOKEN not set, skipping Todoist")
        return []

    try:
        return _get_all_pages("/tasks/filter", {"query": filter_query}, items_key="results")
    except requests.RequestException as e:
        logger.error(f"Failed to fetch Todoist tasks for '{filter_query}': {e}")
        return []


def get_completed_tasks(since: datetime, until: datetime) -> list[dict]:
    """Tasks completed between two datetimes (Todoist allows max 3 months)."""
    if not TODOIST_API_TOKEN:
        logger.warning("TODOIST_API_TOKEN not set, skipping Todoist")
        return []

    params = {"since": since.isoformat(), "until": until.isoformat()}
    try:
        return _get_all_pages("/tasks/completed/by_completion_date", params, items_key="items")
    except requests.RequestException as e:
        logger.error(f"Failed to fetch completed Todoist tasks: {e}")
        return []
