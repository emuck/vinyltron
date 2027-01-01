# Changelog

All notable Vinyltron changes are tracked here. Versions should match `VERSION`,
`plugin/package.json`, and git tags using the `vX.Y.Z` format (`vX.Y.Z-rcN` for release candidates).

## [Unreleased]

## [0.5.0] - 2027-01-01

The first release since 0.3.0. The code is the same as 0.5.0-rc6. The entries from 0.4.0 on have the details.

New:

- **Globe:** a turning wireframe Earth that flies to cities, or to the places in your own photos.
  Add photos from your phone in the Photo Manager.
- **Clock and temperature**, drawn into any picture. Off by default.
- **Mixed Rotation:** photos, screensavers, weather and album art take turns.
- **Scrolling track information**, and labels for web, FM, HD and DAB radio.
- **More screensavers:** Radar Garden, Rain on Glass and Gravity Ballet, plus random choice of
  screensaver and colors.
- **Album Art Duration:** artwork can give way to the idle display after a while.
- **A reorganized settings page** that shows options only when they apply. Your settings carry over.

Better:

- The installer checks your audio output before it changes anything. Version 0.3.0 turned off
  onboard and HDMI audio without asking. **PWM Status** shows how the panel is being driven.
- The default host is now `localhost`, so a second player shows its own music. If an older install
  still says `volumio.local` and the player has another name, change it in `config.toml`.
- Photo uploads are limited to protect the player's memory.

**After updating from an earlier version, restart the player.**

## [0.5.0-rc6] - 2026-12-31

Release candidate for 0.5.0.

- The settings page is reorganized: what shows, what is drawn on top, then the panel. Options appear once
  they apply, so a new install shows half as many. Your settings carry over. Less common ones are now only
  in `config.toml`. See [Settings](docs/settings.md).
- Saving a section confirms it, and names any value that could not be used. Before, Volumio said nothing.
- Saving the Weather section without a valid location no longer switches to live weather at 0, 0.
- After an update, the display restarts with the new version, and the settings page offers a restart button
  for the rest. Volumio runs the previous plugin code until then.
- Edits made by hand in `config.toml` show on the settings page at once, and its comments are kept.
- A clock and temperature can be drawn into the picture, over album art, photos and screensavers.
  It can stay, or come and go every so often. Off by default. See
  [Clock and temperature](docs/clock-and-temperature.md). The simulator previews every option and
  copies the settings for `config.toml`.
- The Photo Manager finds villages, islands, beaches and national parks, by searching Open-Meteo for
  the name you type. It also takes coordinates pasted from Google Maps.
- Photos with a location are named from a list of 65,000 towns on the player, up from 7,300.
- The steps for installing from a zip work on a fresh Volumio, which has no `unzip`.
- When onboard or HDMI audio is selected, the PWM message says to restart the player after choosing
  another output. Reinstalling was never needed.

## [0.5.0-rc5] - 2026-12-26

Release candidate for 0.5.0.

- A HEIC photo is no longer refused now and then as impossibly large: the size check could
  mistake picture data for a size.
- Artwork that arrives while the display is shutting down or switching off no longer lights the
  panel again.
- The Globe shows a photo that was missing and has been put back, the next time it reloads.
- Weather in Mixed Rotation keeps the last forecast between turns, instead of showing sample values
  until a new one arrives. After dark it shows the next sunrise, not this morning's.
- After **Use Random Photos**, the photo chosen before can be selected again.
- An upload that is given up while waiting frees its place, so the next one is not told the
  player is busy.
- The PWM setup copes with a damaged state file.
- Corrected the documentation: which radio plugin HD Radio needs, enabling live weather, the
  upload limits, audio output and PWM, and setting names.

## [0.5.0-rc4] - 2026-12-19

Release candidate for 0.5.0.

- Photo uploads are limited to protect the Pi's memory. A 48-megapixel JPEG used to make the
  converter run out of memory. JPEGs are now decoded at a fraction of their size, one upload is
  received and converted at a time, the converter has a memory ceiling, a HEIC photo is measured
  before it is decoded, and a photo over the limits is refused with a message. The limits
  (24 MB, 24 megapixels, 3 waiting) can be changed in the new `[photo_manager]` section of
  `config.toml`.
