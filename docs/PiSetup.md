# Raspberry Pi Setup

Runs `main.py` on a Raspberry Pi as a systemd service driving the 128x64
HUB75 panel through the `rgbmatrix` hardware backend.

`main.py` runs as one long-lived process rather than from a systemd timer: the
matrix library refreshes the panel from a background thread, and the panel goes
dark when the process exits.

## Hardware Constraints

- **Verified setup.** A Raspberry Pi 4 Model B running Debian 13 (trixie), the
  Adafruit RGB Matrix HAT, and the [Adafruit 6484](https://www.adafruit.com/product/6484)
  128x64 panel, with `gpio_slowdown: 4`.
- **No Raspberry Pi 5.** [hzeller/rpi-rgb-led-matrix](https://github.com/hzeller/rpi-rgb-led-matrix)
  does not support it. Other supported targets include the Pi 3B+ and Pi Zero 2 W;
  a Pi Zero 2 W needs a 2x20 GPIO header soldered on before the HAT can be seated.
- **Dedicated 5V/4A supply.** The panel can draw up to 4A at 5V. Plug the supply
  into the HAT's DC jack, which powers both the panel and the Pi, and leave the
  Pi's own USB power port empty.
- **`E` address line required.** The panel is 1/32 scan and uses 5 address
  lines. The Adafruit RGB Matrix Bonnet and HAT need a jumper soldered to
  enable `E`; see the
  [Adafruit RGB Matrix Bonnet guide](https://learn.adafruit.com/adafruit-rgb-matrix-bonnet-for-raspberry-pi)
  or the [Adafruit RGB Matrix HAT guide](https://learn.adafruit.com/adafruit-rgb-matrix-plus-real-time-clock-hat-for-raspberry-pi)
  for the jumper that matches your board.

## Install the App

Clone into `/opt/bay-transit-wall` and create a virtualenv with access to system
site packages, so it can see the `rgbmatrix` bindings installed in the next
step:

```bash
sudo git clone https://github.com/costazul-dev/bay-transit-wall.git /opt/bay-transit-wall
cd /opt/bay-transit-wall
sudo python3 -m venv --system-site-packages .venv
sudo .venv/bin/pip install -r requirements.txt
```

Install `requirements.txt` only. `requirements-dev.txt` adds `RGBMatrixEmulator`
and test tools that are not needed on the Pi.

## Build the `rgbmatrix` Bindings

The `rgbmatrix` Python module is built from source and is not in
`requirements.txt`. On trixie the bindings build with scikit-build-core and
CMake, a system-wide `pip install` is blocked as an externally managed
environment, and the build needs Pillow's `Imaging.h` header, which Pillow
wheels do not ship. Install them into the app's virtualenv:

```bash
sudo apt install -y cmake
git clone https://github.com/hzeller/rpi-rgb-led-matrix.git ~/rpi-rgb-led-matrix

# Pillow source matching the venv's Pillow version, for src/libImaging/Imaging.h
cd ~
/opt/bay-transit-wall/.venv/bin/pip download pillow==13.0.0 --no-binary :all: --no-deps -d ~/pillow-src
tar -xzf ~/pillow-src/pillow-13.0.0.tar.gz -C ~/pillow-src

sudo env CPATH=$HOME/pillow-src/pillow-13.0.0/src/libImaging \
  /opt/bay-transit-wall/.venv/bin/pip install ~/rpi-rgb-led-matrix
```

The Pillow version must match `pillow` in `requirements.txt`; change both
`13.0.0` values above if that pin changes.

Check that it imports from the virtualenv:

```bash
/opt/bay-transit-wall/.venv/bin/python -c "import rgbmatrix, rgbmatrix.graphics"
```

## Disable Onboard Audio

Onboard audio conflicts with the matrix timing. In `/boot/firmware/config.txt`
(`/boot/config.txt` on older Raspberry Pi OS releases), set:

```
dtparam=audio=off
```

Reboot after the change.

## Configure

```bash
cd /opt/bay-transit-wall
sudo cp config.yaml.example config.yaml
sudo cp .env.example .env              # set API_511_KEY
```

Set the time zone, which `night.resume_polling` and the night clock read:

```bash
sudo timedatectl set-timezone America/Los_Angeles
```

In `config.yaml`:

- Set `display.backend: hardware`.
- Set the real `stop_code` for each row.
- Set `display.hardware.rgb_sequence: BGR` for the Adafruit 6484 panel, which is
  wired BGR; with the default `RGB`, red and blue are swapped.
- Set `display.hardware.rotate: 180` if the panel is mounted upside down. Only
  `0` (the default) and `180` are accepted.
- Tune `display.hardware.gpio_slowdown` for the Pi model. `4` works on the Pi 4.
  Faster boards need a higher value; raise it if the panel flickers or shows
  garbage, lower it if the refresh rate is too low. Upstream's README lists
  starting values per model.

Run once in the foreground to check the panel before installing the service:

```bash
sudo .venv/bin/python main.py --config /opt/bay-transit-wall/config.yaml
```

`rgbmatrix` needs root to access GPIO and drops privileges after
initialization, so the app and the service run as root.

## Install the systemd Service

```bash
sudo cp /opt/bay-transit-wall/deploy/bay-transit-wall.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable systemd-time-wait-sync
sudo systemctl enable --now bay-transit-wall
```

The Pi has no real-time clock, so after a power cut the system time is wrong
until NTP syncs, and countdowns computed from it are wrong too. The unit orders
itself after `time-sync.target`; enabling `systemd-time-wait-sync` makes that
target wait for an actual NTP sync instead of being reached immediately.

View logs:

```bash
journalctl -u bay-transit-wall -f
```

The unit restarts the app 30 seconds after any exit. Because every startup
fetches all stops, a crash loop would burn through the 511 API key's 60
requests/hour quickly, so the unit allows at most 5 starts in 10 minutes. Past
that, systemd stops restarting it and `systemctl status bay-transit-wall` shows
`start-limit-hit`. Fix the cause (check `journalctl -u bay-transit-wall`), then
recover with:

```bash
sudo systemctl reset-failed bay-transit-wall
sudo systemctl start bay-transit-wall
```

To apply new code or config, see [Updating the Device](#updating-the-device).

## Protect the SD Card

The display is unplugged and powered back on without a shutdown, and a power cut
can corrupt a writable root filesystem on the SD card. The overlay filesystem
makes the root filesystem read-only and holds all writes in RAM, so nothing on
the card changes while the Pi runs.

Enable it once setup is complete and the service runs correctly:

```bash
sudo raspi-config
```

Under Performance Options → Overlay File System, enable the overlay, and answer
yes to write-protecting the boot partition. Reboot when prompted.

Verify that the root filesystem is the overlay:

```bash
findmnt /
```

The `FSTYPE` column shows `overlay`.

The app writes nothing to the SD card: the persisted fetch state lives in
`/run/bay-transit-wall`, which is in RAM. With the overlay enabled, everything
else written at runtime is lost at reboot too:

- `journalctl` logs, including those of a crash before the reboot.
- Any edit to `config.yaml`, `.env`, the unit file, or other files on the root
  filesystem. Make changes with the overlay disabled, as described in
  [Updating the Device](#updating-the-device).

## Resetting the First Boot Animation

The first boot animation plays until `first_boot.marker_path` counts
`first_boot.plays` completed plays, and every test boot adds one. Reset the count
last, before handing the board over:

1. Stop the service, so a restart cannot play the animation and count it again:

   ```bash
   sudo systemctl stop bay-transit-wall
   ```

2. Disable the boot partition write protection (`sudo raspi-config` →
   Performance Options → Overlay File System, as in
   [Updating the Device](#updating-the-device)), and reboot if asked; the service
   starts again after the reboot, so stop it again.
3. Delete the marker:

   ```bash
   sudo rm -f /boot/firmware/bay-transit-wall-first-boot
   ```

4. Re-enable the boot partition write protection, choose not to reboot, and shut
   down with `sudo poweroff`. Do not power the board on again until it is given.

## Updating the Device

With the overlay enabled, `git pull` and file edits appear to work but are gone
after the next reboot. Disable the overlay first:

1. Run `sudo raspi-config`, disable the overlay under Performance Options →
   Overlay File System, along with the boot partition write protection, and
   reboot.
2. Pull the new code and install its dependencies:

   ```bash
   cd /opt/bay-transit-wall && sudo git pull && sudo .venv/bin/pip install -r requirements.txt
   ```

   Edit `config.yaml` or `.env` if the change needs it. If the unit file
   changed, copy it again and reload systemd:

   ```bash
   sudo cp /opt/bay-transit-wall/deploy/bay-transit-wall.service /etc/systemd/system/
   sudo systemctl daemon-reload
   ```

3. Run `sudo raspi-config`, re-enable the overlay and the boot partition write
   protection, and reboot. The service starts with the new code at boot, and
   `findmnt /` shows `overlay` again.
