# Advanced Settings

Everything Vinyltron can do is in one text file on the player, `config.toml`. The
[settings page](settings.md) covers the basics. This guide covers the rest, and needs a computer on the same
network.

## Change a Setting

**1. Turn on SSH.** Open `http://volumio.local/dev` in a browser and press **Enable** under **SSH**. Use your
player's own name or IP address if it is not `volumio.local`.

**2. Connect**, in Terminal on a Mac or Linux, or PowerShell on Windows. The password is `volumio`, unless you
changed it. Nothing shows while you type it.

```bash
ssh volumio@volumio.local
```

**3. Go to the file and make a copy**, so that you can always go back:

```bash
cd /data/configuration/user_interface/vinyltron
cp config.toml config.backup
```

**4. Edit it:**

```bash
nano config.toml
```

Find the `[section]`, and change the value after `=`. If the setting is missing, add it under its section. If
the section is missing, add that at the end. Each section and setting may appear only once. Text needs
quotes, numbers and `true` or `false` do not. Anything after `#` is a note.

Save with Ctrl+O, Enter, then Ctrl+X.

**5. Check it.** This prints `OK`, or the line at fault:

```bash
python3 -c "import toml; toml.load('config.toml'); print('OK')"
```

Fix a fault before you go on. Vinyltron cannot start with a file it cannot read.

**6. Apply it:**

```bash
sudo systemctl reload vinyltron
```

The display follows within a few seconds. Settings marked **restart** below need `restart` instead of `reload`.

**To go back:** `cp config.backup config.toml`, then apply again.

Your edits survive plugin updates. The settings page shows them when you open it again, and changes only its own
settings.

## Look Around

```bash
cat config.toml                                                    # your settings
less /data/plugins/user_interface/vinyltron/vinyltron/config.toml  # every setting, with notes (Q to leave)
journalctl -u vinyltron -n 30 --no-pager                           # what Vinyltron did last
```

The second file holds the defaults. Only read it, because an update replaces it.

To try the clock and screensavers without touching the player, use the [simulator](matrix-simulator.md) on a
computer. It copies the matching lines for `config.toml`.

## Every Setting

A missing setting uses its default. Settings marked * are also on the settings page.

### [volumio]

| Setting | Default | What it does |
|---|---|---|
| `host`, `port` | `"localhost"`, 3000 | Which Volumio to follow. **Restart** |
| `artwork_enabled` * | `true` | `false` is **Use Idle Display** |

### [display]

| Setting | Default | What it does |
|---|---|---|
| `display_on` * | `true` | On or off |
| `brightness` * | 80 | 1 to 100 |
| `gamma` * | 2.2 | Higher gives deeper contrast, lower looks brighter and flatter |
| `startup_delay_seconds` | 5 | Extra wait after Volumio is ready before the idle display starts |
| `rotation` * | 270 | 0, 90, 180 or 270. **Restart** |
| `hardware_mapping` * | `"adafruit-hat-pwm"` | `adafruit-hat-pwm` is Bonnet PWM, `adafruit-hat` is Bonnet, `regular` is Direct GPIO. **Restart** |
| `limit_refresh_rate_hz` * | 0 | 0 for no limit. **Restart** |
| `slowdown_gpio` | 2 | Slows the signals to the panel. Try 3 or 4 if the picture is noisy. **Restart** |
| `disable_hardware_pulsing` | `false` | `true` uses software timing, which flickers more. Set for you with Direct GPIO. **Restart** |
| `panel_type` | `""` | `"FM6126A"` for panels with that chip, if colors are wrong. **Restart** |
| `rows`, `cols` | 64, 64 | Leave these. Vinyltron is made for 64x64. |

### [schedule]

| Setting | Default | What it does |
|---|---|---|
| `enabled` * | `false` | Daily schedule |
| `on_time`, `off_time` * | `"08:00"`, `"23:00"` | 24-hour times |

### [fallback]

What shows when idle.

| Setting | Default | What it does |
|---|---|---|
| `mode` * | `"single"` | `single` (built-in picture), `selected` (one photo), `random_folder`, `screensaver`, `weather` or `mixed` |
| `image` | `"assets/idle.png"` | The built-in picture. Use a full path for your own. |
| `image_folder` | `"/data/INTERNAL/Vinyltron/idle-images"` | Where your photos are |
| `selected_image` * | `""` | File name of the one photo |
| `rotate_seconds` * | 300 | How long each random photo stays. 0 keeps the first. |

### [rotation]

[Mixed Rotation](mixed-rotation.md).

| Setting | Default | What it does |
|---|---|---|
| `photos`, `screensavers`, `weather`, `album_art` * | `true` | What takes part |
| `slot_seconds` * | 60 | Time for each, at least 5 |
| `order` * | `"shuffle"` | `shuffle` or `sequential` |

