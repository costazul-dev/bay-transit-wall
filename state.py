"""Persist the fetch schedule, cached arrivals and night mode so a restart neither refetches early nor blanks the rows.

The file lives under `/run` on the Pi: it survives service restarts but not reboots, and a
missing or unreadable file is a cold start.
"""

import json
import logging
import os
from datetime import datetime

from transit.parse import Arrival

logger = logging.getLogger("bay_transit_wall")


def _encode_time(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _decode_time(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value is not None else None


def save_state(
    path: str,
    next_fetch_at: datetime | None,
    arrivals_by_stop: dict[str, list[Arrival]],
    last_success_by_stop: dict[str, datetime | None],
    night_until: datetime | None = None,
) -> None:
    """Write the state to `path` through `path + ".tmp"`, so a crash mid-write leaves the previous file intact.

    `night_until` is when night mode stops pausing fetches, or `None` outside night mode.
    """
    payload = {
        "next_fetch_at": _encode_time(next_fetch_at),
        "arrivals_by_stop": {
            stop_code: [
                {
                    "line": arrival.line,
                    "stop_code": arrival.stop_code,
                    "expected": arrival.expected.isoformat(),
                    "direction": arrival.direction,
                }
                for arrival in arrivals
            ]
            for stop_code, arrivals in arrivals_by_stop.items()
        },
        "last_success_by_stop": {
            stop_code: _encode_time(last_success) for stop_code, last_success in last_success_by_stop.items()
        },
        "night_until": _encode_time(night_until),
    }
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as file:
        json.dump(payload, file)
    os.replace(tmp_path, path)


def load_state(
    path: str,
) -> tuple[datetime | None, dict[str, list[Arrival]], dict[str, datetime | None], datetime | None]:
    """`(next_fetch_at, arrivals_by_stop, last_success_by_stop, night_until)` from `path`.

    Empty state when the file is missing; also empty, with a warning, when it is unreadable
    or does not parse. A file saved before night mode existed loads with `night_until` `None`.
    """
    empty = (None, {}, {}, None)
    try:
        with open(path, encoding="utf-8") as file:
            payload = json.load(file)
    except FileNotFoundError:
        return empty
    except (OSError, ValueError) as error:
        logger.warning("state file %s is unreadable; starting cold: %s", path, error)
        return empty
    try:
        next_fetch_at = _decode_time(payload["next_fetch_at"])
        arrivals_by_stop = {
            stop_code: [
                Arrival(
                    line=item["line"],
                    stop_code=item["stop_code"],
                    expected=datetime.fromisoformat(item["expected"]),
                    direction=item["direction"],
                )
                for item in arrivals
            ]
            for stop_code, arrivals in payload["arrivals_by_stop"].items()
        }
        last_success_by_stop = {
            stop_code: _decode_time(last_success)
            for stop_code, last_success in payload["last_success_by_stop"].items()
        }
        night_until = _decode_time(payload.get("night_until"))
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        logger.warning("state file %s does not parse; starting cold: %s", path, error)
        return empty
    return next_fetch_at, arrivals_by_stop, last_success_by_stop, night_until
