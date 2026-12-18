from datetime import datetime
from pathlib import Path

import pytest
import RGBMatrixEmulator as backend
import yaml

from display.image import load_image
from display.night import (
    CLOCK_BOX,
    MONKEY_BOX,
    MOON_BOX,
    NIGHT_DIR,
    STARS,
    draw_night,
    load_night_assets,
    monkey_frame,
    star_rgb,
)
from display.render import PANEL_HEIGHT, PANEL_WIDTH, load_fonts

CONFIG_EXAMPLE = Path(__file__).parent.parent / "config.yaml.example"


class FakeCanvas:
    width = PANEL_WIDTH
    height = PANEL_HEIGHT

    def __init__(self):
        self.pixels = []
        self.clears = 0

    def Clear(self):
        self.clears += 1

    def SetPixel(self, x, y, r, g, b):
        self.pixels.append((x, y, r, g, b))


@pytest.fixture(scope="module")
def colors():
    with open(CONFIG_EXAMPLE, encoding="utf-8") as file:
        return yaml.safe_load(file)["colors"]


@pytest.fixture(scope="module")
def fonts():
    return load_fonts(backend)


@pytest.fixture(scope="module")
def assets():
    return load_night_assets()


def inside(box, x, y):
    left, top, width, height = box
    return left <= x < left + width and top <= y < top + height


@pytest.mark.parametrize("path", sorted(NIGHT_DIR.glob("*.png")), ids=lambda path: path.name)
def test_night_asset_loads_within_panel(path):
    image = load_image(str(path))

    assert image.width <= PANEL_WIDTH
    assert image.height <= PANEL_HEIGHT


def test_night_assets_cover_every_frame(assets):
    assert len(assets["monkey"]) == 4
    assert len(assets["z"]) == 2


@pytest.mark.parametrize("box", [CLOCK_BOX, MOON_BOX, MONKEY_BOX], ids=["clock", "moon", "monkey"])
def test_stars_stay_clear_of_scene_boxes(box):
    assert [star for star in STARS if inside(box, star[0], star[1])] == []


def test_stars_are_on_the_panel():
    assert all(0 <= x < PANEL_WIDTH and 0 <= y < PANEL_HEIGHT for x, y, _ in STARS)


@pytest.mark.parametrize("elapsed, frame", [(0, 0), (1, 1), (3, 3), (4, 2), (5, 1), (6, 0), (9.5, 3)])
def test_monkey_frame_ping_pongs(elapsed, frame):
    assert monkey_frame(elapsed) == frame


def test_star_rgb_cycles_between_dim_and_white(colors):
    assert star_rgb(0, 0, colors) == colors["dim"]
    assert star_rgb(1.5, 0, colors) == colors["white"]


@pytest.mark.parametrize("hour, minute", [(0, 0), (23, 59)])
def test_draw_night_clears_and_draws(hour, minute, fonts, assets, colors):
    canvas = FakeCanvas()

    draw_night(canvas, backend, fonts, assets, datetime(2026, 1, 1, hour, minute), 0.0, colors)

    assert canvas.clears == 1
    assert canvas.pixels
