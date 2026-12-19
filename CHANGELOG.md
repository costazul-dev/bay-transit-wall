# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- `display.hardware.rotate`: `180` flips the whole image for a panel mounted upside
  down, through the matrix's `Rotate:180` pixel mapper; `0` (the default) leaves it
  as is. `config.py` `validate_config` rejects any other value.
- First boot animation: on the first `first_boot.plays` starts (default `1`), the
  board plays a 15 s welcome from `display/welcome.py` that says what the board is,
  then slides in the configured rows and ends on the live departures. The count
  lives at `first_boot.marker_path` and is written by remounting
  `first_boot.remount` read-write, so it survives reboots and the read-only overlay.
  `first_boot.animation` swaps in a custom module from the git-ignored `custom/`,
  written against `display/animation.py`; `python main.py --first-boot` previews it.
  An animation that fails while it is built or played is logged and skipped, so
  the board goes straight to departures instead of crashing.

### Changed
- Route badges now share one width that fits at least three characters (`38R`),
  with the route centered, so every row's countdown starts in the same column.
  A longer route widens every badge equally. `display/render.py` `draw_rows` and
  `display/animation.py` `board_frame` both use it, so animations that end on
  `board_frame` still match the board pixel for pixel.

### Fixed
- The service now keeps root after the LED matrix starts. `rgbmatrix` switched the
  process to the `daemon` user by default, so saving state to
  `/run/bay-transit-wall` failed with `Permission denied` on every fetch, and the
  first boot play count could not be written to the boot partition.
  `display/render.py` `create_matrix` sets `drop_privileges = False`.

## [0.2.0] - 2026-12-18

### Added
- Night mode: once every row shows `--` on fresh data, `main.py` switches to the
  night scene at `display.night_brightness` and makes no 511 requests until
  `night.resume_polling` local time, then returns to departures on the first fetch
  round with arrivals. `night_until` is persisted so a restart overnight does not fetch.
- `display/night.py` night scene: a 24-hour clock over a crescent moon, twinkling
  stars and a sleeping monkey on a branch, with art in `assets/night/`.
  `main.py --night` previews it with no API key or requests.
- `state.py` persists the fetch schedule and cached arrivals to `state_path` after
  each fetch round, so a restart within one fetch interval neither spends a request
  per stop nor draws stale yellow rows.
- `config.py` `validate_config` checks required keys, row fields, colors, the
  display backend and the font path at startup and reports every problem in one
  error; `main.py` logs it and exits with status `2`.
- `display.arrival_grace_seconds` (default `60`): a just-passed arrival stays on
  the board as `0` for that long instead of being dropped, and past-due arrivals
  are logged at fetch time.
- `docs/PiSetup.md` "Protect the SD Card" and "Updating the Device" sections
  covering the read-only overlay filesystem and how to update the device under it.

### Changed
- `state_path` is a new required config key; `config.yaml.example` defaults it to
  `/run/bay-transit-wall/state.json`.
- `deploy/bay-transit-wall.service` limits restarts to 5 per 10 minutes with a 30s
  delay, starts after `time-sync.target`, and provides a preserved
  `/run/bay-transit-wall` runtime directory. `docs/PiSetup.md` enables
  `systemd-time-wait-sync` and documents recovering from `start-limit-hit`.
- Rows with no upcoming arrivals on fresh data show a gray `--`; yellow is reserved
  for stale data.
- `docs/PiSetup.md` documents the verified Pi 4 / Debian 13 (trixie) setup: building
  the `rgbmatrix` bindings into the virtualenv with CMake and Pillow's `Imaging.h`,
  `rgb_sequence: BGR` for the Adafruit 6484, and powering the Pi through the HAT's
  DC jack.
- `README.md` requires Python 3.11 or newer instead of exactly 3.11.

### Fixed
- Hardware backend: import `rgbmatrix.graphics` explicitly, pass
  `display.hardware.rgb_sequence` to the matrix for BGR-wired panels, and space
  rows so the last one ends at the panel's bottom edge.
- A bad `config.yaml` no longer causes a `KeyError` restart loop that spends a 511
  request per stop on every attempt.

## [0.1.0] - 2026-11-25

### Added
- 511 SF Bay `StopMonitoring` polling for Muni lines 22, 14 and N, with departure
  countdowns drawn on a 128x64 HUB75 RGB LED matrix.
- Per-row `direction` filter for stop codes that serve both directions.
- RGBMatrixEmulator support for local development on macOS.
- `deploy/bay-transit-wall.service` systemd unit for Raspberry Pi deployment.
- MIT `LICENSE` and a License section in `README.md`.
- `fonts/README.md` crediting the public-domain X11 Misc Fixed fonts and their
  source, hzeller/rpi-rgb-led-matrix.

### Changed
- Pinned runtime dependencies in `requirements.txt` and development dependencies in
  `requirements-dev.txt`; verified under Python 3.11 and 3.14.
- Replaced Pillow's deprecated `Image.getdata` with `Image.get_flattened_data` in
  `draw_image`, `recolor_icon` and the showcase tests ahead of its removal in Pillow 14.
