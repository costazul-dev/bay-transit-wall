"""Load the app config from `config.yaml` and the 511 API key from `.env`."""

import importlib
import importlib.util
import os

import dotenv
import yaml

from display.render import BACKEND_MODULES
from night import parse_clock

API_KEY_VAR = "API_511_KEY"

REQUIRED_KEYS = (
    "api.agency",
    "api.max_requests_per_hour",
    "rows",
    "colors",
    "display.backend",
    "display.redraw_seconds",
    "display.font",
    "display.brightness",
    "display.night_brightness",
    "display.hardware.rows",
    "display.hardware.cols",
    "display.hardware.hardware_mapping",
    "display.hardware.gpio_slowdown",
    "night.resume_polling",
    "night.tick_seconds",
)
# Colors the drawing code names directly, in addition to each row's `color`.
FIXED_COLORS = ("white", "yellow", "gray", "dim")


def load_config(path: str) -> dict:
    """The parsed YAML config at `path`, after `validate_config`."""
    with open(path, encoding="utf-8") as file:
        config = yaml.safe_load(file)
    validate_config(config)
    return config


def _lookup(config: dict, dotted: str):
    """The value at `dotted` (e.g. `"display.hardware.rows"`), or `KeyError` if any part is missing."""
    value = config
    for part in dotted.split("."):
        if not isinstance(value, dict) or part not in value:
            raise KeyError(dotted)
        value = value[part]
    return value


def _is_rgb(value) -> bool:
    """True for a list of three ints in 0-255."""
    return (
        isinstance(value, list)
        and len(value) == 3
        and all(isinstance(channel, int) and not isinstance(channel, bool) and 0 <= channel <= 255 for channel in value)
    )


def _is_int_between(value, low: int, high: int) -> bool:
    """True for an int (not a bool) in `low`-`high`."""
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= high


def _is_positive_number(value) -> bool:
    """True for an int or float (not a bool) above zero."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0


def validate_config(config: dict) -> None:
    """Raise `ValueError` listing every problem in `config`, so a bad `config.yaml` fails before the first fetch."""
    if not isinstance(config, dict):
        raise ValueError("config.yaml: expected a mapping at the top level")

    problems = []
    for dotted in REQUIRED_KEYS:
        try:
            _lookup(config, dotted)
        except KeyError:
            problems.append(f"missing {dotted}")

    colors = config.get("colors")
    if not isinstance(colors, dict):
        if "colors" in config:
            problems.append("colors must be a mapping of name to [r, g, b]")
        colors = {}

    rows = config.get("rows")
    if rows is not None and not (isinstance(rows, list) and rows):
        problems.append("rows must be a non-empty list")
        rows = []
    color_names = list(FIXED_COLORS)
    for index, row in enumerate(rows or []):
        if not isinstance(row, dict):
            problems.append(f"rows[{index}] must be a mapping")
            continue
        for key in ("line", "stop_code"):
            if not (isinstance(row.get(key), str) and row[key]):
                problems.append(f"rows[{index}].{key} must be a non-empty string")
        if "direction" in row and not isinstance(row["direction"], str):
            problems.append(f"rows[{index}].direction must be a string")
        if "color" not in row:
            problems.append(f"rows[{index}].color is missing")
        elif row["color"] not in color_names:
            color_names.append(row["color"])

    for name in color_names:
        if name not in colors:
            problems.append(f"colors.{name} is missing")
        elif not _is_rgb(colors[name]):
            problems.append(f"colors.{name} must be a list of three ints in 0-255")

    if "state_path" not in config:
        problems.append("missing state_path")
    elif not (isinstance(config["state_path"], str) and config["state_path"]):
        problems.append("state_path must be a non-empty string")

    display = config.get("display")
    if isinstance(display, dict):
        if "backend" in display and display["backend"] not in BACKEND_MODULES:
            problems.append(f"display.backend {display['backend']!r} must be one of {sorted(BACKEND_MODULES)}")
        if "font" in display and not os.path.isfile(str(display["font"])):
            problems.append(f"display.font {display['font']!r} does not exist")
        if "night_brightness" in display and not _is_int_between(display["night_brightness"], 0, 100):
            problems.append("display.night_brightness must be an int in 0-100")
        hardware = display.get("hardware")
        if isinstance(hardware, dict) and "rotate" in hardware:
            rotate = hardware["rotate"]
            if not isinstance(rotate, int) or isinstance(rotate, bool) or rotate not in (0, 180):
                problems.append("display.hardware.rotate must be 0 or 180")

    night = config.get("night")
    if "night" in config and not isinstance(night, dict):
        problems.append("night must be a mapping")
    elif isinstance(night, dict):
        if "resume_polling" in night:
            try:
                parse_clock(night["resume_polling"])
            except ValueError:
                problems.append(f"night.resume_polling {night['resume_polling']!r} must be a 24-hour \"HH:MM\" string")
        if "tick_seconds" in night and not _is_positive_number(night["tick_seconds"]):
            problems.append("night.tick_seconds must be a positive number")

    problems.extend(_first_boot_problems(config))

    if problems:
        raise ValueError("invalid config: " + "; ".join(problems))


def _first_boot_problems(config: dict) -> list[str]:
    """Problems in the optional `first_boot` section, including an `animation` that does not import."""
    if "first_boot" not in config:
        return []
    first_boot = config["first_boot"]
    if not isinstance(first_boot, dict):
        return ["first_boot must be a mapping"]
    problems = []
    if not isinstance(first_boot.get("enabled"), bool):
        problems.append("first_boot.enabled must be true or false")
    plays = first_boot.get("plays")
    if not (isinstance(plays, int) and not isinstance(plays, bool) and plays >= 1):
        problems.append("first_boot.plays must be an int of at least 1")
    for key in ("animation", "marker_path"):
        if not (isinstance(first_boot.get(key), str) and first_boot[key]):
            problems.append(f"first_boot.{key} must be a non-empty string")
    if first_boot.get("remount") is not None and not isinstance(first_boot["remount"], str):
        problems.append("first_boot.remount must be a string")
    animation = first_boot.get("animation")
    if isinstance(animation, str) and animation:
        problem = _animation_problem(animation)
        if problem:
            problems.append(problem)
    return problems


def _animation_problem(name: str) -> str | None:
    """Why the module `name` cannot be played as a first boot animation, or None when it imports and exposes `build`."""
    try:
        if importlib.util.find_spec(name) is None:
            return f"first_boot.animation {name!r} is not an importable module"
        module = importlib.import_module(name)
    except Exception as error:  # noqa: BLE001 - any import failure in a custom module is a config problem
        return f"first_boot.animation {name!r} does not import: {error}"
    if not callable(getattr(module, "build", None)):
        return f"first_boot.animation {name!r} does not expose build(config, rows)"
    return None


def load_api_key() -> str:
    """`API_511_KEY` from the environment, after loading `.env`; raises `RuntimeError` when unset."""
    dotenv.load_dotenv()
    api_key = os.environ.get(API_KEY_VAR)
    if not api_key:
        raise RuntimeError(f"{API_KEY_VAR} is not set; copy .env.example to .env and add your 511 API key")
    return api_key
