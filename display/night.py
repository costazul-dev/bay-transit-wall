"""The night scene: a 24-hour clock over a moon, twinkling stars and a sleeping monkey.

`draw_night` clears the canvas and draws one full frame. Animation is driven by
`elapsed`, the seconds since the scene started, so the caller only has to redraw on a
short tick. Boxes are `(x, y, width, height)` and bound everything drawn in that area,
with a pixel of margin, so the stars can be kept clear of them.
"""

import math
from datetime import datetime
from pathlib import Path
from types import ModuleType

from display.image import load_image
from display.render import PANEL_WIDTH, draw_image, text_width, to_color

NIGHT_DIR = Path(__file__).resolve().parent.parent / "assets" / "night"
MONKEY_FRAMES = 4
Z_FRAMES = 2

CLOCK_FONT = "10x20"
CLOCK_BASELINE = 18
# `23:42` in `10x20` is 50 px wide; the font's cells run from 16 px above the baseline to 4 below.
CLOCK_BOX = (37, 0, 54, 24)

MOON_POSITION = (112, 3)
MOON_BOX = (110, 1, 16, 16)

BRANCH_POSITION = (0, 58)
MONKEY_POSITION = (48, 37)
MONKEY_FRAME_SECONDS = 1.0
MONKEY_SEQUENCE = (0, 1, 2, 3, 2, 1)

# A `z` rises from above the monkey's head and grows halfway up.
Z_SECONDS = 4.0
Z_START = (60, 40)
Z_RISE = 16
Z_DRIFT = 6
# Covers the monkey and the `z`'s whole path.
MONKEY_BOX = (46, 22, 36, 39)

TWINKLE_SECONDS = 3.0
# `(x, y, phase)`: phase is in seconds, offsetting each star along the twinkle cycle.
STARS = (
    (4, 3, 0.0),
    (15, 9, 1.3),
    (27, 4, 2.1),
    (8, 18, 0.7),
    (22, 22, 2.6),
    (33, 14, 1.9),
    (3, 31, 1.1),
    (17, 36, 0.4),
    (30, 30, 2.4),
    (10, 46, 1.7),
    (25, 48, 0.9),
    (36, 41, 2.9),
    (95, 4, 1.5),
    (104, 11, 0.2),
    (92, 20, 2.2),
    (118, 22, 0.6),
    (100, 30, 1.8),
    (87, 37, 2.7),
    (122, 38, 1.2),
    (109, 45, 0.3),
    (94, 50, 2.0),
    (119, 52, 1.4),
)


def load_night_assets() -> dict:
    """The scene's images: `"moon"` and `"branch"`, plus `"monkey"` and `"z"` frame lists."""

    def load(name: str):
        return load_image(str(NIGHT_DIR / f"{name}.png"))

    return {
        "moon": load("moon"),
        "branch": load("branch"),
        "monkey": [load(f"monkey_{index}") for index in range(MONKEY_FRAMES)],
        "z": [load(f"z_{index}") for index in range(Z_FRAMES)],
    }


def monkey_frame(elapsed: float) -> int:
    """Monkey frame index at `elapsed`, ping-ponging 0→3→0 one frame per `MONKEY_FRAME_SECONDS`."""
    return MONKEY_SEQUENCE[int(elapsed / MONKEY_FRAME_SECONDS) % len(MONKEY_SEQUENCE)]


def star_rgb(elapsed: float, phase: float, colors: dict) -> list[int]:
    """A star's color at `elapsed`, easing between `colors["dim"]` and `colors["white"]` once per `TWINKLE_SECONDS`."""
    level = (1 - math.cos(2 * math.pi * (elapsed + phase) / TWINKLE_SECONDS)) / 2
    return [round(low + (high - low) * level) for low, high in zip(colors["dim"], colors["white"])]


def z_placement(elapsed: float) -> tuple[int, int, int]:
    """`(frame, x, y)` of the rising `z` at `elapsed`: small for the first half of its rise, large for the second."""
    progress = (elapsed % Z_SECONDS) / Z_SECONDS
    frame = 0 if progress < 0.5 else 1
    x = Z_START[0] + round(Z_DRIFT * progress)
    y = Z_START[1] - round(Z_RISE * progress)
    return frame, x, y


def draw_night(canvas, backend: ModuleType, fonts: dict, assets: dict, now_local: datetime, elapsed: float, colors: dict) -> None:
    """Clear the canvas and draw the night scene for `now_local`, animated by `elapsed` seconds."""
    canvas.Clear()

    for x, y, phase in STARS:
        canvas.SetPixel(x, y, *star_rgb(elapsed, phase, colors))

    font = fonts[CLOCK_FONT]
    clock = now_local.strftime("%H:%M")
    clock_x = (PANEL_WIDTH - text_width(font, clock)) // 2
    backend.graphics.DrawText(canvas, font, clock_x, CLOCK_BASELINE, to_color(backend, colors["white"]), clock)

    draw_image(canvas, assets["moon"], *MOON_POSITION)
    draw_image(canvas, assets["branch"], *BRANCH_POSITION)
    draw_image(canvas, assets["monkey"][monkey_frame(elapsed)], *MONKEY_POSITION)
    frame, z_x, z_y = z_placement(elapsed)
    draw_image(canvas, assets["z"][frame], z_x, z_y)