- The photo book and the PWM setup files are flushed to disk when written, so that a power cut
  is expected to leave the old file or the new one, not a mixture; a photo whose book entry
  could not be saved is not left behind.
- Updating the plugin without a network connection no longer removes it when the Python packages
  are already installed; uninstall removes the installer's extra package source, and leaves it
  if someone else has changed it; the PWM setup remembers that it added the kernel setting
  however often it repairs the others, never claims one that was already there, and does not
  write through a link placed where its state file belongs.
- Added `THIRD-PARTY-NOTICES.md`, shipped in the plugin package: the GPL-2.0 `rgbmatrix` bindings
  (with where their source is and how they were built), fonts, map data and other components.

- Added display support for the radio plugin's FM, HD and DAB states.
- Added scrolling track information: title, artist and album pass across the display on a black
  strip, using the format font. Choose web radio, all radio (web, FM, HD, DAB) or all playback, with
  settings for color, distance from the bottom, pause, speed, and whether it continues after the
  artwork gives way to the idle display. Off by default.
- Documented the flicker that can follow a Volumio update, and how to clear it without SSH.
- Added the Globe screensaver: a rotating wireframe Earth that flies to a place, zooms from
  globe to country to metro area (urban areas, rivers and lakes), names it and zooms back
  out. It tours 330 capitals and major cities, with optional far-side lines and day/night
  shading. Configured in the new `[globe]` section; it runs at 15 FPS by default. Included
  in the simulator, plugin settings and Random selection.
- The Globe screensaver can tour your own photo book: a `places.json` file and photos on the
  Internal Storage share.
- The Photo Manager has a Globe tab: add photos from your phone, placed by their date and
  location (HEIC included), search for a town when a photo has none, and rename, move or
  delete places.
- Photo book places are grouped in albums; choose one, or all of them, to show on the globe.
- Hardening found in the release review: the Photo Manager answers a malformed address with an
  error instead of stopping Volumio, refuses changes requested by pages from other websites,
  and does not follow links in the idle-photo folder; settings text containing `$` is saved
  as typed; the daemon no longer risks hanging on a reload or stop signal; a screensaver frame
  that fails (the first one included) is restarted instead of freezing the panel; nothing is
  drawn after the panel is cleared at shutdown; the Globe `recent` mode now cycles
  through all 30 places; re-adding a photo no longer lists it twice; editing a place's first
  date keeps its other visit dates; the plugin zip no longer carries the project web page or
  CI files, and `tools/test-package.sh` no longer touches files in your working copy.
