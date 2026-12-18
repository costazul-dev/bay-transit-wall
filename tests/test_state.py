from datetime import datetime, timedelta, timezone

from state import load_state, save_state
from transit.parse import Arrival

NOW = datetime(2026, 12, 18, 17, 30, tzinfo=timezone.utc)


def test_round_trip(tmp_path):
    path = str(tmp_path / "state.json")
    next_fetch_at = NOW + timedelta(seconds=216)
    arrivals_by_stop = {
        "15553": [
            Arrival(line="22", stop_code="15553", expected=NOW + timedelta(minutes=3), direction="IB"),
            Arrival(line="14", stop_code="15553", expected=NOW + timedelta(minutes=9)),
        ],
        "17217": [Arrival(line="N", stop_code="17217", expected=NOW + timedelta(minutes=5), direction="OB")],
    }
    last_success_by_stop = {"15553": NOW, "17217": None}

    night_until = NOW + timedelta(hours=12)

    save_state(path, next_fetch_at, arrivals_by_stop, last_success_by_stop, night_until)

    assert load_state(path) == (next_fetch_at, arrivals_by_stop, last_success_by_stop, night_until)
    assert not (tmp_path / "state.json.tmp").exists()


def test_missing_file_is_empty_state(tmp_path):
    assert load_state(str(tmp_path / "absent.json")) == (None, {}, {}, None)


def test_corrupt_json_is_empty_state(tmp_path, caplog):
    path = tmp_path / "state.json"
    path.write_text("{not json", encoding="utf-8")
    assert load_state(str(path)) == (None, {}, {}, None)
    assert "unreadable" in caplog.text


def test_wrong_shape_is_empty_state(tmp_path, caplog):
    path = tmp_path / "state.json"
    path.write_text('{"next_fetch_at": null}', encoding="utf-8")
    assert load_state(str(path)) == (None, {}, {}, None)
    assert "does not parse" in caplog.text


def test_file_without_night_until_loads_outside_night_mode(tmp_path):
    path = tmp_path / "state.json"
    path.write_text('{"next_fetch_at": null, "arrivals_by_stop": {}, "last_success_by_stop": {}}', encoding="utf-8")
    assert load_state(str(path)) == (None, {}, {}, None)
