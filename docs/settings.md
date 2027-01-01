# Settings

Open **Plugins → Installed Plugins → Vinyltron → Settings** in Volumio. The sections follow the way the
display works: what it shows, what is drawn on top, then the panel itself. Options appear once they apply.

| Section | What it sets |
|---|---|
| **Power and Brightness** | On and off, brightness, daily schedule |
| **While Music Plays** | Album art, album art for a while, or the idle display |
| **When Idle** | Built-in picture, your photos, a screensaver, weather, or [Mixed Rotation](mixed-rotation.md), and the Photo Manager |
| **Screensaver** | [Which one](screensavers.md), its colors, speed and how often it changes |
| **Weather** | [Location and units](weather.md), also used for the temperature with the clock |
| **On Top of the Picture** | [Clock and temperature](clock-and-temperature.md), [scrolling text](radio-and-scrolling.md#scrolling-text), format badge, progress bar |
| **Hardware** | Rotation, wiring, refresh limit, gamma |

Each section has its own **Save**, and Volumio confirms it. A value that cannot be used is named and left as
it was, and the rest is saved. Most numbers outside their range are brought into it. Only a change of rotation, matrix mapping or refresh limit restarts the display.

## Playing Music Outside the Schedule

Playing music lights the display outside its scheduled hours, unless **While Music Plays** is set to **Use
Idle Display**. Paused and stopped music follow the schedule. **Display On** switched off always wins.

## Settings in config.toml

Less common settings are only in the player's `config.toml`. The page never changes these:

| Section | Setting | Default | What it does |
|---|---|---|---|
| `[display]` | `startup_delay_seconds` | 5 | Extra wait after Volumio is ready before the idle display starts |
| `[fallback]` | `image_folder` | `/data/INTERNAL/Vinyltron/idle-images` | Where your photos are |
| `[weather]` | `refresh_minutes` | 10 | How often the forecast is fetched, 5 to 60 |
| | `fps` | 1 | Animation speed of the weather display, 1 to 10 |
| `[overlays]` | `badge_duration` | 10 | Seconds the format badge stays |
| | `progress_bar_background` | `[]` | Color of the unplayed part, such as `[40, 40, 40]`. Empty shows the picture. |
| | `scroll_offset` | 2 | Rows below the scrolling text. Raise it to keep the Globe's place names clear. |
| | `scroll_pause_seconds` | 20 | Rest between passes. 0 repeats without a break |
| `[ambient]` | | | [Style, place and strength of the clock](clock-and-temperature.md#all-settings) |
| `[globe]` | | | [Everything about the Globe](screensavers.md#globe) |
| `[photo_manager]` | | | Upload limits |

The file explains each setting beside it. [Try Every Option](clock-and-temperature.md#try-every-option) shows
how to preview clock and screensaver settings on a computer first.

**To change one**, [turn on SSH](https://developers.volumio.com/SSH%20Connection), connect, and open the file:

```bash
ssh volumio@volumio.local
nano /data/configuration/user_interface/vinyltron/config.toml
```

Save with Ctrl+O, Enter, then Ctrl+X, and apply:

```bash
sudo systemctl reload vinyltron
```

The settings page picks up your edits when you open it again. If the display does not change, look for
`Config reload failed`, which names the line at fault:

```bash
journalctl -u vinyltron -n 20 --no-pager
```

Fix a fault before restarting: Vinyltron cannot start with a file it cannot read. Your edits survive plugin
updates.