- The plugin package now includes the text of the GPL-2.0 license.
- Fixed the format label staying on the panel (on the screensaver, the idle image or the next
  track's artwork) when playback stopped, artwork failed to load or the track changed before the
  label's time was up. 0.4.3 has this too.
- Fixed the PWM Status field in Volumio's settings always reading "unavailable": the service's
  runtime folder now lets the settings page read the status file.

## [0.4.3] - 2026-11-24

- Fixed the Chaos Game screensaver drawing a squashed triangle. Two of its three corners used
  the wrong angles; the corners are now evenly spaced, giving the expected Sierpinski shape.

## [0.4.2] - 2026-11-20

- Fixed the default Volumio host, which was `volumio.local`. A fresh install on a second player
  connected to the first one, so the display never saw its own playback and artwork never showed.
  The default is now `localhost`. Existing installs that still have `volumio.local` as the host
  should change it to `localhost` in `config.toml` unless the player really is named `volumio`.

## [0.4.1] - 2026-11-20

- Fixed the Photo Manager URL in plugin settings, which was hardcoded to `volumio.local`.
  It now uses the device's own hostname, so renamed players show the right address.

## [0.4.0] - 2026-11-20

- Added persistent onboard-audio module blocking for hardware PWM, with a safe audio
  output check before modifying boot settings, including a kernel-level blacklist for
  Volumio's early initramfs module load. The plugin reapplies protection at service start,
  reports reboot guidance, and records the actual runtime PWM mode in a daemon-writable
  status file. Uninstall removes only owned protection; administrator and legacy boot
  settings are preserved.
- Added Mixed Rotation idle mode with independently enabled photo, screensaver,
  weather, and active album-art categories, a shared slot duration, Sequential order,
  and fair Shuffle rounds. Existing fixed modes and new-album artwork windows remain.
- Added Radar Garden: a rotating sweep reveals album artwork in its original colors,
  fading after the beam passes. Uses the default image when playback is inactive.
- Added Rain on Glass: growing, merging droplets and sliding wet trails over a soft,
  palette-colored background glow. Included in the simulator and Random selection.
- Added Gravity Ballet: mutually attracting orbiters with fading colored trails,
  softened gravitational forces, and a star-following camera. Available in the plugin,
  simulator, and Random screensaver selection.
- Added Random screensaver and palette choices. Each reset picks new choices without
  immediate repeats; a zero reset interval keeps the initial choices until next startup.
- Paused playback now obeys the display schedule, so idle photos turn off at the
  configured time. Only active playback can override the schedule.
- Added an optional **Album Art Duration** display setting. After that many seconds of
  playback, album art yields to the configured idle photo, screensaver, or weather view;
  `0` retains the previous always-show-art behavior. The duration is per album, so
  successive tracks from the same album do not replay artwork or restart the timer.
- Removed the AQI glyph's breathing brighten/dim animation added in 0.2.10 — it looked
  jerky on the panel. The AQI glyph is now drawn at a solid, constant color.

## [0.2.10] - 2026-06-14

- Added a new `weather` fallback/idle mode: a 64x64 pixel-art display showing current
  conditions (temperature, condition icon, H/L) plus a secondary metric (humidity, wind,
  or an animated AQI glyph), with moon-phase rendering at night. The Settings UI gained a
  Weather section (location, units, refresh interval, night icon, secondary metric, fps).
- Live weather data is fetched from Open-Meteo in a background thread (`WeatherService`),
  with periodic refresh and retry/staleness handling. Without coordinates configured, or
  with `source = mock`, the display falls back to a mock renderer driven by
  `mock_condition`/`mock_night`/`mock_moon_phase` in `config.toml`.
- The AQI glyph is color-coded by EPA AQI tier and has a slow breathing brighten/dim cycle
  (~1.5s brighten / 3s dim) when `secondary_metric = aqi`.
- `tools/matrix-sim.py` gained a weather engine preview with controls for condition,
  night/moon phase, and secondary metric, for tuning the renderer without hardware.
- Fixed `BIG_DIGITS` missing a `-` glyph, which caused negative current temperatures
  (e.g. -12°) to render without the minus sign.
- Fixed `WeatherService._fetch()` to tolerate a failed AQI sub-request: previously an
  unreachable air-quality endpoint discarded an otherwise-successful forecast fetch,
  leaving the renderer stuck on mock data.
- Added `docs/weather.md` describing the mock/live behavior, AQI gating, and simulator
  usage.

## [0.2.9] - 2026-06-13

- Added a fourth screensaver engine: Reaction-Diffusion, a Gray-Scott two-chemical
  simulation that produces slowly evolving coral/spot/worm patterns. Runs on a
  downscaled grid (32x32 by default, `grid_scale`) bilinear-upscaled to the panel size,
  with color mapped through the selected palette. Advanced tuning (`feed`, `kill`,
  `grid_scale`) is config-file-only, matching the other engines' advanced parameters.
  Prototyped and tuned in `tools/matrix-sim.py` before wiring into `vinyltron.py` and the
  plugin Settings UI.

## [0.2.8] - 2026-06-13

- Fixed `tools/install-volumio-plugin-zip.sh` and `docs/install.md` to restart the
  `volumio` service (in addition to `vinyltron`) after `volumio plugin update`/`install`.
  `volumio` runs the plugin's settings UI code (`index.js`), and `plugin update` does not
  reload it into the running process — so after an update, Screensaver settings saves kept
  validating against the *previous* version's `_validScreensaverEngine` and silently fell
  back to Brian's Brain no matter what was selected.

## [0.2.7] - 2026-06-13

- Added animated screensaver fallback modes with a dedicated Screensaver settings section,
  generic engine/palette/speed/reset controls, and advanced tuning kept in `config.toml`.
  Engines currently include Brian's Brain, multi-ant Langton's Ant, and a rotating Chaos
  Game / Sierpinski-style fractal.
- The idle display now starts after 5 minutes even if Volumio's `/status` endpoint never
  reports `ready`, instead of leaving the matrix uninitialized indefinitely.
- `tools/matrix-sim.py`'s Speed control is now a Slow/Medium/Fast dropdown (4/6/10 fps),
  matching the plugin's Screensaver "Speed" setting exactly. Its Chaos Game Rotation Speed
  slider range was also widened from -8..8 to -16..16 to match the engine's actual clamp.
- Added HEIC/HEIF support to the photo upload converter via `heif-convert`. Previously,
  uploading an iPhone-format `.HEIC` photo failed with "Could not convert image"
  (`PIL.UnidentifiedImageError`), since Pillow has no built-in HEIF decoder.
- `plugin/install.sh` now installs `libheif-examples`/`libheif1` 1.19.7 from
  `bookworm-backports` (Bookworm's default 1.15.1 rejects HEIC photos from iPhone 15 Pro+ /
  iOS 18 with "Too many auxiliary image references", an HDR gain-map structure fixed
  upstream in libheif 1.18.0). A from-source build was tried first but ruled out: a Pi 3B
  has no free memory for the compiler and no usable swap (the overlay root filesystem
  can't host a swapfile).
- Fixed `tools/install-volumio-plugin-zip.sh` to restart the `vinyltron` service after
  `volumio plugin install`/`update`. Volumio's `plugin update` path doesn't restart the
  daemon, so it kept running with stale code and a stale working directory after every
  reinstall — this is why `assets/idle.png` failed to load with `No such file or
  directory` until the service was restarted manually.

## [0.2.6] - 2026-06-12

- Corrected install docs: Volumio's web UI no longer has a plugin-zip "Manual Install"
  option. Installing or updating Vinyltron requires SSH and `volumio plugin install`
  (README.md, docs/install.md).
- Fixed `tools/install-volumio-plugin-zip.sh` to run `volumio plugin update` instead of
  `volumio plugin install` when Vinyltron is already installed — `install` fails with
  `Plugin vinyltron already exists` on a reinstall. Documented the same `install` vs
  `update` distinction in docs/install.md.
- Added a configurable Photo Manager port in the plugin settings and an in-UI warning when
  the manager cannot bind the selected port.
- Reworked public documentation around a product-first README, canonical install,
  hardware, troubleshooting, and verification guides.
- Documented the longer-term turntable listening mode vision behind the Vinyltron name.
- Replaced the built-in idle image with new "July 1937 VINYLTRON" artwork. The previous
  eye/flame idle image moves to `assets/idle-images/vinyltron-eye.png` and joins the
  random photo pool.
- `saveIdle`/`saveDisplay`/`saveHardware`/`toggleDisplay` in `plugin/index.js` now guard
  against a missing UI payload.

## [0.2.5] - 2026-06-12

- Plugin lifecycle/robustness fixes from a pre-submission audit:
  `onRestart`/`onInstall`/`onUninstall`/`setUIConfig` no-ops added;
  `onStart`/`onRestart` now reject if `systemctl` fails, per Volumio convention;
  photo manager listen failures are surfaced via `getAdditionalConf`;
  `saveDisplay`/`saveHardware` guard against malformed UI payloads; photo
  upload staging errors return a JSON 500 instead of throwing.
- `install.sh` now also backs up `/boot/userconfig.txt` as
  `userconfig.txt.vinyltron-orig` before its first edit.
- Clarified that uninstall intentionally leaves onboard/HDMI audio disabled
  (for matrix PWM) and documented how to restore it from the `.vinyltron-orig`
  backups.
- Moved the manual install walkthrough to `docs/install.md`.
- Added MIT/provenance headers to the bundled `tools/matrix-build/` helpers.

## [0.2.4] - 2026-06-11

- `install.sh` now configures `/boot/userconfig.txt` (`dtparam=audio=off`) and
  `/boot/cmdline.txt` (removes `snd_bcm2835.enable_hdmi=1`/`enable_headphones=1`,
  appends `module_blacklist=snd_bcm2835 modprobe.blacklist=snd_bcm2835`)
  automatically and idempotently, so hardware-pulse PWM mode with the Bonnet works
  out of the box without any manual SSH setup. Prints a reboot reminder if either
  file changed; originals are saved as `cmdline.txt.vinyltron-orig` and
  `userconfig.txt.vinyltron-orig`.
- The systemd service now sets `Environment=PYTHONDONTWRITEBYTECODE=1`, so the
  root-running daemon no longer leaves `__pycache__/*.pyc` behind in the plugin
  directory. Previously this could make `/bin/mv` fail with "Directory not empty"
  during the next `volumio plugin update`, hanging the update indefinitely.
- `display.py` now detects Raspberry Pi 5 (`/proc/device-tree/model`) and forces
  `disable_hardware_pulsing=True`, regardless of config. On this Pi 5, hardware-pulse
  mode (`disable_hardware_pulsing=False`) causes rpi-rgb-led-matrix's PWM init to hang
  (the pinned library predates RP1 GPIO support), which busy-spins and prevents the
  daemon from responding to SIGTERM — `systemctl stop`/`restart`/uninstall/update would
  hang for 90s and require SIGKILL. Software-pulse mode is unaffected and shuts down
  cleanly in ~1s.

## [0.2.3] - 2026-06-11

- `install.sh` now builds the rpi-rgb-led-matrix C library and Python bindings from
  source automatically on first install, downloading the pinned commit
  (`e947417fff9042b3ea173542be09490acab069f7`) as a tarball and building the bundled
  `matrix-build/` Cython extension. Removes the manual SSH prerequisite steps entirely —
  installing the plugin zip is now sufficient.
- `install.sh` always prints `plugininstallend`, even on failure, and removes the plugin
  folder on a failed install (matching Volumio plugin manager conventions).
- `install.sh` now uses `set -e` instead of `set -eo pipefail` and avoids piping into
  `tar`, since Volumio runs the script with `sh` (dash), which doesn't support
  `pipefail` and was causing every install to fail instantly.
- `tools/build-volumio-plugin.sh` bundles `tools/matrix-build/` into the plugin package
  as `vinyltron/matrix-build/`.

## [0.2.2] - 2026-06-10

- Fix Bookworm hardware-pulse flicker: `snd_bcm2835` was loading despite
  `dtparam=audio=off`, forcing software pulse timing. Documented the fix
  (`module_blacklist=snd_bcm2835 modprobe.blacklist=snd_bcm2835` in
  `/boot/cmdline.txt`) so `disable_hardware_pulsing = false` now works on
  Volumio 4 / Bookworm with the same quality as Buster.
- Add a runtime safety net in `display.py`: if `snd_bcm2835` is still loaded
  at startup, force `disable_hardware_pulsing = true` instead of letting
  rpi-rgb-led-matrix hard-exit.
- Install `libjpeg-dev`/`zlib1g-dev` in `plugin/install.sh` so Pillow can build
  from source on Bookworm's armv7l.

## [0.2.1] - 2026-06-09

- Fix `tools/build-volumio-plugin.sh` packaging `.git/` and `.claude/` into the plugin
  zip's bundled daemon directory.

## [0.2.0] - 2026-06-09

- Add a phone-friendly plugin photo manager for idle image upload, selection, random mode,
  and deletion.
- Add a bundled Python/Pillow upload converter that writes optimized 64x64 PNG idle images.
- Add an optional daily matrix power schedule for photo-frame use when idle.
- Treat zero-valued bitrate metadata as unknown instead of showing `0K`.
- Allow active Volumio playback artwork to override the idle/photo display schedule.
- Replace progress color dropdowns with free-text R,G,B inputs — any RGB color is now valid.
- Replace format badge duration dropdown with a typed seconds field.
- Target Bookworm / Volumio 4 (`armhf`, Node ≥ 20, `volumio >= 4`).
- Handle PEP 668 pip restriction on Python 3.11+ with `--break-system-packages`.

## [0.1.0] - 2026-05-27

Initial public-development baseline.

- Display Volumio album art on a 64x64 HUB75 RGB LED matrix.
- Add Volumio pushState integration with reconnect behavior.
- Add systemd service and SIGHUP runtime reload.
- Add progress bar overlay with configurable height and colors.
- Add compact format text overlay with Tom Thumb, Tiny5, and Spleen 5x8 font choices.
- Add Spotify, MP3/AAC/OGG, lossless, and DSD format labels.
- Add folder-based idle image selection and randomization.
- Add Volumio plugin settings UI for display, idle image, hardware, and power controls.
- Add runtime config/version logging for deployment diagnostics.
