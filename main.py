"""Orchestrator: load config, fetch arrivals on the polling interval, redraw rows from the cache.

Fetching and drawing run on separate cadences. Each stop is fetched every
`fetch_interval_seconds` to stay under the 511 hourly cap; rows are redrawn every
`display.redraw_seconds` from cached arrivals so countdowns keep ticking between fetches.

Once every row is out of service on fresh data, the board switches to the night scene at
`display.night_brightness` and stops fetching until `night.resume_polling` in local time
(see `night.py`). From then on it fetches on the usual interval, still drawing the night
scene, and returns to departures on the first round where any row has arrivals.

On the first `first_boot.plays` starts with `first_boot.enabled`, the animation named in
`first_boot.animation` (`display/welcome.py` by default) plays before the loop and ends on
the live rows; a counter in a marker file keeps it from playing again (see `first_boot.py`).

`--showcase` instead cycles the candidate layouts in `display/designs.py` with sample
data and makes no API requests. `--night` likewise draws only the night scene from
`display/night.py`, for previewing its art, and `--first-boot` plays the first boot
animation in a loop with sample rows, never touching the marker.
"""

import argparse
import logging
import sys
import time
from datetime import datetime, timedelta, timezone

from config import load_api_key, load_config
from display.animation import load_animation, play, play_safely
from display.designs import DESIGNS, load_icons
from display.layout import Row, build_rows, format_times, is_stale
from display.night import draw_night, load_night_assets
from display.render import create_matrix, draw_rows, load_backend, load_font, load_fonts, show
from display.showcase import LAYOUT_SECONDS, LAYOUTS, LINE_SECONDS, SAMPLE_CARDS, TICK_SECONDS, showcase_frame
from first_boot import plays_so_far, record_play
from night import next_resume_at, service_ended
from state import load_state, save_state
from transit.fetch import fetch_interval_seconds, get_stop_monitoring
from transit.parse import Arrival, parse_arrivals

logger = logging.getLogger("bay_transit_wall")


def unique_stops(rows_config: list[dict]) -> list[str]:
    """Distinct `stop_code` values in the order rows list them."""
    return list(dict.fromkeys(row["stop_code"] for row in rows_config))


def refresh_stop(api_key: str, agency: str, stop_code: str) -> list[Arrival]:
    """Fetch and parse current arrivals for one stop."""
    return parse_arrivals(get_stop_monitoring(api_key, agency, stop_code))


def refresh_all(
    api_key: str,
    agency: str,
    stops: list[str],
    arrivals_by_stop: dict[str, list[Arrival]],
    last_success_by_stop: dict[str, datetime | None],
    now: datetime,
) -> None:
    """Refresh every stop in place; a failed stop is logged and keeps its previous arrivals."""
    for stop_code in stops:
        try:
            arrivals = refresh_stop(api_key, agency, stop_code)
        except Exception:
            logger.exception("fetch failed for stop %s; keeping previous arrivals", stop_code)
            continue
        arrivals_by_stop[stop_code] = arrivals
        last_success_by_stop[stop_code] = now
        logger.info("fetched %d arrivals for stop %s", len(arrivals), stop_code)
        for arrival in arrivals:
            if arrival.expected < now:
                logger.info(
                    "past due: line %s at stop %s, %.0fs past due",
                    arrival.line,
                    stop_code,
                    (now - arrival.expected).total_seconds(),
                )


def run_showcase(config: dict, pinned: str | None, stale: bool) -> None:
    """Cycle the candidate layouts with sample cards, or hold `pinned`; no API key or 511 requests."""
    colors = config["colors"]
    backend = load_backend(config["display"]["backend"])
    matrix = create_matrix(backend, config["display"])
    canvas = matrix.CreateFrameCanvas()
    fonts = load_fonts(backend)
    icons = load_icons(colors)

    shown: str | None = None
    start = time.monotonic()
    while True:
        layout, active = showcase_frame(time.monotonic() - start, LAYOUT_SECONDS, LINE_SECONDS, pinned)
        if layout != shown:
            logger.info("showcase: layout %s", layout)
            shown = layout
        DESIGNS[layout](canvas, backend, fonts, icons, SAMPLE_CARDS, active, colors, stale)
        canvas = show(matrix, canvas)
        time.sleep(TICK_SECONDS)


