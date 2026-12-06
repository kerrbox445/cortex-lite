from modules.tracker_handler import load_tracker_config, parse_log_args

config = load_tracker_config()


def test_parses_metrics_and_habits():
    parsed = parse_log_args(["sleep=7.5", "energy=6", "workout", "reading"], config)

    assert parsed.metrics == {"sleep": 7.5, "energy": 6.0}
    assert parsed.habits == ["workout", "reading"]
    assert parsed.errors == []


def test_input_is_case_insensitive():
    parsed = parse_log_args(["SLEEP=8", "Workout"], config)

    assert parsed.metrics == {"sleep": 8.0}
    assert parsed.habits == ["workout"]


def test_rejects_unknown_keys():
    parsed = parse_log_args(["steps=9000", "juggling"], config)

    assert parsed.metrics == {}
    assert parsed.habits == []
    assert len(parsed.errors) == 2


def test_rejects_out_of_range_and_non_numeric():
    parsed = parse_log_args(["energy=11", "sleep=lots"], config)

    assert parsed.metrics == {}
    assert any("between" in e for e in parsed.errors)
    assert any("not a number" in e for e in parsed.errors)


def test_duplicate_habit_counted_once():
    parsed = parse_log_args(["workout", "workout"], config)

    assert parsed.habits == ["workout"]
