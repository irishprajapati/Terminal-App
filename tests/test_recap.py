from datetime import date

from planner.recap import build_recap, month_range, week_range, write_recap


def row(day, task, status):
    return {"date": day, "task": task, "status": status}


ROWS = [
    row("2027-01-04", "gym", "done"),
    row("2027-01-04", "code", "done"),
    row("2027-01-05", "gym", "partial"),
    row("2027-01-05", "code", "missed"),
    row("2027-01-06", "code", None),       # planned, never reviewed
    row("2027-01-11", "gym", "done"),      # next week
]


def test_week_and_month_ranges():
    assert week_range(date(2027, 1, 6)) == (date(2027, 1, 4), date(2027, 1, 10))
    assert month_range(date(2027, 2, 10)) == (date(2027, 2, 1), date(2027, 2, 28))
    assert month_range(date(2026, 12, 31)) == (date(2026, 12, 1), date(2026, 12, 31))


def test_counts_and_rate():
    r = build_recap(ROWS, date(2027, 1, 4), date(2027, 1, 10))
    assert (r["planned"], r["done"], r["partial"], r["missed"], r["unreviewed"]) == (5, 2, 1, 1, 1)
    assert r["completion_rate"] == 62.5
    assert len(r["completed"]) == 2
    assert [x["status"] for x in r["not_completed"]] == ["partial", "missed", None]


def test_empty_period():
    r = build_recap([], date(2027, 1, 4), date(2027, 1, 10))
    assert r["planned"] == 0 and r["completion_rate"] is None


def test_recaps_are_saved_per_user_and_period(tmp_path):
    r = build_recap(ROWS, date(2027, 1, 4), date(2027, 1, 10))
    week = write_recap(r, tmp_path, 1, "2027-W01")
    month = write_recap(r, tmp_path, 2, "2027-01")
    assert week == tmp_path / "1" / "weekly" / "2027-W01.md"
    assert month == tmp_path / "2" / "monthly" / "2027-01.md"
    text = week.read_text()
    assert "## Done" in text and "## Not completed" in text and "62.5%" in text
