import subprocess

import first_boot
from first_boot import is_read_only, plays_so_far, record_play


def _record_calls(monkeypatch, read_only: bool) -> list:
    calls = []
    monkeypatch.setattr(first_boot, "is_read_only", lambda mount_point: read_only)
    monkeypatch.setattr(first_boot.subprocess, "run", lambda args, **kwargs: calls.append(args))
    return calls


def test_missing_marker_counts_zero(tmp_path):
    assert plays_so_far(str(tmp_path / "first-boot")) == 0


def test_garbage_marker_counts_zero(tmp_path):
    marker = tmp_path / "first-boot"
    marker.write_text("not a number\n")
    assert plays_so_far(str(marker)) == 0


def test_record_play_counts_up(tmp_path):
    marker = str(tmp_path / "nested" / "first-boot")
    record_play(marker, None)
    assert plays_so_far(marker) == 1
    record_play(marker, None)
    record_play(marker, None)
    assert plays_so_far(marker) == 3


def test_read_only_mount_is_remounted_read_write_then_read_only(tmp_path, monkeypatch):
    calls = _record_calls(monkeypatch, read_only=True)
    record_play(str(tmp_path / "first-boot"), "/boot/firmware")
    assert calls == [
        ["mount", "-o", "remount,rw", "/boot/firmware"],
        ["mount", "-o", "remount,ro", "/boot/firmware"],
    ]
    assert plays_so_far(str(tmp_path / "first-boot")) == 1


def test_failed_write_still_remounts_read_only(tmp_path, monkeypatch, caplog):
    calls = _record_calls(monkeypatch, read_only=True)
    # A directory where the marker file should go makes `open` fail.
    marker = tmp_path / "first-boot"
    marker.mkdir()
    record_play(str(marker), "/boot/firmware")
    assert calls[-1] == ["mount", "-o", "remount,ro", "/boot/firmware"]
    assert "will play again at the next start" in caplog.text


def test_writable_mount_is_not_remounted(tmp_path, monkeypatch):
    calls = _record_calls(monkeypatch, read_only=False)
    record_play(str(tmp_path / "first-boot"), "/boot/firmware")
    assert calls == []
    assert plays_so_far(str(tmp_path / "first-boot")) == 1


def test_failed_remount_logs_and_does_not_raise(tmp_path, monkeypatch, caplog):
    def fail(args, **kwargs):
        raise subprocess.CalledProcessError(32, args)

    monkeypatch.setattr(first_boot, "is_read_only", lambda mount_point: True)
    monkeypatch.setattr(first_boot.subprocess, "run", fail)
    marker = tmp_path / "first-boot"
    record_play(str(marker), "/boot/firmware")
    assert not marker.exists()
    assert "will play again at the next start" in caplog.text


def test_is_read_only_reads_mount_options(tmp_path):
    mounts = tmp_path / "mounts"
    mounts.write_text(
        "/dev/mmcblk0p1 /boot/firmware vfat ro,relatime,fmask=0022 0 0\n"
        "overlayroot / overlay rw,relatime 0 0\n"
    )
    assert is_read_only("/boot/firmware", str(mounts))
    assert not is_read_only("/", str(mounts))
    assert not is_read_only("/missing", str(mounts))
