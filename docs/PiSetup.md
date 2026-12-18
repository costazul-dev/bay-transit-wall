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

In `config.yaml`:

- Set `display.backend: hardware`.
- Set the real `stop_code` for each row.
- Set `display.hardware.rgb_sequence: BGR` for the Adafruit 6484 panel, which is
  wired BGR; with the default `RGB`, red and blue are swapped.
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
sudo systemctl enable --now bay-transit-wall
```

View logs:

```bash
journalctl -u bay-transit-wall -f
```

The unit restarts the app 10 seconds after any exit. After pulling new code,
apply it with `sudo systemctl restart bay-transit-wall`.
