from types import SimpleNamespace

import pytest

from display.render import BADGE_PADDING, PANEL_HEIGHT, badge_width, create_matrix, row_top


def test_three_rows_fill_panel_top_to_bottom():
    tops = [row_top(index, 3, 18) for index in range(3)]
    assert tops == [0, 23, 46]
    assert tops[-1] + 18 == PANEL_HEIGHT


def test_single_row_sits_at_top():
    assert row_top(0, 1, 18) == 0


class _RecordingOptions:
    """Stand-in for `RGBMatrixOptions` that keeps only the attributes `create_matrix` sets."""


def _fake_backend():
    return SimpleNamespace(RGBMatrixOptions=_RecordingOptions, RGBMatrix=lambda options: options)


def _display_config(**hardware_extra):
    hardware = {"rows": 64, "cols": 128, "hardware_mapping": "adafruit-hat", "gpio_slowdown": 4}
    return {"brightness": 60, "hardware": {**hardware, **hardware_extra}}


def test_matrix_keeps_root_privileges():
    options = create_matrix(_fake_backend(), _display_config())
    assert options.drop_privileges is False


def test_rotate_180_sets_pixel_mapper():
    options = create_matrix(_fake_backend(), _display_config(rotate=180))
    assert options.pixel_mapper_config == "Rotate:180"


@pytest.mark.parametrize("hardware_extra", [{"rotate": 0}, {}])
def test_no_rotation_leaves_pixel_mapper_unset(hardware_extra):
    options = create_matrix(_fake_backend(), _display_config(**hardware_extra))
    assert not hasattr(options, "pixel_mapper_config")


class MonoFont:
    """A monospaced font as `text_width` sees it, 9 px per character like `fonts/9x18.bdf`."""

    def CharacterWidth(self, codepoint):
        return 9


THREE_CHAR_BADGE = 3 * 9 + 2 * BADGE_PADDING


@pytest.mark.parametrize("lines", [["T"], ["45"], ["38R"], []])
def test_badge_fits_at_least_three_characters(lines):
    assert badge_width(MonoFont(), lines) == THREE_CHAR_BADGE


def test_badge_widens_for_a_longer_route():
    assert badge_width(MonoFont(), ["KBUS"]) == 4 * 9 + 2 * BADGE_PADDING
    assert badge_width(MonoFont(), ["T", "KBUS", "45"]) == 4 * 9 + 2 * BADGE_PADDING
