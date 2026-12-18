from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from display.layout import Row
from night import next_resume_at, parse_clock, service_ended

PACIFIC = ZoneInfo("America/Los_Angeles")


def row(text: str) -> Row:
    return Row(line="22", badge_color="blue", text=text, text_color="gray" if text == "--" else "white")


def test_service_ended_when_every_row_is_empty_on_fresh_data():
    assert service_ended([row("--"), row("--"), row("--")], [False, False, False])


def test_service_not_ended_when_any_row_has_times():
    assert not service_ended([row("--"), row("4, 12"), row("--")], [False, False, False])


def test_service_not_ended_when_any_row_is_stale():
    assert not service_ended([row("--"), row("--"), row("--")], [False, True, False])


@pytest.mark.parametrize(
    "entered, expected",
    [
        (datetime(2026, 12, 18, 23, 40), datetime(2026, 12, 19, 5, 0)),
        (datetime(2026, 12, 19, 1, 10), datetime(2026, 12, 19, 5, 0)),
        (datetime(2026, 12, 19, 5, 30), datetime(2026, 12, 20, 5, 0)),
    ],
)
def test_next_resume_at(entered, expected):
    # Entered as UTC instants, as `main.py` passes `datetime.now(timezone.utc)`.
    entered_at = entered.replace(tzinfo=PACIFIC).astimezone(timezone.utc)
    assert next_resume_at(entered_at, "05:00", PACIFIC) == expected.replace(tzinfo=PACIFIC)


def test_next_resume_at_exactly_at_resume_time_is_the_next_day():
    entered_at = datetime(2026, 12, 19, 5, 0, tzinfo=PACIFIC)
    assert next_resume_at(entered_at, "05:00", PACIFIC) == datetime(2026, 12, 20, 5, 0, tzinfo=PACIFIC)


def test_next_resume_at_keeps_local_time_across_dst():
    # US DST starts 2027-03-14 at 02:00; 05:00 PDT is 12:00 UTC, not 13:00.
    entered_at = datetime(2027, 3, 13, 23, 40, tzinfo=PACIFIC)
    resume = next_resume_at(entered_at, "05:00", PACIFIC)
    assert resume.astimezone(timezone.utc) == datetime(2027, 3, 14, 12, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("value", ["5:00", "24:00", "05:60", "0500", "", None])
def test_parse_clock_rejects_non_hh_mm(value):
    with pytest.raises(ValueError):
        parse_clock(value)
