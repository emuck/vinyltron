# Vinyltron

**[Project page](https://emuck.github.io/vinyltron/)** · Album art on a 64x64 HUB75E RGB LED matrix, driven by Volumio.

Vinyltron turns a Raspberry Pi running Volumio and a small RGB matrix into a physical
music display for the room. It shows the current album art while music is playing, then
falls back to selected photos, a built-in idle image, an animated screensaver, or a weather
display when playback stops.

It is built as a Volumio `user_interface` plugin: install from the Volumio plugin store
(beta channel) or from a release zip, configure it from the plugin settings page, and let
the companion daemon handle the matrix.

## Why Vinyltron?

Right now, Vinyltron follows Volumio: when Volumio knows what is playing, the matrix shows
the artwork. The longer-term plan is broader than that. The name points at the turntable
version of the idea: listen to records through a microphone, identify the track with a
Shazam-like service, fetch the album art, and put that artwork on the matrix too.

That part is planned and not built yet. The current plugin is the Volumio-first
foundation for it.

## Features

- Live Volumio album art from `pushState`, resized and cropped for a 64x64 matrix, with an optional timed return to the selected idle display
- Pause, stop, track-change, reboot, and reconnect handling that avoids flashing stale art
- Optional progress strip with configurable height and RGB colors
- Optional compact format overlay for bitrate, sample rate, lossless, and DSD labels
- Radio labels for the `rtlsdr_radio` Volumio plugin (FM and DAB, [HD Radio needs a version not
  released yet](docs/radio-and-scrolling.md#which-radio-plugin)), and an optional
  [scrolling title, artist and album line](docs/radio-and-scrolling.md)
- Optional [clock and temperature](docs/clock-and-temperature.md) drawn into album art, photos and
  screensavers
- Idle modes: built-in image, selected folder image, random photo rotation, animated
  screensavers, or a weather display
- Nine screensavers, including Globe, Gravity Ballet, Rain on Glass, and image-scanning Radar
  Garden, with independent Random engine and palette choices at each reset interval
- Mixed Rotation with a shared slot duration and In Order or Shuffle across
  enabled photos, screensavers, weather, and active album art
- [Globe screensaver](docs/screensavers.md#globe) that tours world cities, or your own
  geotagged photos grouped in albums, with no internet connection needed
- Phone-friendly photo manager for adding, selecting, deleting, and randomizing idle photos,
  with a configurable port if it conflicts with another service
- Daily display schedule for photo-frame use when music is not playing
- One [settings page](docs/settings.md) in Volumio for all of it

## Display modes

| Album art | Weather, clear day _(sim)_ | Weather, AQI _(sim)_ |
|:---:|:---:|:---:|
| <img src="docs/images/vinyltron-playing.jpg" width="220" alt="Dark Side of the Moon on the LED matrix with DSD64 format badge"> | <img src="docs/images/screenshot-weather-day.png" width="220" alt="Clear day weather showing sun icon, 74°, H82/L58"> | <img src="docs/images/screenshot-weather-aqi.png" width="220" alt="Partly cloudy weather showing AQI 68"> |

| Weather, night / moon | Brian's Brain _(sim)_ | Gray-Scott _(sim)_ |
|:---:|:---:|:---:|
| <img src="docs/images/vinyltron-weather-night.jpg" width="220" alt="Night weather on hardware showing moon phase, 55°"> | <img src="docs/images/screenshot-brians-brain.png" width="220" alt="Brian's Brain cellular automaton screensaver"> | <img src="docs/images/screenshot-gray-scott.png" width="220" alt="Gray-Scott reaction-diffusion screensaver"> |

_Simulator screenshots rendered from the [matrix simulator](docs/matrix-simulator.md) at 8× scale._

## Install

Vinyltron is available in the Volumio plugin store on the **beta channel**. Open the
Volumio web UI, go to **Plugins → User Interface**, find Vinyltron, and install it.
See the [install guide](docs/install.md) for the full walkthrough, including how to enable
the beta channel and the ZIP install path if the store is unavailable.

**Versions:** this page describes 0.5.0, now a release candidate. The store and the latest
release zip are at 0.3.0, without Globe, Mixed Rotation, the clock and temperature, radio labels or scrolling text. See the
[changelog](CHANGELOG.md).
Version 0.3.0 turns off onboard and HDMI audio even if you are using it, so select a USB or I2S
output before installing. The audio check and **PWM Status** come with 0.5.0.

The plugin zip bundles prebuilt CPython 3.11 armhf `rgbmatrix` bindings, so nothing is
compiled on the player. The installer also sets up the `vinyltron` systemd service and
configures persistent module protection and boot settings for matrix PWM after checking
the selected audio output. Hardware PWM needs onboard/HDMI audio disabled so
GPIO18/PWM remains free for the matrix. Reboot when prompted, then check **PWM Status**
in Hardware settings to confirm the actual running mode.

**Flicker after a Volumio update?** Restart once more from Volumio's **Shutdown** menu. See
[Troubleshooting](docs/troubleshooting.md#flicker-after-a-volumio-update).

## Hardware Snapshot

| Part | Tested setup |
|---|---|
| Host | Raspberry Pi 3B running Volumio 4 / Bookworm |
| Matrix | 64x64 P3 HUB75E RGB LED panel |
| Interface | Adafruit RGB Matrix Bonnet #3211 recommended, direct GPIO also works |
| Matrix power | Separate 5V 4A supply |
| Wiring | Bonnet PWM mode with GPIO4-to-GPIO18 quality jumper for the cleanest output |
| Chassis | [3D-printable frameless desk stand](https://www.printables.com/model/1772332-frameless-64x64-rgb-matrix-desk-stand-raspberry-pi), Pi + panel in one print, 10° lean |

Pi 5 note: the plugin installs and runs in software-pulse mode on Pi 5, but actual HUB75
panel rendering on Pi 5 remains untested. Hardware-pulse mode is automatically disabled
on Pi 5 because the pinned matrix library predates RP1 GPIO support.

The Bonnet is not strictly required. Vinyltron was originally developed with direct GPIO
wiring. That path can flicker, but the effect has a certain 1980s display charm if that is
the look you want. For the most stable output, use the Bonnet in PWM/quality mode.

See [hardware setup](docs/hardware.md) for the bill of materials, power notes, Bonnet
jumper requirements, direct GPIO notes, and troubleshooting-oriented wiring checks.

## Photo Manager

The photo manager is available from a browser on the same network:

```text
http://volumio.local:3018/photos
```

(Use your player's address if `volumio.local` does not resolve.) The default port is `3018`. If that conflicts with another service on the Pi, change
**Photo Manager Port**, which then appears under **When Idle** in the plugin's settings, and save. The photo
manager restarts on the new port immediately.

Its **Globe** tab builds the [Globe photo book](docs/screensavers.md#photo-book): photos are
placed by the date and location in them, grouped into albums, and you choose which album the
globe shows.

The photo manager has no authentication. It is intended for a trusted home LAN, the same
basic network trust model as the Volumio web UI.

## Project Docs

For users:

- [Install guide](docs/install.md)
- [Hardware setup](docs/hardware.md)
- [Settings](docs/settings.md)
- [Screensavers](docs/screensavers.md)
- [Radio and scrolling text](docs/radio-and-scrolling.md)
- [Mixed Rotation](docs/mixed-rotation.md)
- [Current Weather](docs/weather.md)
- [Clock and temperature](docs/clock-and-temperature.md)
- [Advanced settings](docs/advanced.md)
- [Troubleshooting](docs/troubleshooting.md)

For reviewers and builders:

- [Engineering spec](docs/engineering-spec.md)
- [Matrix simulator](docs/matrix-simulator.md)
- [Verification results](docs/verification.md)
- [Changelog](CHANGELOG.md)

For maintainers:

- [Release process](docs/release.md)
- [Roadmap](docs/roadmap.md)

## License

Vinyltron is released under the [MIT license](LICENSE). The plugin package also contains the
GPL-2.0 `rpi-rgb-led-matrix` bindings and other third-party material. See
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) for what and under which terms.
