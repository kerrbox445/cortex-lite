from modules import database_handler


def test_metric_upsert_keeps_latest_value(temp_db):
    database_handler.save_metric("2026-12-01", "energy", 4)
    database_handler.save_metric("2026-12-01", "energy", 7)

    assert database_handler.get_metrics("2026-12-01", "2026-12-01") == {"2026-12-01": {"energy": 7.0}}


def test_habit_saved_once(temp_db):
    database_handler.save_habit("2026-12-01", "reading")
    database_handler.save_habit("2026-12-01", "reading")

    assert database_handler.get_habits("2026-12-01", "2026-12-01") == {"2026-12-01": ["reading"]}


def test_range_filter(temp_db):
    database_handler.save_journal_entry("2026-11-30", "outside range")
    database_handler.save_journal_entry("2026-12-01", "first")
    database_handler.save_journal_entry("2026-12-01", "second")

    entries = database_handler.get_journal_entries("2026-12-01", "2026-12-07")

    assert entries == {"2026-12-01": ["first", "second"]}
