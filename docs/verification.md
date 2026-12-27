# Verification Results

This document records what has been verified on real Raspberry Pi and Volumio hardware. A
checked box was tested; an empty box has not been. Hardware testing of the 0.4 series is
complete. Items added in 0.5.0 are listed with their own status below.

## Platforms

- Raspberry Pi 3B with 64x64 HUB75E panel and Adafruit RGB Matrix Bonnet
- Raspberry Pi 5 software-pulse behavior
- Volumio 4 / Bookworm plugin install path
- Legacy Volumio 3 / Buster (historical development baseline; not a supported target)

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
      away, nothing left in `/tmp`); 12- and 24-megapixel HEIC accepted, 48-megapixel HEIC refused
- [ ] Scrolling info on the panel with web radio and with ordinary playback
- [ ] FM and HD radio display on a Pi with the radio plugin and an SDR dongle
- [ ] PWM Status field in Volumio's settings page reads "Hardware PWM active" (the status file is now readable by Volumio; the page itself has not been re-checked)
- [ ] Installing the 0.5.0 release zip on a fresh Volumio (an upgrade from the previous build has been tested)
- [x] Progress strip overlay
- [x] Format overlay with Tom Thumb, Tiny5, and Spleen font choices
- [x] Plugin settings save and round-trip behavior
- [x] Boot-file configuration for `snd_bcm2835` / GPIO18 PWM conflict
- [x] Pi 5 daemon behavior with hardware-pulse mode forced off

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
