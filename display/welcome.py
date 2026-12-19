"""The generic first boot animation: a welcome that says what the board is, then slides the rows in.

0-4 s: "Welcome to" / "Bay Area Transit" fades in, centered.
4-9 s: "This board shows live" / "arrival times for" / "your transit lines" fades in, then out.
9-12 s: each configured row slides in from the right, 0.4 s after the one above it.
12-15 s: the board holds exactly as `display/render.py` `draw_rows` draws it.

See `display/animation.py` for the interface a replacement must follow.
"""

from collections.abc import Callable
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFont

from display.animation import board_frame, load_pil_font
from display.layout import Row
from display.render import FONTS_DIR, PANEL_HEIGHT, PANEL_WIDTH

SECONDS = 15.0
TITLE = ("Welcome to", "Bay Area Transit")
EXPLAINER = ("This board shows live", "arrival times for", "your transit lines")
TITLE_FONT = "7x13B"
EXPLAINER_FONT = "6x10"
TITLE_RGB = (255, 255, 255)
EXPLAINER_RGB = (200, 200, 200)
SLIDE_START = 9.0
SLIDE_STAGGER = 0.4
SLIDE_SECONDS = 1.2
HOLD_START = 12.0


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def ease_out(p: float) -> float:
    """Cubic ease-out of `p` in 0-1: fast start, gentle landing."""
    p = clamp(p)
    return 1 - (1 - p) ** 3


def fade(t: float, start: float, end: float, fade_in: float, fade_out: float) -> float:
    """Opacity at `t` of something shown from `start` to `end`, fading in over `fade_in` and out over `fade_out`."""
    if t < start or t > end:
        return 0.0
    rise = clamp((t - start) / fade_in) if fade_in else 1.0
    fall = clamp((end - t) / fade_out) if fade_out else 1.0
    return min(rise, fall)


def draw_centered(frame: Image.Image, lines: tuple[str, ...], font: ImageFont.ImageFont, line_height: int, rgb, alpha: float) -> None:
    """`lines` centered on the panel, each `line_height` tall, in `rgb` dimmed to `alpha`."""
    if alpha <= 0:
        return
    draw = ImageDraw.Draw(frame)
    fill = tuple(round(channel * alpha) for channel in rgb)
    top = (PANEL_HEIGHT - line_height * len(lines)) // 2
    for index, line in enumerate(lines):
        x = (PANEL_WIDTH - round(font.getlength(line))) // 2
        draw.text((x, top + index * line_height), line, font=font, fill=fill)


@dataclass
class Welcome:
    config: dict
    rows: Callable[[], list[Row]]
    title_font: ImageFont.ImageFont
    explainer_font: ImageFont.ImageFont
    seconds: float = SECONDS

    def frame(self, elapsed: float) -> Image.Image:
        t = clamp(elapsed, 0.0, self.seconds)
        if t >= HOLD_START:
            return board_frame(self.config, self.rows())
        if t >= SLIDE_START:
            rows = self.rows()
            offsets = [
                PANEL_WIDTH * (1 - ease_out((t - SLIDE_START - index * SLIDE_STAGGER) / SLIDE_SECONDS))
                for index in range(len(rows))
            ]
            return board_frame(self.config, rows, offsets)
        frame = Image.new("RGB", (PANEL_WIDTH, PANEL_HEIGHT))
        draw_centered(frame, TITLE, self.title_font, 15, TITLE_RGB, fade(t, 0.0, 4.0, 1.5, 0.6))
        draw_centered(frame, EXPLAINER, self.explainer_font, 12, EXPLAINER_RGB, fade(t, 4.0, 9.0, 1.0, 0.8))
        return frame


def build(config: dict, rows: Callable[[], list[Row]]) -> Welcome:
    """The welcome for `config`'s board; `rows` is called per frame for the live board scene."""
    return Welcome(
        config=config,
        rows=rows,
        title_font=load_pil_font(FONTS_DIR / f"{TITLE_FONT}.bdf"),
        explainer_font=load_pil_font(FONTS_DIR / f"{EXPLAINER_FONT}.bdf"),
    )
