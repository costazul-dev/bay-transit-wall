"""Count the starts that played the first boot animation, across reboots and the read-only overlay.

The overlay in `docs/PiSetup.md` loses every write to the root filesystem at reboot, so the
marker lives on the boot partition. That partition is mounted read-only too, so `record_play`
remounts it read-write for the moment it takes to write the count, then read-only again. The
service runs as root, which `mount` needs.
"""

import logging
import os
import subprocess

logger = logging.getLogger("bay_transit_wall")


def plays_so_far(marker_path: str) -> int:
    """The number of completed plays stored in the marker; `0` when it is missing or unreadable."""
    try:
        with open(marker_path, encoding="utf-8") as file:
            return max(0, int(file.read().strip()))
    except (OSError, ValueError):
        return 0


def is_read_only(mount_point: str, mounts_path: str = "/proc/mounts") -> bool:
    """True when `mount_point` is mounted read-only according to `mounts_path`; False when it is not listed."""
    try:
        with open(mounts_path, encoding="utf-8") as file:
            for line in file:
                fields = line.split()
                if len(fields) >= 4 and fields[1] == mount_point:
                    return "ro" in fields[3].split(",")
    except OSError:
        pass
    return False


def _remount(mount_point: str, mode: str) -> None:
    subprocess.run(["mount", "-o", f"remount,{mode}", mount_point], check=True, capture_output=True)


def record_play(marker_path: str, remount: str | None) -> None:
    """Write `plays_so_far + 1` to the marker, remounting `remount` read-write around the write when it is read-only.

    A `remount` that is already writable, as during setup with the overlay disabled, is left as is.

    A failure is logged and not raised: the board goes on to show departures, and the
    animation plays again at the next start.
    """
    remounted = False
    try:
        if remount and is_read_only(remount):
            _remount(remount, "rw")
            remounted = True
        count = plays_so_far(marker_path) + 1
        directory = os.path.dirname(marker_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        with open(marker_path, "w", encoding="utf-8") as file:
            file.write(f"{count}\n")
        os.sync()
        logger.info("first boot: recorded play %d in %s", count, marker_path)
    except (OSError, subprocess.CalledProcessError) as error:
        logger.warning("could not write first boot marker %s; the animation will play again at the next start: %s", marker_path, error)
    finally:
        if remounted:
            try:
                _remount(remount, "ro")
            except (OSError, subprocess.CalledProcessError) as error:
                logger.warning("could not remount %s read-only: %s", remount, error)