### [screensaver]

| Setting | Default | What it does |
|---|---|---|
| `engine` * | `"brians_brain"` | `brians_brain`, `langtons_ant`, `chaos_game`, `gray_scott`, `lissajous`, `gravity_ballet`, `rain_on_glass`, `radar_garden`, `globe` or `random` |
| `palette` * | `"cyan_amber"` | `cyan_amber`, `green_magenta`, `blue_red`, `white_violet` or `random` |
| `fps` * | 6 | Frames a second, 2 to 24. Higher moves faster. |
| `reset_seconds` * | 300 | How often it starts afresh. 0 for never. |
| `seed` | `""` | Any text makes the same pattern every time |
| `density` | 0.22 | Brian's Brain: how full it starts, 0.02 to 0.45 |
| `ant_count` | 3 | Langton's Ant: 1 to 8 ants |
| `steps_per_frame` | 96 | Langton's Ant: 1 to 512 steps a frame |
| `points_per_frame` | 320 | Chaos Game: 8 to 2048 points a frame |
| `rotation_speed` | 2 | Chaos Game: degrees a frame, -16 to 16 |
| `fade` | 12 | Chaos Game and Lissajous: how fast trails fade. Lower leaves longer trails. |
| `feed`, `kill` | 0.055, 0.062 | Reaction-Diffusion: small changes switch between spots, worms and coral |
| `grid_scale` | 2 | Reaction-Diffusion: 1 to 4. 1 is finest and slowest. |
| `freq_a`, `freq_b` | 3, 2 | Lissajous: the shape of the figure |
| `drift_speed` | 2 | Lissajous: how fast it unfolds. 0 keeps one shape. |

### [globe]

Every option is listed under [Globe](screensavers.md#globe). Good ones to start with:

| Setting | Default | What it does |
|---|---|---|
| `show_back` | `false` | Glass globe: the far side shows through |
| `terminator` | `false` | Dims the side of the Earth where it is night now |
| `spin_hold_seconds` | 30 | How long it spins between visits |
| `pick_mode` | `"even"` | [Which place comes next](screensavers.md#picking-places) |

### [weather]

| Setting | Default | What it does |
|---|---|---|
| `source` | `"mock"` | `open_meteo` is live, `mock` shows [sample weather](weather.md#preview). Saving a location on the settings page switches to live. |
| `latitude`, `longitude` * | 0.0 | Your location |
| `location_label` * | `""` | For your own reference |
| `units` * | `"imperial"` | `imperial` or `metric` |
| `night_icon` * | `"moon"` | `moon` or `weather` |
| `secondary_metric` * | `"humidity"` | `humidity`, `aqi` or `wind` |
| `refresh_minutes` | 10 | How often the forecast is fetched, 5 to 60 |
| `fps` | 1 | Animation speed, 1 to 10 |

### [overlays]

What is drawn on top. The [clock](#ambient) has its own section.

| Setting | Default | What it does |
|---|---|---|
| `album_art_duration` * | 0 | Seconds the art stays before the idle display returns. 0 keeps it. |
| `format_badge` * | `false` | Audio format label |
| `badge_duration` | 10 | Seconds it stays |
| `format_font` * | `"tom_thumb"` | `tom_thumb`, `tiny5` or `spleen`, also for scrolling text |
| `format_font_path` | `""` | Your own BDF font file. Set `format_font` to `"custom"`. |
| `progress_bar_height` * | 0 | Rows, 0 to 64. 0 is off. |
| `progress_bar_foreground` * | `[255, 255, 255]` | Red, green, blue |
| `progress_bar_background` | `[]` | Color of the unplayed part, such as `[40, 40, 40]`. Empty shows the picture. |
| `scroll_info` * | `"off"` | `off`, `webradio`, `radio` (web, FM, HD, DAB) or `all` |
| `scroll_after_art` * | `false` | Keep scrolling over the idle display |
| `scroll_color` * | `[255, 255, 255]` | Red, green, blue |
| `scroll_speed` * | `"medium"` | `slow`, `medium` or `fast` |
| `scroll_offset` | 2 | Rows below the text. Raise it to keep the Globe's place names clear. |
| `scroll_pause_seconds` | 20 | Rest between passes. 0 repeats without a break. |

`progress_bar` is left from older versions and does nothing.

### [ambient]

The clock and temperature, listed under [Clock and temperature](clock-and-temperature.md#all-settings).

### [photo_manager]

Upload limits. They apply at once. Raising them can leave the player short of memory.

| Setting | Default | What it does |
|---|---|---|
| `max_upload_mb` | 24 | Largest photo file, 1 to 64 |
| `max_megapixels` | 24 | Most pixels in a photo, 4 to 100. Most JPEGs may have four times as many. |
| `max_waiting` | 3 | Photos that may wait while one is converted, 0 to 16 |
