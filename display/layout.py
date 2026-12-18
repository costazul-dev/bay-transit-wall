"""Build display rows (route badge + countdown text) from cached arrivals.

Pure functions: every caller passes `now`, so nothing here reads the clock.
"""

import math
from dataclasses import dataclass
from datetime import datetime

from transit.parse import Arrival


@dataclass(frozen=True)
class Row:
    line: str
    badge_color: str
    text: str
    text_color: str


def minutes_until(expected: datetime, now: datetime) -> int:
    """Whole minutes from `now` to `expected`, rounded down."""
    return math.floor((expected - now).total_seconds() / 60)


def next_minutes(
    arrivals: list[Arrival],
    line: str,
    now: datetime,
    limit: int = 3,
    direction: str | None = None,
    grace_seconds: float = 0,
) -> list[int]:
    """Upcoming countdowns for `line`, soonest first, at most `limit`.

    An arrival stays for `grace_seconds` after its predicted time and shows as `0`, so a bus
    running behind its last fetched prediction is not dropped while it is still approaching.
    Arrivals further past due are dropped. The default of `0` keeps only arrivals not yet
    due; the effective default comes from `display.arrival_grace_seconds` in `main.py`.

    When `direction` is given, only arrivals whose `DirectionRef` matches it are counted.
    """
    minutes = (
        max(0, minutes_until(a.expected, now))
        for a in arrivals
        if a.line == line
        and (direction is None or a.direction == direction)
        and (a.expected - now).total_seconds() >= -grace_seconds
    )
    return sorted(minutes)[:limit]


def is_stale(last_success: datetime | None, now: datetime, max_age_seconds: float) -> bool:
    """True when there has been no successful fetch, or the last one is older than `max_age_seconds`."""
    if last_success is None:
        return True
    return (now - last_success).total_seconds() > max_age_seconds


def format_times(minutes: list[int]) -> str:
    """`"3, 11, 24"`, or `"--"` when there are no upcoming arrivals."""
    if not minutes:
        return "--"
    return ", ".join(str(m) for m in minutes)


def build_row(
    row_config: dict,
    arrivals: list[Arrival],
    last_success: datetime | None,
    now: datetime,
    max_age_seconds: float,
    grace_seconds: float = 0,
) -> Row:
    """One display row; text is yellow when the stop's data is stale, gray when the line has no
    arrivals, and white otherwise."""
    minutes = next_minutes(
        arrivals, row_config["line"], now, direction=row_config.get("direction"), grace_seconds=grace_seconds
    )
    stale = is_stale(last_success, now, max_age_seconds)
    return Row(
        line=row_config["line"],
        badge_color=row_config["color"],
        text=format_times(minutes),
        text_color="yellow" if stale else "gray" if not minutes else "white",
    )


def build_rows(
    rows_config: list[dict],
    arrivals_by_stop: dict[str, list[Arrival]],
    last_success_by_stop: dict[str, datetime | None],
    now: datetime,
    max_age_seconds: float,
    grace_seconds: float = 0,
) -> list[Row]:
    """Build every configured row, looking up arrivals and freshness by each row's `stop_code`."""
    return [
        build_row(
            row_config,
            arrivals_by_stop.get(row_config["stop_code"], []),
            last_success_by_stop.get(row_config["stop_code"]),
            now,
            max_age_seconds,
            grace_seconds,
        )
        for row_config in rows_config
    ]
