import copy
from pathlib import Path

import pytest
import yaml

from config import validate_config

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def example_config(monkeypatch):
    # `display.font` is relative to the working directory, as `load_font` reads it.
    monkeypatch.chdir(REPO_ROOT)
    with open(REPO_ROOT / "config.yaml.example", encoding="utf-8") as file:
        return yaml.safe_load(file)


def test_example_config_is_valid(example_config):
    validate_config(example_config)


def test_row_color_missing_from_colors_is_named(example_config):
    config = copy.deepcopy(example_config)
    config["rows"][0]["color"] = "teal"
    with pytest.raises(ValueError, match="colors.teal"):
        validate_config(config)


def test_missing_gray_is_rejected(example_config):
    config = copy.deepcopy(example_config)
    del config["colors"]["gray"]
    with pytest.raises(ValueError, match="colors.gray"):
        validate_config(config)


def test_unknown_backend_is_rejected(example_config):
    config = copy.deepcopy(example_config)
    config["display"]["backend"] = "plasma"
    with pytest.raises(ValueError, match="display.backend 'plasma'"):
        validate_config(config)


def test_every_problem_is_listed(example_config):
    config = copy.deepcopy(example_config)
    del config["api"]["agency"]
    config["colors"]["dim"] = [0, 0, 300]
    config["rows"][1]["stop_code"] = 12345
    with pytest.raises(ValueError) as raised:
        validate_config(config)
    message = str(raised.value)
    assert "missing api.agency" in message
    assert "colors.dim" in message
    assert "rows[1].stop_code" in message


def test_missing_state_path_is_rejected(example_config):
    config = copy.deepcopy(example_config)
    del config["state_path"]
    with pytest.raises(ValueError, match="missing state_path"):
        validate_config(config)


def test_empty_state_path_is_rejected(example_config):
    config = copy.deepcopy(example_config)
    config["state_path"] = ""
    with pytest.raises(ValueError, match="state_path must be a non-empty string"):
        validate_config(config)


def test_missing_night_section_is_rejected(example_config):
    config = copy.deepcopy(example_config)
    del config["night"]
    with pytest.raises(ValueError, match="missing night.resume_polling.*missing night.tick_seconds"):
        validate_config(config)


@pytest.mark.parametrize("value", ["5am", "25:00", 500])
def test_bad_resume_polling_is_rejected(example_config, value):
    config = copy.deepcopy(example_config)
    config["night"]["resume_polling"] = value
    with pytest.raises(ValueError, match="night.resume_polling"):
        validate_config(config)


@pytest.mark.parametrize("value", [0, -1, "fast"])
def test_bad_tick_seconds_is_rejected(example_config, value):
    config = copy.deepcopy(example_config)
    config["night"]["tick_seconds"] = value
    with pytest.raises(ValueError, match="night.tick_seconds"):
        validate_config(config)


@pytest.mark.parametrize("value", [101, -5, 1.5, True])
def test_bad_night_brightness_is_rejected(example_config, value):
    config = copy.deepcopy(example_config)
    config["display"]["night_brightness"] = value
    with pytest.raises(ValueError, match="display.night_brightness"):
        validate_config(config)


def test_rotate_180_is_valid(example_config):
    config = copy.deepcopy(example_config)
    config["display"]["hardware"]["rotate"] = 180
    validate_config(config)


@pytest.mark.parametrize("value", [90, 270, "180", True, -180])
def test_bad_rotate_is_rejected(example_config, value):
    config = copy.deepcopy(example_config)
    config["display"]["hardware"]["rotate"] = value
    with pytest.raises(ValueError, match="display.hardware.rotate"):
        validate_config(config)


def test_missing_rotate_is_valid(example_config):
    config = copy.deepcopy(example_config)
    config["display"]["hardware"].pop("rotate", None)
    validate_config(config)


def test_missing_first_boot_is_valid(example_config):
    config = copy.deepcopy(example_config)
    del config["first_boot"]
    validate_config(config)


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("plays", 0, "first_boot.plays"),
        ("plays", True, "first_boot.plays"),
        ("marker_path", "", "first_boot.marker_path"),
        ("animation", "custom.no_such_animation", "first_boot.animation"),
        ("animation", "display.layout", "does not expose build"),
        ("enabled", "yes", "first_boot.enabled"),
        ("remount", 5, "first_boot.remount"),
    ],
)
def test_bad_first_boot_is_rejected(example_config, key, value, message):
    config = copy.deepcopy(example_config)
    config["first_boot"][key] = value
    with pytest.raises(ValueError, match=message):
        validate_config(config)
