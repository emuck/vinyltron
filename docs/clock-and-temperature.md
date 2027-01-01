# Clock and Temperature

Vinyltron can draw the time and the temperature into whatever is on the display: album art, photos or
a screensaver. The numerals take their color from the picture, so they read clearly without covering
it. While the temperature shows, the weather joins in: sunlight, moonlight, rain or snow.

## Turn It On

Open Vinyltron Settings, **On Top of the Picture**, and switch on **Clock and Temperature**:

- **Size**: small, medium or large. Large suits coming and going, because it covers much of an album cover.
- **Appears**: all the time, or every so often. It then fades in, stays, and fades out completely.
- **Time Stays** and **Temperature Stays**: how long each shows, one after the other. `0` leaves it out.
- **Fade**: how slowly it comes and goes
- **Format**: 12 or 24 hour, in the time zone set in Volumio

It sits at the bottom right of album art, and drifts slowly over the idle display. All the time, the time and
the temperature take turns. For the time alone, set **Temperature Stays** to `0`.

The temperature needs a location: enter yours in the **Weather** section and save. It stays hidden until
the first forecast arrives, and goes away if none has arrived for three hours. The weather display has its own,
so neither is drawn there.

## Try Every Option

The settings page has the basics. The rest is in the player's `config.toml`, and the simulator shows
what each option does before you touch the player.

**1. Run the simulator** on a computer with Python 3:

```bash
git clone https://github.com/emuck/vinyltron.git
cd vinyltron
python3 -m pip install pillow requests
python3 tools/matrix-sim.py
```

Open <http://127.0.0.1:8765>. Change the options under **Clock and Temperature**, and pick a still
picture or a screensaver under **Engine**. **Pretend** sets the weather, night, music playing, or a faster
clock, for the preview only.

**2. Press Copy [ambient] Settings.**

**3. Put them on the player.** [Turn on SSH](https://developers.volumio.com/SSH%20Connection), connect,
and open the file:

```bash
ssh volumio@volumio.local
nano /data/configuration/user_interface/vinyltron/config.toml
```

Replace the whole `[ambient]` section with what you copied, or add it at the end if there is none. There
must be only one `[ambient]` section. Save with Ctrl+O, Enter, then Ctrl+X.

**4. Apply:**

```bash
sudo systemctl reload vinyltron
```

The display changes within a few seconds, without a restart. If it does not, look for
`Config reload failed`, which names the line at fault:

```bash
journalctl -u vinyltron -n 20 --no-pager
```

Fix a fault before restarting: Vinyltron cannot start with a file it cannot read. Settings made here
survive plugin updates and saves on the settings page. The page changes only its own settings.
See [Settings](settings.md) for the rest of the file.

## All Settings

| Setting | Values | Default | What it does |
|---|---|---|---|
| `enabled` * | `true`, `false` | `false` | On or off |
| `every_seconds` * | 0 to 86400 | 0 | `300` appears every five minutes, counted from one start to the next. `0` is always there, as is a value shorter than the visit itself. |
| `clock_seconds` * | 0, or 5 to 3600 | 20 | How long the time stays. `0` leaves it out |
| `temperature_seconds` * | 0, or 4 to 3600 | 8 | How long the temperature stays. `0` leaves it out |
| `fade_seconds` * | 0 to 10 | 1.2 | Each fade in or out. Kept short enough to leave the numerals fully visible for a while. |
| `size` * | `small`, `medium`, `large` | `medium` | One line in a corner, about a quarter of the picture, or about half. `style` applies to medium and large. Rain and snow end just before small numerals. |
| `clock_hours` * | `12`, `24` | `12` | Clock format |
| `when` | `always`, `idle` | `always` | `idle` leaves album art alone |
| `style` | `glass`, `etched`, `outline` | `glass` | How the numerals are drawn |
| `place` | `drift`, `top_left`, `top_right`, `bottom_left`, `bottom_right` | `drift` | `drift` wanders over the idle display and stays bottom right over album art. A corner is kept everywhere. |
| `presence` | 0.1 to 1.0 | 0.7 | How strongly it shows |
| `weather_effects` | `true`, `false` | `true` | Sun, moonlight, rain or snow with the temperature |

With only one of the two showing, and `every_seconds = 0`, it stays for good and its length does not matter.

\* Also on the settings page. A missing or misspelled value uses the default, and a number outside its
range is brought into it.

The numerals stay above the progress bar and scrolling text. The format badge appears at the top left,
so it can cover them there, and sometimes at the top right, for a few seconds.
