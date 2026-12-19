from types import SimpleNamespace

import pytest

from display.render import PANEL_HEIGHT, create_matrix, row_top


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
