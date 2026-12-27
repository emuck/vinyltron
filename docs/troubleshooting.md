# Troubleshooting

This guide covers user-visible failures after Vinyltron is installed. For hardware parts,
power, Bonnet jumpers, and direct matrix checks, see [hardware.md](hardware.md).

## Photo Manager Does Not Load

The photo manager defaults to:

```text
http://volumio.local:3018/photos
```

The address is an example: use your player's own name or IP address if `volumio.local` does not
resolve. The manager listens on every network interface of the Pi and has no password, so
anyone who can reach the port can see and change your photos. It is meant for a trusted home
network; do not forward the port from your router.

If the default port is already used by another service on the Pi:

- The **Photo Manager** field in Vinyltron Settings shows an unavailable-port message.
- Journald logs an error similar to `photo manager server failed: ... EADDRINUSE`.
- The matrix daemon can still run; only the photo manager is unavailable.

Fix:

1. Open `Plugins -> User Interface -> Vinyltron`.
2. Open the **Idle / Photo Fallback** section.
3. Set **Photo Manager Port** to an unused port from `1024` to `65535`.
4. Save.
5. Open the updated **Photo Manager** URL shown above the port field.

The photo manager restarts on the new port immediately. No full plugin restart is needed.

## Idle Images Do Not Appear

Check the configured idle folder:

```bash
ls -la /data/INTERNAL/Vinyltron/idle-images
```

Expected behavior:

- **Built-in Idle Image** uses the bundled `assets/idle.png`.
- **Selected Folder Image** uses the selected image from the configured folder.
- **Random Folder Image** chooses a supported image from the configured folder when the
  display enters idle state.
- **Screensaver** animates the selected generated display instead of loading an image file.
- Empty folders, missing selected files, and corrupt files fall back to `assets/idle.png`.

Useful logs:

```bash
journalctl -u vinyltron -n 200 --no-pager
```

Look for:

- `Config startup:` or `Config reload:` showing `fallback_mode`, `fallback_folder`,
  `fallback_selected`, and `volumio_artwork_enabled`
- `Loaded idle image ...`
- `Could not load idle image ...`

## Photo Uploads Fail

The web photo manager writes uploads to a temporary file and converts them to a small 64x64
PNG. Idle photos go through the bundled `photo_upload_convert.py` helper into the idle folder;
photos for the Globe go through `photo_book.py` into the photo book.

The player has under 1 GB of memory to share with Volumio, so the Photo Manager keeps uploads
small. By default a photo can be up to 24 MB and 24 megapixels (a JPEG may have four times as
many pixels, because it is decoded at a fraction of its size), and photos are converted one at
a time with up to three more waiting. A photo over a limit is refused with a message, and when
too many are waiting the page says the player is busy; wait a moment and add it again. A phone
photo taken at the full 48 megapixels works as a JPEG; as HEIC or PNG it is over the limit, so
use the phone's JPEG or 12-megapixel setting. (Sizes are in MiB. A progressive or very
narrow JPEG does not get the fourfold pixel allowance.) To change the limits, edit the
`[photo_manager]` section of `config.toml` (add it only if it is missing, after an update from an
older version; the values shown are the defaults) and save; no restart is needed:

```toml
[photo_manager]
max_upload_mb = 24      # largest photo file, 1-64
max_megapixels = 24     # most pixels in a photo, 4-100
max_waiting = 3         # photos that may wait their turn, 0-16
```

Raising these can make a photo too big for the converter's memory ceiling, or leave Volumio
short of memory.

HEIC photos take a while on a Pi 3B: about half a minute for 12 megapixels. WebP photos need a
Pillow built with WebP support, which some players lack; save those as JPEG.

HEIC/HEIF uploads use `heif-convert` from `libheif-examples`. `install.sh` installs that
tool from `bookworm-backports` when available; if backports was unreachable during
install and no converter was already there, HEIC uploads fail with a conversion error while
JPEG/PNG uploads still work.
The photo manager runs inside Volumio, so look in Volumio's log for the exact converter error:

```bash
journalctl -u volumio -n 100 --no-pager
which heif-convert
heif-convert --version
```

As a fallback, use camera/photo export settings that produce JPEG, or convert photos
before copying them to Volumio:

```bash
python3 tools/convert-idle-images.py "$HOME/Pictures/source" /tmp/vinyltron-idle --recursive
rsync -avz /tmp/vinyltron-idle/ volumio@<your-volumio-ip>:/data/INTERNAL/Vinyltron/idle-images/
```

## Globe Photo Has No Location

