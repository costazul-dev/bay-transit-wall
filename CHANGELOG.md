# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed
- Hardware backend: import `rgbmatrix.graphics` explicitly, pass
  `display.hardware.rgb_sequence` to the matrix for BGR-wired panels, and space
  rows so the last one ends at the panel's bottom edge.

### Changed
- `docs/PiSetup.md` documents the verified Pi 4 / Debian 13 (trixie) setup: building
  the `rgbmatrix` bindings into the virtualenv with CMake and Pillow's `Imaging.h`,
  `rgb_sequence: BGR` for the Adafruit 6484, and powering the Pi through the HAT's
  DC jack.
- `README.md` requires Python 3.11 or newer instead of exactly 3.11.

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
