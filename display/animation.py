"""The contract every first boot animation follows, and the player that pushes it to the panel.

An animation is a module that exposes a factory:

    def build(config: dict, rows: Callable[[], list[Row]]) -> Animation

`config` is the parsed `config.yaml`; `rows` returns the board's current rows and is called per
frame, so a final board scene can show live countdowns. The returned object has `seconds`, the
animation's length, and `frame(elapsed)`, which returns the 128x64 RGB Pillow image to show
`elapsed` seconds in. `play` calls `frame` with `seconds` last, so an animation that ends on
`board_frame` hands over to the departure loop with no visible jump.

`display/welcome.py` is the generic welcome. A custom animation goes in `custom/`, which git
ignores, and is named in `first_boot.animation`, e.g. `custom.my_animation`.
"""

import importlib
import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from PIL import BdfFontFile, Image, ImageDraw, ImageFont

from display.layout import Row
from display.render import BADGE_GAP, BADGE_MIN_CHARS, BADGE_PADDING, BADGE_TEXT_RGB, PANEL_HEIGHT, PANEL_WIDTH, row_top, show

FRAME_SECONDS = 1 / 30

logger = logging.getLogger("bay_transit_wall")


class Animation(Protocol):
    seconds: float

    def frame(self, elapsed: float) -> Image.Image:
        """The 128x64 RGB frame `elapsed` seconds in, for `elapsed` in 0-`seconds`."""
        ...


Build = Callable[[dict, Callable[[], list[Row]]], Animation]


def load_animation(name: str) -> Build:
    """The `build` factory of the animation module `name`, e.g. `"display.welcome"`."""
    return importlib.import_module(name).build


def play(matrix, canvas, animation: Animation):
    """Play `animation` once at 30 fps, ending on its frame at `seconds`; returns the next canvas to draw on."""
    start = time.monotonic()
    while True:
        frame_start = time.monotonic()
        elapsed = frame_start - start
        canvas.SetImage(animation.frame(min(elapsed, animation.seconds)))
        canvas = show(matrix, canvas)
        if elapsed >= animation.seconds:
            return canvas
        time.sleep(max(0.0, FRAME_SECONDS - (time.monotonic() - frame_start)))


def play_safely(matrix, canvas, name: str, config: dict, rows: Callable[[], list[Row]]):
    """Load, build and play the animation `name`; returns `(canvas, played)`.

    Any exception from the module, while importing, building or drawing a frame, is logged and
    swallowed with `played` False, so a broken custom animation (e.g. a caption that does not
    fit) skips straight to departures instead of crashing the service into a restart loop.
    """
    try:
        animation = load_animation(name)(config, rows)
        return play(matrix, canvas, animation), True
    except Exception:  # noqa: BLE001 - a custom animation must never take the board down
        logger.exception("first boot: animation %s failed; skipping to departures", name)
        canvas.Clear()
        return canvas, False


def load_pil_font(path: str | Path) -> ImageFont.ImageFont:
    """A BDF font as a Pillow bitmap font, so frames can use the same `fonts/` as the panel."""
    with open(path, "rb") as file:
        return BdfFontFile.BdfFontFile(file).to_imagefont()


def bdf_height(path: str | Path) -> int:
    """The cell height of a BDF font, from its `FONTBOUNDINGBOX`, as the backends report `font.height`."""
    with open(path, encoding="latin-1") as file:
        for line in file:
            if line.startswith("FONTBOUNDINGBOX"):
                return int(line.split()[2])
    raise ValueError(f"{path}: no FONTBOUNDINGBOX")


def board_frame(config: dict, rows: list[Row], offsets: list[float] | None = None) -> Image.Image:
    """`rows` drawn as `display/render.py` `draw_rows` draws them, each shifted right by its offset.

    Uses `display.font`, the same `row_top` spacing, shared badge width, padding and colors, so an animation
    whose last frame is `board_frame(config, rows)` matches the departure board pixel for pixel.
    """
    frame = Image.new("RGB", (PANEL_WIDTH, PANEL_HEIGHT))
    if not rows:
        return frame
    font_path = config["display"]["font"]
    font = _cached_font(font_path)
    height = bdf_height(font_path)
    colors = config["colors"]
    draw = ImageDraw.Draw(frame)
    widest = max(font.getlength(row.line) for row in rows)
    width = round(max(font.getlength("0" * BADGE_MIN_CHARS), widest)) + 2 * BADGE_PADDING
    for index, row in enumerate(rows):
        offset = round(offsets[index]) if offsets and index < len(offsets) else 0
        if offset >= PANEL_WIDTH:
            continue
        y = row_top(index, len(rows), height)
        draw.rectangle((offset, y, offset + width - 1, y + height - 1), fill=tuple(colors[row.badge_color]))
        text_x = offset + (width - round(font.getlength(row.line))) // 2
        draw.text((text_x, y), row.line, font=font, fill=tuple(BADGE_TEXT_RGB))
        draw.text((offset + width + BADGE_GAP, y), row.text, font=font, fill=tuple(colors[row.text_color]))
    return frame


_FONTS: dict[str, ImageFont.ImageFont] = {}


def _cached_font(path: str) -> ImageFont.ImageFont:
    if path not in _FONTS:
        _FONTS[path] = load_pil_font(path)
    return _FONTS[path]
