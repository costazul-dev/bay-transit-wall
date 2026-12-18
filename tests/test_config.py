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
