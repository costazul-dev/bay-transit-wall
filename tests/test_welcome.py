import sys
from pathlib import Path

import pytest
import RGBMatrixEmulator as backend
import yaml
from PIL import Image, ImageChops

from display import welcome
from display.animation import board_frame, load_animation, play, play_safely
from display.layout import Row
from display.render import PANEL_HEIGHT, PANEL_WIDTH, draw_rows, load_font

REPO_ROOT = Path(__file__).resolve().parent.parent
ROWS = [Row("22", "blue", "2, 10, 23", "white"), Row("14", "blue", "--", "gray"), Row("N", "red", "4, 17, 30", "yellow")]


@pytest.fixture(scope="module")
def config():
    with open(REPO_ROOT / "config.yaml.example", encoding="utf-8") as file:
        loaded = yaml.safe_load(file)
    loaded["display"]["font"] = str(REPO_ROOT / loaded["display"]["font"])
    return loaded


@pytest.fixture(scope="module")
def animation(config):
    return welcome.build(config, lambda: ROWS)


class PixelCanvas:
    """Records `SetPixel` calls into an image, as the panel would show them."""

    width = PANEL_WIDTH
    height = PANEL_HEIGHT

    def __init__(self):
        self.image = Image.new("RGB", (PANEL_WIDTH, PANEL_HEIGHT))

    def Clear(self):
        self.image = Image.new("RGB", (PANEL_WIDTH, PANEL_HEIGHT))

    def SetPixel(self, x, y, r, g, b):
        if 0 <= x < PANEL_WIDTH and 0 <= y < PANEL_HEIGHT:
            self.image.putpixel((x, y), (r, g, b))


def _drawn_board(config, rows) -> Image.Image:
    canvas = PixelCanvas()
    draw_rows(canvas, backend, load_font(backend, config["display"]["font"]), rows, config["colors"])
    return canvas.image


def test_every_frame_is_128x64_rgb(animation):
    steps = int(animation.seconds * 4)
    for step in range(steps + 1):
        frame = animation.frame(step * animation.seconds / steps)
        assert frame.size == (PANEL_WIDTH, PANEL_HEIGHT)
        assert frame.mode == "RGB"


def test_title_and_explainer_are_drawn(animation):
    assert animation.frame(2.0).getbbox() is not None
    assert animation.frame(6.5).getbbox() is not None


def test_last_frame_matches_draw_rows(config, animation):
    assert ImageChops.difference(animation.frame(animation.seconds), _drawn_board(config, ROWS)).getbbox() is None


@pytest.mark.parametrize(
    "rows",
    [
        [Row("38R", "red", "2, 10", "white"), Row("24", "blue", "6", "white"), Row("1", "blue", "--", "gray")],
        [Row("N", "red", "4", "white")],
        [Row("T", "red", "3, 12", "white"), Row("1", "blue", "5", "white"), Row("45", "blue", "8, 20", "white")],
        [Row("KBUS", "red", "2", "white"), Row("T", "blue", "7", "white"), Row("45", "blue", "--", "gray")],
    ],
)
def test_board_frame_matches_draw_rows(config, rows):
    assert ImageChops.difference(board_frame(config, rows), _drawn_board(config, rows)).getbbox() is None


def test_rows_start_off_the_panel(config, animation):
    assert animation.frame(welcome.SLIDE_START).getbbox() is None


class FakeCanvas:
    def __init__(self, log):
        self.log = log
        self.cleared = False

    def Clear(self):
        self.cleared = True

    def SetImage(self, image):
        self.log.append(image)


class FakeMatrix:
    def __init__(self):
        self.frames = []

    def SwapOnVSync(self, canvas):
        return FakeCanvas(self.frames)


def test_custom_module_loads_and_plays(tmp_path, monkeypatch, config):
    package = tmp_path / "custom_test_pkg"
    package.mkdir()
    (package / "solid.py").write_text(
        "from PIL import Image\n"
        "\n"
        "class Solid:\n"
        "    seconds = 0.1\n"
        "\n"
        "    def __init__(self, rows):\n"
        "        self.rows = rows\n"
        "\n"
        "    def frame(self, elapsed):\n"
        "        return Image.new('RGB', (128, 64), (255, 0, 0) if elapsed < self.seconds else (0, 0, 255))\n"
        "\n"
        "def build(config, rows):\n"
        "    return Solid(rows)\n"
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    try:
        animation = load_animation("custom_test_pkg.solid")(config, lambda: ROWS)
        matrix = FakeMatrix()
        canvas = play(matrix, FakeCanvas(matrix.frames), animation)
    finally:
        for name in ("custom_test_pkg.solid", "custom_test_pkg"):
            sys.modules.pop(name, None)
    assert isinstance(canvas, FakeCanvas)
    assert len(matrix.frames) >= 2
    assert matrix.frames[-1].getpixel((0, 0)) == (0, 0, 255)


@pytest.mark.parametrize(
    "source",
    [
        "raise RuntimeError('broken at import')\n",
        "def build(config, rows):\n    raise ValueError('caption too wide')\n",
        "class Bad:\n    seconds = 1.0\n    def frame(self, elapsed):\n        raise KeyError('missing art')\n"
        "def build(config, rows):\n    return Bad()\n",
    ],
)
def test_broken_animation_is_skipped_not_raised(tmp_path, monkeypatch, config, caplog, source):
    package = tmp_path / "broken_test_pkg"
    package.mkdir()
    (package / "anim.py").write_text(source)
    monkeypatch.syspath_prepend(str(tmp_path))
    matrix = FakeMatrix()
    start = FakeCanvas(matrix.frames)
    try:
        canvas, played = play_safely(matrix, start, "broken_test_pkg.anim", config, lambda: ROWS)
    finally:
        for name in ("broken_test_pkg.anim", "broken_test_pkg"):
            sys.modules.pop(name, None)
    assert played is False
    assert canvas is start and canvas.cleared
    assert "skipping to departures" in caplog.text


def test_working_animation_reports_played(tmp_path, monkeypatch, config):
    package = tmp_path / "working_test_pkg"
    package.mkdir()
    (package / "anim.py").write_text(
        "from PIL import Image\n"
        "class Blank:\n    seconds = 0.05\n    def frame(self, elapsed):\n        return Image.new('RGB', (128, 64))\n"
        "def build(config, rows):\n    return Blank()\n"
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    matrix = FakeMatrix()
    try:
        _, played = play_safely(matrix, FakeCanvas(matrix.frames), "working_test_pkg.anim", config, lambda: ROWS)
    finally:
        for name in ("working_test_pkg.anim", "working_test_pkg"):
            sys.modules.pop(name, None)
    assert played is True
    assert matrix.frames
