import sys
from pathlib import Path

import pytest

# make `modules` importable when running pytest from the repo root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules import constants, database_handler  # noqa: E402


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    """Fresh SQLite file per test, the real data/cortex.db is never touched."""
    monkeypatch.setattr(constants, "DB_PATH", tmp_path / "test.db")
    database_handler.init_db()
    return tmp_path / "test.db"


@pytest.fixture
def no_todoist(monkeypatch):
    """Stub Todoist so tests never hit the network."""
    from modules import todoist_handler

    monkeypatch.setattr(todoist_handler, "get_tasks", lambda query: [{"content": "Send invoice"}])
    monkeypatch.setattr(todoist_handler, "get_completed_tasks", lambda since, until: [])


class FakeProvider:
    """LLM stand-in that records the prompt it received."""

    def __init__(self, answer="Tomorrow: sleep before midnight."):
        self.answer = answer
        self.last_prompt = None

    def complete(self, prompt):
        self.last_prompt = prompt
        return self.answer
