from conftest import FakeProvider

from modules import database_handler
from modules.ai_handler import LLMError
from modules.digest_handler import build_digest, generate_insight
from modules.utils import today_str


def test_insight_prompt_contains_tracked_data(temp_db, no_todoist):
    today = today_str()
    database_handler.save_metric(today, "sleep", 5.5)
    database_handler.save_habit(today, "workout")
    database_handler.save_journal_entry(today, "Felt tired after lunch")

    provider = FakeProvider()
    answer = generate_insight(provider, days=3)

    assert answer == provider.answer
    assert "sleep=5.5" in provider.last_prompt
    assert "Workout" in provider.last_prompt
    assert "Felt tired after lunch" in provider.last_prompt
    assert "Send invoice" in provider.last_prompt  # overdue task from the Todoist stub


def test_digest_shows_trackers_and_insight(temp_db, no_todoist):
    database_handler.save_metric(today_str(), "energy", 8)

    digest = build_digest(FakeProvider("Tomorrow: keep it up."), days=7)

    assert "Energy: <b>8</b>" in digest
    assert "Overdue: <b>1</b>" in digest
    assert "Tomorrow: keep it up." in digest


def test_digest_still_builds_when_llm_fails(temp_db, no_todoist):
    class BrokenProvider:
        def complete(self, prompt):
            raise LLMError("CLI not found")

    digest = build_digest(BrokenProvider(), days=7)

    assert "Cortex Daily Digest" in digest
    assert "AI insight unavailable" in digest


def test_llm_output_is_html_escaped(temp_db, no_todoist):
    digest = build_digest(FakeProvider("Use <b> tags & stuff"), days=1)

    assert "Use &lt;b&gt; tags &amp; stuff" in digest