def run_night(config: dict) -> None:
    """Draw the night scene with the local time in a loop; no API key or 511 requests."""
    colors = config["colors"]
    backend = load_backend(config["display"]["backend"])
    matrix = create_matrix(backend, config["display"])
    canvas = matrix.CreateFrameCanvas()
    fonts = load_fonts(backend)
    assets = load_night_assets()

    start = time.monotonic()
    while True:
        draw_night(canvas, backend, fonts, assets, datetime.now(), time.monotonic() - start, colors)
        canvas = show(matrix, canvas)
        time.sleep(config["night"]["tick_seconds"])


def sample_rows(rows_config: list[dict]) -> list[Row]:
    """The configured lines with the sample countdowns from `SAMPLE_CARDS`, for previews."""
    return [
        Row(row["line"], row["color"], format_times(list(SAMPLE_CARDS[index % len(SAMPLE_CARDS)].minutes)), "white")
        for index, row in enumerate(rows_config)
    ]


def run_first_boot(config: dict) -> None:
    """Play the first boot animation in a loop with sample rows; no API key, 511 requests or marker."""
    backend = load_backend(config["display"]["backend"])
    matrix = create_matrix(backend, config["display"])
    canvas = matrix.CreateFrameCanvas()
    rows = sample_rows(config["rows"])
    name = (config.get("first_boot") or {}).get("animation") or "display.welcome"
    animation = load_animation(name)(config, lambda: rows)
    while True:
        logger.info("first boot preview: playing %s", name)
        canvas = play(matrix, canvas, animation)
        time.sleep(3)


