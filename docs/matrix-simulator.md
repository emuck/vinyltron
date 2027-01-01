# Matrix Simulator

`tools/matrix-sim.py` is a local browser-based 64x64 LED matrix simulator. It is a
development tool for testing generated frames, colors, and animation behavior before
deploying to real HUB75 hardware.

It does not simulate electrical timing, panel scan artifacts, GPIO contention, or the
subjective brightness of the physical matrix. It does test the part of the pipeline where a
generated display, such as a screensaver or weather renderer, produces a 64x64 RGB frame
and hands it off for display.

## Run

```bash
python3 tools/matrix-sim.py
```

Open:

```text
http://127.0.0.1:8765
```

Optional host/port:

```bash
python3 tools/matrix-sim.py --host 127.0.0.1 --port 8765
```

For the Globe screensaver, `--globe-data FOLDER` adds your own [photo book](screensavers.md#photo-book)
to the Photo Book menu.

## What It Simulates

The simulator mirrors Vinyltron's display handoff boundary:

1. A generator engine produces a 64x64 RGB frame.
2. The simulator exposes that frame as raw RGB bytes from `/api/frame`.
3. The browser paints those bytes onto a 64x64 canvas scaled up with pixelated rendering.

That makes it useful for algorithm and palette work. The browser canvas plays the role of
the RGB matrix frame canvas. The real hardware path still uses `rgbmatrix.SetImage()` and
`SwapOnVSync()`.

The raw frame endpoint returns exactly:

```text
64 * 64 * 3 = 12288 bytes
```

## Current Controls

- **Clock and Temperature**: every `[ambient]` setting, with **Copy [ambient] Settings**. The controls
  under **Pretend** set the weather, time of day and playback for the preview only. See
  [Clock and temperature](clock-and-temperature.md#try-every-option).
- **Engine**: `Brian's Brain`, `Langton's Ant`, `Chaos Game`, `Reaction-Diffusion`,
  `Lissajous`, `Gravity Ballet`, `Rain on Glass`, `Radar Garden`, `Globe`, `Weather`, or one of two still pictures
- **Palette**: color pair or gradient used by the selected engine

Radar Garden previews the built-in `assets/idle.png` image and preserves its original
colors, so palette has no effect. On the Pi it uses current artwork during active
playback and the configured default image otherwise. The simulator does not connect to
Volumio. Random engine/palette rotation is handled by the daemon. Choose individual
engines and palettes explicitly in the simulator.

- **Speed**: `Slow` / `Medium` / `Fast` (4 / 6 / 10 fps) as in the plugin's Screensaver "Speed" setting, plus
  15 fps, the Globe's own default from `config.toml`. Controls browser playback target
- **Density**: initial ready-cell density for Brian's Brain
- **Ant Count**: number of active ants for Langton's Ant
- **Steps Per Frame**: Langton's Ant simulation steps before each rendered frame
- **Points Per Frame**: Chaos Game random midpoint plots before each rendered frame
- **Fade**: Chaos Game per-frame pixel fade
- **Rotation Speed**: Chaos Game vertex rotation per rendered frame
- **Feed Rate**: Reaction-Diffusion Gray-Scott feed rate
- **Kill Rate**: Reaction-Diffusion Gray-Scott kill rate
- **Grid Scale**: Reaction-Diffusion simulation downscale factor (2 = 32x32 grid upscaled to 64x64)
- **Weather Condition**: mock weather icon to render
- **Weather Time**: daytime weather icon or night/moon icon
- **Moon Phase**: mock moon phase, where `0.0` is new and `0.5` is full
- **Bottom Metric**: humidity, AQI, or wind in the weather bottom-left slot
- **Seed**: optional deterministic seed, blank means random
- **Reset Engine**: reseed the current engine
- **Pause / Resume**
- **Toggle Grid**
- **Copy Config Snippet**: copy matching TOML for the selected generated display

Weather uses the same `weather.py` renderer as the daemon. Restart the simulator after
editing that file, because the running Python process keeps imported modules in memory.

## Adding Future Screensavers

Keep future engines behind the same small contract:

```python
class Engine:
    def frame(self) -> PIL.Image.Image:
        ...
```

Then register it in `tools/matrix-sim.py` so `/api/meta`, `/api/reset`, and `/api/frame`
can select it.

Good candidates:

- cyclic cellular automata
- sine plasma with lookup tables

The simulator should stay dependency-light. If a future screensaver needs heavy math,
prototype it here first, then decide whether the daemon should carry that dependency.
