"""Decide when night mode starts and when fetching resumes.

Night mode starts once every row is out of service on fresh data, and no 511 requests are
made until `night.resume_polling` in local time. Pure functions: every caller passes the
time, so nothing here reads the clock.
"""

import re
from datetime import datetime, time, timedelta, tzinfo

from display.layout import Row

CLOCK_PATTERN = re.compile(r"([01]\d|2[0-3]):([0-5]\d)")


def parse_clock(value: str) -> time:
    """The `time` for a 24-hour `"HH:MM"` string; raises `ValueError` for anything else."""
    match = CLOCK_PATTERN.fullmatch(value) if isinstance(value, str) else None
    if match is None:
        raise ValueError(f"{value!r} is not a 24-hour HH:MM time")
    return time(int(match.group(1)), int(match.group(2)))


def service_ended(rows: list[Row], stale_flags: list[bool]) -> bool:
    """True when every row shows `"--"` and no row's data is stale.

    A stale row's `"--"` may only mean the fetches are failing, so it never counts as the
    end of service.
    """
    return bool(rows) and all(row.text == "--" for row in rows) and not any(stale_flags)


def next_resume_at(entered_at: datetime, resume_polling: str, tz: tzinfo | None) -> datetime:
    """The first `resume_polling` (`"HH:MM"`) in `tz` strictly after the aware `entered_at`.

    `tz=None` means the system's local timezone, which follows its DST rules.
    """
    clock = parse_clock(resume_polling)
    local_date = entered_at.astimezone(tz).date()
    for days in (0, 1):
        naive = datetime.combine(local_date + timedelta(days=days), clock)
        candidate = naive.replace(tzinfo=tz) if tz is not None else naive.astimezone()
        if candidate > entered_at:
            return candidate
    raise AssertionError("unreachable: a clock time recurs within a day")