def main() -> None:
    parser = argparse.ArgumentParser(description="Muni departure board for an RGB LED matrix")
    parser.add_argument("--config", default="config.yaml", help="path to the YAML config (default: config.yaml)")
    parser.add_argument("--showcase", action="store_true", help="cycle the candidate layouts with sample data")
    parser.add_argument("--layout", choices=LAYOUTS, help="pin one candidate layout (implies --showcase)")
    parser.add_argument("--stale", action="store_true", help="draw showcase times in yellow (implies --showcase)")
    parser.add_argument("--night", action="store_true", help="preview the night scene with the local time")
    parser.add_argument("--first-boot", action="store_true", help="preview the first boot animation in a loop")
    args = parser.parse_args()

    logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    try:
        config = load_config(args.config)
    except ValueError as error:
        logger.error("%s: %s", args.config, error)
        sys.exit(2)
    if args.night:
        run_night(config)
        return
    if args.first_boot:
        run_first_boot(config)
        return
    if args.showcase or args.layout or args.stale:
        run_showcase(config, args.layout, args.stale)
        return

    api_key = load_api_key()
    agency = config["api"]["agency"]
    rows_config = config["rows"]
    display_config = config["display"]
    night_config = config["night"]
    colors = config["colors"]

    stops = unique_stops(rows_config)
    interval = fetch_interval_seconds(len(stops), config["api"]["max_requests_per_hour"])
    max_age_seconds = 2 * interval
    grace_seconds = display_config.get("arrival_grace_seconds", 60)
    logger.info("polling %d stops every %.0fs", len(stops), interval)

    backend = load_backend(display_config["backend"])
    matrix = create_matrix(backend, display_config)
    canvas = matrix.CreateFrameCanvas()
    font = load_font(backend, display_config["font"])
    fonts = load_fonts(backend)
    night_assets = load_night_assets()

    state_path = config["state_path"]
    arrivals_by_stop: dict[str, list[Arrival]]
    last_success_by_stop: dict[str, datetime | None]
    night_until: datetime | None
    next_fetch_at, arrivals_by_stop, last_success_by_stop, night_until = load_state(state_path)
    # A schedule further out than one interval comes from a changed config or a clock jump;
    # honoring it could postpone fetching indefinitely.
    if next_fetch_at is not None and next_fetch_at > datetime.now(timezone.utc) + timedelta(seconds=interval):
        logger.info("discarding saved next fetch at %s; more than one interval away", next_fetch_at.isoformat())
        next_fetch_at = None
    # `next_resume_at` is always within a day; anything later is a clock jump.
    if night_until is not None and night_until > datetime.now(timezone.utc) + timedelta(days=1):
        logger.info("discarding saved night mode until %s; more than a day away", night_until.isoformat())
        night_until = None
    night_started = time.monotonic()
    if night_until is not None:
        matrix.brightness = display_config["night_brightness"]
        logger.info("resuming night mode until %s", night_until.astimezone().isoformat())

    first_boot = config.get("first_boot") or {}
    if first_boot.get("enabled") and plays_so_far(first_boot["marker_path"]) < first_boot["plays"]:
        # Fetch first, so the animation's board scene ends on real countdowns.
        now = datetime.now(timezone.utc)
        refresh_all(api_key, agency, stops, arrivals_by_stop, last_success_by_stop, now)
        next_fetch_at = now + timedelta(seconds=interval)
        night_until = None
        matrix.brightness = display_config["brightness"]

        def live_rows() -> list[Row]:
            return build_rows(
                rows_config, arrivals_by_stop, last_success_by_stop, datetime.now(timezone.utc), max_age_seconds, grace_seconds
            )

        logger.info("first boot: playing %s", first_boot["animation"])
        canvas, played = play_safely(matrix, canvas, first_boot["animation"], config, live_rows)
        if played:
            record_play(first_boot["marker_path"], first_boot.get("remount") or None)
        try:
            save_state(state_path, next_fetch_at, arrivals_by_stop, last_success_by_stop, night_until)
        except OSError as error:
            logger.warning("could not save state to %s: %s", state_path, error)

    while True:
        now = datetime.now(timezone.utc)
        paused = night_until is not None and now < night_until
        if not paused and (next_fetch_at is None or now >= next_fetch_at):
            refresh_all(api_key, agency, stops, arrivals_by_stop, last_success_by_stop, now)
            next_fetch_at = now + timedelta(seconds=interval)
            rows = build_rows(rows_config, arrivals_by_stop, last_success_by_stop, now, max_age_seconds, grace_seconds)
            stale_flags = [
                is_stale(last_success_by_stop.get(row_config["stop_code"]), now, max_age_seconds)
                for row_config in rows_config
            ]
            ended = service_ended(rows, stale_flags)
            if ended and night_until is None:
                night_until = next_resume_at(now, night_config["resume_polling"], None)
                night_started = time.monotonic()
                matrix.brightness = display_config["night_brightness"]
                logger.info("entering night mode until %s", night_until.isoformat())
            elif not ended and night_until is not None:
                night_until = None
                matrix.brightness = display_config["brightness"]
                logger.info("leaving night mode")
            try:
                save_state(state_path, next_fetch_at, arrivals_by_stop, last_success_by_stop, night_until)
            except OSError as error:
                logger.warning("could not save state to %s: %s", state_path, error)

        if night_until is not None:
            elapsed = time.monotonic() - night_started
            draw_night(canvas, backend, fonts, night_assets, datetime.now().astimezone(), elapsed, colors)
            canvas = show(matrix, canvas)
            time.sleep(night_config["tick_seconds"])
            continue
        rows = build_rows(rows_config, arrivals_by_stop, last_success_by_stop, now, max_age_seconds, grace_seconds)
        draw_rows(canvas, backend, font, rows, colors)
        canvas = show(matrix, canvas)
        time.sleep(display_config["redraw_seconds"])


if __name__ == "__main__":
    main()