See [Troubleshooting: no location found](screensavers.md#troubleshooting-no-location-found) for
a quick test and the usual causes.

## Progress Or Format Overlay Does Not Appear

Open Vinyltron Settings and check:

- **Progress Height** is greater than `0` if you want the progress strip.
- **Format Overlay** is enabled if you want the compact format text.
- **Format Duration** is long enough to see after a new album starts.

Useful config and logs:

```bash
cat /data/configuration/user_interface/vinyltron/config.toml
journalctl -u vinyltron -n 200 --no-pager
```

Look for:

- `[overlays] progress_bar_height`
- `[overlays] format_badge`
- `[overlays] badge_duration`
- `Volumio format:`
- `Format overlay:`

The format label appears once per album, not once per track, so track changes within the
same album may not show a new badge. For radio it appears when you tune a station or its
picture changes, not when the song text changes.

## Scrolling Info Does Not Appear

See [Radio and scrolling info](radio-and-scrolling.md) for what each setting does. Check:

- **Scrolling Info** is not `Off`, and the source matches: `Web Radio Only` and `All Radio` do
  not scroll ordinary music.
- Something is playing. The line scrolls only during playback.
- **Keep Scrolling After Artwork** is on if the station has no picture or the artwork has
  already given way to the idle display.
- **Pause Between Passes** is not very long. The line rests that many seconds between passes.

## Matrix Is Blank

During boot, a blank matrix can be normal. Vinyltron keeps the matrix uninitialized until
Volumio's local `/status` endpoint reports `ready`, then waits the configured **Startup
Delay (seconds)** before showing any idle fallback mode. Playback artwork can still wake
the matrix immediately. If `/status` never reports `ready` (for example, Volumio is down),
Vinyltron shows the idle display anyway after 5 minutes rather than staying blank forever.

First check hardware:

- Matrix power supply is on and polarity is correct.
- HUB75 ribbon orientation is correct.
- Bonnet is fully seated on the Pi header.
- Bonnet E-address jumper is closed for 64-row panels, if using the Bonnet.
- GPIO4-to-GPIO18 quality jumper is installed if using **Matrix Mapping = Bonnet PWM**.

If using the Bonnet without the quality jumper, set **Matrix Mapping = Bonnet** instead.
If using direct GPIO wiring, set **Matrix Mapping = Direct GPIO** and expect more flicker
than the Bonnet path.

If the matrix library demo works but Vinyltron does not, check:

```bash
systemctl status vinyltron --no-pager
journalctl -u vinyltron -n 200 --no-pager
```

## Onboard Or HDMI Audio Is Missing After Uninstall

New installations remove their owned module block and marked boot additions on uninstall;
reboot afterward. Older releases left audio-disable lines and command-line blacklists
behind. These legacy settings and administrator-modified rules are preserved. Review the
[boot cleanup guidance](install.md#boot-configuration) rather than replacing whole boot
files with old backups.

## Flicker After A Volumio Update

A Volumio update can reset a boot setting that Vinyltron needs for steady hardware timing.
Vinyltron puts the setting back while the Pi starts, but that is too late for that boot, so
**one more restart** fixes it. No SSH is needed:

1. In the Volumio web page, open **Shutdown** in the menu and choose the restart (reboot) option.
   Playback stops and the panel stays blank while the Pi starts.
2. When Volumio is back, open **Plugins → Installed Plugins → Vinyltron → Settings** and look at
   **Hardware → PWM Status**. It should begin with **Hardware PWM active**. A waiting status means
   the display has not started yet, for example outside its schedule.

If you power off instead, shut down from the same menu and wait for the Pi to finish before
removing power: pulling the plug on a running Pi can damage the SD card.

With automatic updates on, this can happen overnight. To choose when to update, turn off
**Automatic updates** in Volumio's system settings, then restart once more after each update
you install.

If PWM Status still reports software timing after the restart, continue below.

## Flicker Or Software PWM Warning

Refresh plugin settings and inspect **Hardware → PWM Status**. If it reports the onboard
audio module loaded or a reboot required, select a USB/I2S output if needed, install/update
Vinyltron's persistent protection, and reboot through Volumio. If an audio conflict is
reported, select a USB/I2S output and restart the Vinyltron plugin so it can safely check
and apply the boot settings.
Do not force hardware timing while `snd_bcm2835` is loaded. A waiting status means the
matrix is not initialized yet (schedule off or Volumio still starting). A software-mode
warning on Pi 5 reflects a bundled-driver limitation rather than a missing reboot.
