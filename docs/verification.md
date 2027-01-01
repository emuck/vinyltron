# Verification Results

This document records what has been verified on real Raspberry Pi and Volumio hardware. A
checked box was tested, an empty box was not. The list covers the 0.4 series and the 0.5.0 release
candidates. Version 0.5.0 has the same code as rc6.

## Platforms

- Raspberry Pi 3B with 64x64 HUB75E panel and Adafruit RGB Matrix Bonnet
- Raspberry Pi Zero 2 W with the same panel and Bonnet: partly tested (see below)
- Raspberry Pi 5 software-pulse behavior
- Volumio 4 / Bookworm plugin install path
- Legacy Volumio 3 / Buster (historical development baseline, not a supported target)

## Completed Acceptance Coverage

The service, update and uninstall items were checked with 0.4-series builds.

- [x] Install from release-style plugin zip
- [x] Update from an existing plugin install
- [x] Uninstall from Volumio plugin manager
- [x] Reinstall after uninstall
- [x] Bundled prebuilt `rgbmatrix` bindings load and import on-device
- [x] `vinyltron` systemd service starts, stops, restarts, reloads, and shuts down cleanly
- [x] Playback state handling: play, pause, stop, reboot, and Volumio reconnect
- [x] Album art rendering on the 64x64 matrix
- [x] Idle image fallback after stop debounce
- [x] Selected idle image mode
- [x] Random folder idle image mode and rotation interval
- [x] Photo manager upload, preview, select, random mode, delete, and JSON image list
- [x] Bulk idle-photo conversion workflow
- [x] Globe screensaver: city tour and photo book tour on a Pi 3B panel
- [x] Globe photo book on a Pi 3B: HEIC date and location read, list, town search and thumbnails
- [x] Globe photo book from a phone: upload and album choice
- [ ] Globe photo book from a phone: edit and delete on the player
- [x] Upload limits on a Pi 3B: six 48-megapixel JPEGs at once (four converted in turn, two turned
      away, nothing left in `/tmp`). 12- and 24-megapixel HEIC accepted, 48-megapixel HEIC refused
- [ ] Scrolling info on the panel with web radio and with ordinary playback
- [ ] FM and HD radio display on a Pi with the radio plugin and an SDR dongle
- [ ] PWM Status field in Volumio's settings page reads "Hardware PWM active" (the status file is now readable by Volumio, but the page itself has not been re-checked)
- [x] Installing 0.5.0-rc5 from its zip on a fresh Volumio (Pi Zero 2 W), and as an upgrade (Pi 3B)
- [x] Installing 0.5.0-rc6 from its zip over rc5 on both
- [ ] Clock and temperature on the panel: every size, fades, over album art and the idle display
- [x] Progress strip overlay
- [x] Format overlay with Tom Thumb, Tiny5, and Spleen font choices
- [x] Plugin settings save and round-trip behavior
- [x] Boot-file configuration for `snd_bcm2835` / GPIO18 PWM conflict
- [x] Pi 5 daemon behavior with hardware-pulse mode forced off

## Raspberry Pi Zero 2 W

Tested with 0.5.0-rc5 and rc6 on Volumio 4.245 (512 MB), with a USB sound adapter that plays 48 kHz only.

- [x] Fresh install from the zip, in under 3 minutes
- [x] With HDMI audio selected: sound and boot files left alone, conflict shown under PWM Status
- [x] After choosing USB audio: one restart of the service applies the PWM setup, one reboot
      gives hardware PWM, and the USB output stays selected
- [x] Settings page and Photo Manager
- [x] Photos: 48-megapixel JPEG in 10 s, 12-megapixel HEIC in 42 s, 24-megapixel HEIC in 75 s. Six
      48-megapixel JPEGs at once (four converted, two turned away), and at least 140 MB stayed free
- [x] Globe frame time within the 66.7 ms of 15 FPS: spinning 27.6 ms mean, city zoom 59.4 ms
      at most, 1,000 places 35.9 ms mean
- [x] 44.1 kHz sound converted for a 48 kHz adapter
- [x] Picture on the panel, with hardware PWM active
- [x] Spotify with the Globe for a minute: 33% of the processor, 182 MB available, 42 °C, no audio errors
- [ ] Every rotation, and no visible flicker over an evening
- [ ] Album art, progress strip and format badge while music plays, with clean sound
- [ ] Spotify through Volumio's Spotify plugin: art, badge and progress
- [ ] Every screensaver, weather and Mixed Rotation on the panel
- [ ] Display off, schedule, and starting again after pulling the power
- [x] 19 hours with the Globe and clock on, 10 of them playing Spotify: no restart, memory steady at 50 MB

## Important Pi 5 Scope Note

Pi 5 testing confirmed install, Python binding import, daemon startup, Volumio connection,
and clean shutdown in software-pulse mode. Actual HUB75 panel rendering on Pi 5 remains
untested because the Bonnet mounting stack was not validated on that hardware.

## Historical Test Procedure

The original manual smoke-test flow included:

- Direct GPIO wiring checks
- `rpi-rgb-led-matrix` C demo checks
- Python binding import checks
- Volumio Socket.IO pushState checks
- Overlay behavior checks
- Idle image and photo manager checks

Those details were useful during bring-up, but the public user path is now the plugin
install flow documented in [install.md](install.md).
