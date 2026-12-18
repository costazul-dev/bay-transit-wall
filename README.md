# bay-transit-wall

## Overview

Polls the 511 SF Bay `StopMonitoring` API for three Muni lines and draws
departure countdowns on a 128x64 HUB75 RGB LED matrix (Adafruit product 6484)
driven by a Raspberry Pi.

| Row | Line | Mode       | Badge |
|-----|------|------------|-------|
| 1   | 22   | Bus        | Blue  |
| 2   | 14   | Bus        | Blue  |
| 3   | N    | Muni Metro | Red   |

Each row shows one direction, set by the configured `stop_code`. When a stop code serves both directions, the row's optional `direction` (the 511 `DirectionRef`, such as `"S"`) keeps only that direction.

## Repository Layout

```
main.py                  Orchestrator: load config, fetch, render, loop
night.py                 When night mode starts and when fetching resumes
state.py                 Saved fetch schedule, cached arrivals and night mode
transit/                 511 API access and response parsing
display/                 Layout and rendering on the LED matrix
display/designs.py       Candidate layouts A-E drawn from showcase cards
display/showcase.py      Sample cards and timing for showcase mode
display/night.py         Night scene: 24-hour clock, moon, stars, sleeping monkey
assets/                  PNG pixel art drawn on the display
assets/icons/            Vehicle icons for layouts D and E
assets/night/            Moon, branch, monkey and z sprites for the night scene
fonts/                   BDF fonts
tests/                   pytest suite
tests/fixtures/          Trimmed real 511 responses, stop and trip IDs anonymized, times shifted
docs/                    Pi setup guide and layout specs
docs/LayoutSpecs.md      Coordinates, fonts, and colors of the candidate layouts
deploy/                  systemd unit for the Pi
config.yaml.example      Example app config; copy to config.yaml
.env.example             Example secrets file; copy to .env
requirements.txt         Runtime dependencies
requirements-dev.txt     Runtime + development dependencies
```

`config.yaml` and `.env` are local-only and ignored by git.

## Local Development (macOS)

Requires Python 3.11 or newer. Raspberry Pi OS Bookworm ships 3.11; Debian 13
(trixie), used on the verified Pi 4, ships 3.13.
On macOS the display is rendered with `RGBMatrixEmulator` instead of real hardware.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

cp config.yaml.example config.yaml   # set stop codes; keep display.backend: emulator
cp .env.example .env                 # set API_511_KEY

python main.py                       # or: python main.py --config path/to/config.yaml
pytest
```

`main.py` logs to stdout. A line with no upcoming arrivals shows a gray `--`.
A failed fetch for a stop is logged and the previous arrivals are kept; once
they are older than twice the fetch interval the row's times, or its `--`, turn
yellow.

After each fetch round `main.py` saves the fetch schedule and cached arrivals to
`state_path`, and reloads them at startup, so a restart keeps the rows and does
not refetch before the interval is up. `/run` does not exist on macOS: point
`state_path` at a writable path such as `tmp/state.json` there. A `config.yaml`
copied before this key existed fails validation until `state_path` is added.

511 keys are limited to 60 requests/hour by default. The fetch interval is
derived from the number of distinct stop codes and `api.max_requests_per_hour`
(default `50`).

### Night Mode

When service ends overnight, `main.py` switches to the night scene (see
`--night` below). Night mode starts on the first fetch round where every row
shows `--` and no row is stale, so failing fetches never trigger it. The panel
cuts to `display.night_brightness` (default `15`) with no fade, and the scene
redraws every `night.tick_seconds`.

No 511 requests are made during night mode. Fetching resumes at
`night.resume_polling`, a 24-hour local time (default `"05:00"`), on the usual
interval while the night scene stays up. The board returns to departures at
`display.brightness` on the first round where any row has arrivals.
`night.resume_polling` and the clock use the system's local time zone, so set
it on the Pi (see [docs/PiSetup.md](docs/PiSetup.md)). The pause is saved with
the rest of the state, so a restart during the night does not fetch. A
`config.yaml` copied before night mode existed fails validation until the
`night` section and `display.night_brightness` are added; see
`config.yaml.example`.

### Showcase Mode

Showcase mode draws the five candidate layouts in
[docs/LayoutSpecs.md](docs/LayoutSpecs.md) with hard-coded sample data, so the
layouts can be compared in the emulator at `http://localhost:8888`. It makes no
511 requests and needs no API key.

```bash
python main.py --showcase            # cycle layouts A-E, 15 s each
python main.py --layout C            # hold one layout
python main.py --stale               # draw times in yellow, as for stale data
python main.py --night               # preview the night scene with the local time
```

`--layout` and `--stale` each imply `--showcase` and can be combined. Rotating
layouts (A, C, D) switch lines every 5 s. A `config.yaml` copied before showcase
mode existed needs `gray: [120, 120, 120]` and `dim: [60, 60, 60]` added to
`colors`; see `config.yaml.example`.

`--night` draws the night scene from `display/night.py` instead: the local time
as a 24-hour clock, a moon, twinkling stars, and a monkey asleep on a branch,
breathing once every 6 s. The art is drafted in `assets/night/`
(`moon.png`, `branch.png`, `monkey_0.png` to `monkey_3.png`, `z_0.png`,
`z_1.png`) and can be redrawn in Pixelorama following the steps below.

### Assets

Pixel art is drawn in Pixelorama and stored as PNG in `assets/`. One image
pixel is one LED.

1. Draw at the exact size the art will occupy, no larger than the 128x64 panel.
2. Export as PNG at 1x scale with a transparent background.
3. Save to `assets/<name>.png`.
4. Load it with `display.image.load_image` and draw it with
   `display.render.draw_image(canvas, image, x, y)`.

Fully transparent pixels are skipped, so whatever is already on the canvas
shows through; every other pixel is drawn with its RGB value as-is.

## Running Tests

```bash
pytest
```

## Raspberry Pi Deployment

See [docs/PiSetup.md](docs/PiSetup.md) for hardware constraints, building the
`rgbmatrix` bindings, configuration, and installing the systemd unit in
`deploy/bay-transit-wall.service`.

## Reference

- [511 SF Bay Open Data Specification - Transit](https://511.org/media/6657/show)

## License

Released under the [MIT License](LICENSE).

The BDF fonts in `fonts/` are public-domain X11 "Misc Fixed" fonts and are not covered
by the MIT License; see [`fonts/README.md`](fonts/README.md).
