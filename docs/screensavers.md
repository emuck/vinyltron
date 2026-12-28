# Screensavers

Vinyltron can use an animated screensaver as the idle fallback instead of a static image.
When Volumio provides artwork and artwork display is enabled, a new album returns the
matrix to album art. A positive Album Art Duration returns to the screensaver after that
window; later tracks from the same album do not restart it. Duration `0` keeps artwork on.

## How To Enable

Open Vinyltron Settings and set:

- **Idle Mode**: `Screensaver`
- **Screensaver**: `Brian's Brain`, `Langton's Ant`, `Chaos Game`, `Reaction-Diffusion`,
  `Lissajous`, `Gravity Ballet`, `Rain on Glass`, `Radar Garden`, `Globe`, or `Random`
- **Palette**: choose a color pair or `Random`
- **Speed**: `Slow`, `Medium`, or `Fast`
- **Reset Interval**: seconds between random state resets, or `0` to disable

Choose **Screensaver → Random** to pick an engine when the screensaver starts and
a different engine at every reset interval. **Palette → Random** independently picks
a different color pair at the same times. Either setting can be random while the other
stays fixed. With a reset interval of `0`, the initial choices stay until the screensaver
next starts. Random choices avoid immediately repeating the previous selection.
Radar Garden preserves image colors, so changing its palette has no visible effect.

In [Mixed Rotation](mixed-rotation.md), a screensaver slot uses these engine and palette
choices, but Slot Duration replaces Reset Interval as the scene-change timer.

The screensaver appears anywhere Vinyltron would otherwise show fallback art:

- playback stopped after the normal debounce
- startup while idle
- scheduled display-on idle state
- album-art fetch failure
- playback with Volumio artwork disabled
- playback after the Album Art Duration expires

During early service startup, Vinyltron keeps the matrix display uninitialized for every
idle fallback mode. It polls Volumio's local `/status` endpoint and only starts the idle
display after Volumio reports `ready` plus a short extra grace period. Playback artwork can
still initialize the matrix immediately. This keeps boot lighter while Volumio, networking,
and the web UI finish coming up. If `/status` never reports `ready`, Vinyltron starts the
idle display anyway after 5 minutes so the matrix doesn't stay blank indefinitely.

It stops on playback artwork, display off, config reload, service stop, and shutdown.

## Globe

A wireframe Earth, anti-aliased by drawing at 4x and downsampling. It spins, then visits a
place: it flies there, zooms from the whole globe to the country and then the metro area,
pulses a marker, scrolls the name along the bottom and zooms back out.

- **Globe:** coastlines, country borders, a 30 degree graticule and the limb.
- **Country:** finer coastlines and borders, lakes, and state lines for large countries.
- **City:** about 135 km across, with urban areas, rivers and lakes. There are no streets.

With nothing to set up it tours 330 national capitals and major cities, labelled like
"Denver, CO" or "Tokyo, Japan". Add a [photo book](#photo-book) and it tours your own places
instead. The tour carries on where it left off when the screensaver is reset or interrupted
(not after the service restarts, and not when `seed` is set, which repeats the same tour).

![Globe screensaver](images/screenshot-globe.png)

Globe is part of the Random engine rotation. Its settings live in `[globe]` in
`config.toml`:

```toml
[globe]
palette = "amber"        # amber | shared | cyan_amber | green_magenta | blue_red | white_violet
fps = 15                 # replaces [screensaver].fps for this engine; clamped to 2-24
spin_seconds = 60
tilt_degrees = 23.4
graticule_degrees = 30   # 0 disables
borders = true
show_back = false        # "glass globe": faint far-side lines
terminator = false       # dim the night side using the current UTC time
supersample = 4          # 1-4
background = "black"     # black | navy
coast_brightness = 1.0
borders_brightness = 0.40
graticule_brightness = 0.12
limb_brightness = 0.25
back_brightness = 0.08
zoom = true              # false only spins
spin_hold_seconds = 30   # spinning time between city visits
hold_seconds = 8
zoom_in_seconds = 4
zoom_out_seconds = 3
city_radius = 3000       # larger zooms in further
urban_brightness = 0.30
states_brightness = 0.22
rivers_brightness = 0.35
lakes_brightness = 0.60
data_dir = "/data/INTERNAL/Vinyltron/places"   # your photo book
pick_mode = "even"       # even | on_this_day | recent  (see Picking places)
prefer_photos = true     # only visit places that have photos, if any do
home_country = ""        # optional, e.g. "United States"
home_share = 0.66        # even mode, with home_country: its share of visits
show_place_dots = true
show_photos = true
photo_seconds = 4
max_photos = 3
```

The plugin's **Speed** setting does not affect Globe. The **Palette** setting affects it
only when set to `Random`, or when `[globe].palette = "shared"`. Brightness values apply
before the display's gamma correction, so dim elements look much fainter on the panel
than in the simulator.

Geometry is [Natural Earth](https://www.naturalearthdata.com/) 1:110m, 1:50m and 1:10m
(public domain), prebuilt into `assets/globe/` (about 2.3 MB). Rebuild it on a development machine with
`python3 tools/build-globe-data.py`. The town names for photos come from
[GeoNames](https://www.geonames.org/) (CC BY 4.0), built by `tools/build-town-list.py`.

### Photo book

A photo book is a folder with a `places.json` file and a `photos/` folder. On the player it
is `Vinyltron/places/` on the **Internal Storage** network share (`data_dir`). It stays on the
player: photos go from your phone to the player over your own network, and nothing is sent to
an internet service. Plugin updates leave it alone.

#### Albums

Every place belongs to one album, so different collections stay apart. On the Photo Manager's
**Globe** tab, **Show on the globe** picks one album, or all of them; the globe changes
straight away. Choose or type the album when adding photos, and move a place with **Edit**.
Places that name no album are in **My Photos**.

#### From your phone

Open the [Photo Manager](install.md) (the URL is in the plugin's **Idle / Photo Fallback** settings) and either:

- on the **Globe** tab, tap **Add Photos to Globe**; or
- on the **Idle Photos** tab, add photos as usual: **Add to Globe photo book** is ticked, so
  they are used in both places. Untick it first to keep them out of the book.

The player reads each photo's date and location (JPEG or HEIC) and names the nearest town from
an offline list (the town is left out when it is over 50 km away, and the region and country over
500 km). A photo taken within 150 m of a place in the same album joins it. If a photo has no
location, you search for a town, island, beach or national park, such as `Lagos, Portugal` or
`Portland, OR`. For anywhere else, paste its coordinates from Google Maps, such as
`11.985, 121.906`. Your browser sends the name you type to
[Open-Meteo](https://open-meteo.com/) to search; photos and their locations stay on the player.
Without internet, the search covers the towns in the player's own list. The **Globe** tab lists the places, where you can rename,
redate, move or delete them. The Photo Manager has no password: anyone on your network can
see and change these places.

The player keeps only a 64x64 copy of each photo, without its metadata; the book itself records
each place's coordinates and dates. The previous version of `places.json` is saved as
`places.json.bak`. Deleting a place also deletes its photos, so restoring the backup brings back
the place but not those photos.

#### Writing the file yourself

```json
{"places": [
  {"name": "Old Harbour", "city": "Copenhagen", "country": "Denmark",
   "lat": 55.68, "lng": 12.59, "date": "2025-06-14", "photos": ["harbour.jpg"]},
  {"name": "Trailhead", "city": "Moab", "state": "UT", "country": "United States",
   "lat": 38.57, "lng": -109.55}
]}
```

| Field | Meaning |
|---|---|
| `lat`, `lng` | Required. South and west are negative. |
| `name`, `city`, `state`, `country` | Scroll along the bottom. US places show the state code. |
| `date` | `YYYY-MM-DD` or `YYYY-MM`; shown as `Jun 2025`. |
| `dates`, `visits` | Optional: every visit date (for `on_this_day`), and a count (brighter dot). |
| `album` | Optional album name. |
| `source` | Optional. A tool that rebuilds a book can set it (for example `import`); the Photo Manager changes it to `edited` when you change the place, so a rebuild can keep your changes. |
| `photos` | File names in `photos/`. JPEG or PNG, any size; they are turned upright and cropped square. For iPhone HEIC files, use the Photo Manager. |

Every place is a dot on the globe. The tour visits the places that have photos (all places if
none do) and draws from the album chosen under **Show on the globe**, or from every album.

#### Picking places

`pick_mode` decides which place comes next. A place is never repeated until the others have had
a turn (up to the last 20 visits, or 30 in `recent` mode). When home and abroad are weighted
(below), this applies within the group chosen for that visit.

- `even` (default): every place has equal odds, whatever the visit counts.
- `on_this_day`: places visited on today's date in any year; if there are none, as `even`.
- `recent`: the 30 places with the latest visit, newest first, round and round.

`prefer_photos` limits all three modes to places that have photos, when any do.

#### Favouring one country

By default every place has equal odds. To visit one country more often, set both options in
`[globe]`:

```toml
home_country = "United States"   # a country name or code such as US, UK
home_share = 0.66                # 0 to 1; the share of visits to that country
```

Each visit first picks home or abroad (66% home here), then a place at random within that
group, so a place visited once is as likely as one visited often. Notes:

- It applies to whatever the globe is showing, the chosen album or all albums, and the same
  percentage is used for every album. There is no setting per album.
- If the shown places are all at home or all abroad, there is nothing to split and every place
  has equal odds.
- A mostly home album with a few places abroad sends `1 - home_share` of its visits to those few
  places. Clear `home_country` for such an album.
- It only applies to `pick_mode = "even"`.
- Leave `home_country` empty to turn it off.
Changes made in the Photo Manager reach the running globe a few seconds after you stop editing
(the player reloads once, eight seconds after the last edit; choosing another album
reloads it at once). A file you edit by hand is picked up at the next reset (`[screensaver]
reset_seconds`), or when the player restarts. If it has a mistake, the log says where and the city
tour carries on. A photo that is a link to another file is ignored.

The characters shown are those of the Latin pixel font; others are left out.

Preview a book with `python3 tools/matrix-sim.py --globe-data FOLDER`.

#### Troubleshooting: no location found

**Test a photo.** Add it on the **Globe** tab. The result says either *Location read from the
photo* or *No location in this photo*. Nothing is stored until it has a location, so this is
safe to try (choose **Skip** to discard it). A photo already in the chosen album reports *Already in* that album.

To test a file directly, on a computer with Pillow or on the player:

```bash
python3 /data/plugins/user_interface/vinyltron/vinyltron/photo_book.py check photo.heic
```

It prints the date and location it finds, or `NOT FOUND`. (Reading HEIC needs `heif-convert`,
which the installer adds when it can reach the Debian backports source; check with
`which heif-convert`.) On a computer with this repository, run `python3 photo_book.py check
photo.heic` from its top folder instead.

**If it is not found,** check in this order:

1. **Does the photo have a location at all?** In the iPhone Photos app, swipe up on it: a map
   appears if it does. If it does not, for future photos allow it under **Settings → Privacy &
   Security → Location Services → Camera**.
2. **Did the phone remove it while uploading?** In the photo picker, tap **Options** and make
   sure **Location** is on, then add the photo again.
3. **Was it taken from inside the upload page?** Safari can leave the location off photos taken
   with **Take Photo**. Take it with the Camera app first, then pick it from the library.
4. **Did it arrive from a message or social app?** Those copies often have no location. Use the
   original.

You can always choose the town by hand instead.

### Performance

`python3 tools/bench-globe.py` on a Raspberry Pi 3B (Python 3.11.2, Pillow 9.5.0,
2026-12-10, daemon running), default settings, `frame()` time:

| Mode | Mean | p95 | Max |
|---|---|---|---|
| spinning globe | 22.6 ms | 25.9 ms | 29.2 ms |
| `--zoom city` (redrawn every frame) | 16.0 ms | 35.1 ms | 53.0 ms |
| `--zoom cycle` (21 full city visits) | 12.8 ms | 32.1 ms | 55.4 ms |

With `--places 1000` (a photo book's dots, text and photos): spinning 29.9 ms mean /
34.0 ms p95, city zoom 41.0 ms p95, full cycle 34.9 ms p95 and 62.3 ms max. Photos are
decoded in the background; a 12 megapixel JPEG takes about 0.1 s and a PNG about 1.5 s.

Glass globe and day/night together roughly double the spinning cost (44 ms mean).

## Radar Garden

A rotating sweep reveals the original colors of the current album artwork at full
brightness, with pixels fading after the beam passes. When playback is paused or
stopped, or artwork is unavailable, it scans the configured default fallback image.
The simulator previews the built-in idle image. Palette settings do not recolor this
effect, since it preserves the source image colors. Included in Random selection.

## Rain on Glass

Small droplets collect and merge on glass, then slide down as they grow heavier.
Faint wet trails fade behind them, with bright highlights and lens-like sampling of
a softly drifting background glow. All palettes and Random selection are supported.

## Gravity Ballet

Four colored bodies orbit a heavier star, leaving fading trails and bright white heads.
All five bodies attract one another using softened Newtonian gravity and velocity-Verlet
integration. Close encounters are softened to avoid extreme accelerations; the camera
follows the central star. This is a stylized gravitational system, not a model of a
particular solar system. Speed controls simulation playback rate. Each reset seeds new
orbital phases and speeds; all palettes and Random selections are supported.

## Brian's Brain

**Brian's Brain** is a cellular automaton invented by Brian Silverman. It has a more
active, neon-circuit look than Conway's Game of Life, which makes it a good fit for a 64x64
LED matrix.

Each LED is one cell with three states:

| State | Display role | Next state |
|---|---|---|
| `Dead` | off / black | becomes `Ready` only with exactly two ready neighbors |
| `Ready` | bright live pixel | always becomes `Dying` |
| `Dying` | dim trail pixel | always becomes `Dead` |

Every frame counts the eight surrounding neighbors for each cell. Only neighbors in the
`Ready` state count. The update rules are:

1. `Ready -> Dying`
2. `Dying -> Dead`
3. `Dead -> Ready` when exactly two neighbors are `Ready`
4. all other `Dead` cells stay `Dead`

Vinyltron wraps the grid at the edges, so the left edge connects to the right edge and the
top edge connects to the bottom. That avoids dead borders and keeps patterns moving across
the whole matrix.

## Visual Design

Brian's Brain uses a two-color palette:

- `Ready`: bright electric color
- `Dying`: darker trail color
- `Dead`: black

Available palettes:

- `Cyan / Amber`
- `Green / Magenta`
- `Blue / Red`
- `White / Violet`

The result is a constantly moving pattern of sparks, trails, and branching structures. If
the automaton gets too quiet, Vinyltron reseeds it so the idle display does not burn down to
black during long listening sessions. The reset interval also forces a fresh random state
periodically, which helps if a run condenses into a less interesting pattern.

## Langton's Ant

Langton's Ant is a two-state cellular automaton with a moving agent. Vinyltron runs several
ants at once so their paths collide and keep changing instead of settling into a single
predictable highway.

Each ant follows simple rules:

1. On an off cell, turn right, switch the cell on, then move forward.
2. On an on cell, turn left, switch the cell off, then move forward.
3. At panel edges, wrap around to the opposite side.

Each ant uses a different color from the selected palette. The result is a neon trail maze:
mostly geometric, very lightweight, and visually distinct from Brian's Brain.

## Chaos Game

Chaos Game is a fractal generator. It starts with a point, repeatedly chooses one triangle
vertex at random, then moves halfway from the current point toward that vertex and lights
the new point. Random choices gradually reveal a structured Sierpinski-style triangle.

Vinyltron keeps it screensaver-like by rotating the triangle vertices and fading old
points. That makes the fractal breathe instead of settling into a static picture.

Advanced tuning controls how many random points are plotted per rendered frame, how quickly
older pixels fade, and how fast the triangle vertices rotate.

## Reaction-Diffusion (Gray-Scott)

Reaction-Diffusion runs the classic Gray-Scott two-chemical model: each cell holds
concentrations of chemicals U and V that diffuse into neighboring cells and react with each
other according to feed and kill rates. Starting from a few seeded patches, the simulation
settles into a self-sustaining pattern of spots, worms, or coral-like growth that never
fully repeats.

To keep this affordable on a Pi 3B, the simulation runs on a downscaled grid (32x32 by
default, `grid_scale = 2`) and the result is bilinear-upscaled to the panel size. The V
concentration is mapped through a color gradient using the selected palette, giving a
"lava lamp" look: dark background, glowing mid-tones, and bright highlights where the
reaction is most active.

Advanced tuning controls the feed rate, kill rate, and grid scale. Lower kill values tend
to produce faster-spreading "worm" patterns; higher values tend toward more static spots.

## Lissajous

Lissajous draws a parametric Lissajous figure — the path traced by a point whose x and y
coordinates follow independent sinusoidal oscillations at different frequencies. The default
frequency ratio is 3:2, producing a smooth three-lobed orbit. Older pixels fade out, leaving
a glowing trail that retains the figure's shape while the phase drifts slowly over time.

The figure is fully redrawn each frame from a parametric equation, so there is no grid to
reset. The starting phase and drift direction come from the seed, and the pattern then changes
continuously through phase drift. Speed controls the drift rate; a slower setting extends the
visible trail.

Advanced tuning controls the frequency ratio (`freq_a`, `freq_b`), trail fade rate, and
drift speed.

## Configuration Model

The Volumio plugin UI only exposes controls that make sense across screensavers:

- screensaver engine
- palette
- speed
- reset interval

Engine-specific tuning stays in the daemon config file for advanced users:

```toml
[display]
startup_delay_seconds = 5

[screensaver]
engine = "brians_brain"
palette = "cyan_amber"
fps = 6
reset_seconds = 300

# Advanced Brian's Brain tuning
density = 0.22

# Advanced Langton's Ant tuning
ant_count = 3
steps_per_frame = 96

# Advanced Chaos Game tuning
points_per_frame = 320
fade = 12
rotation_speed = 2

# Advanced Reaction-Diffusion (Gray-Scott) tuning
feed = 0.055
kill = 0.062
grid_scale = 2

seed = ""
```

The config file lives at:

```text
/data/configuration/user_interface/vinyltron/config.toml
```

`[display].startup_delay_seconds` is exposed in the plugin UI as **Startup Delay
(seconds)**. It is an extra grace period after Volumio's `/status` endpoint reports
`ready`, before any idle fallback mode starts the matrix. Set it to `0` to start the idle
display as soon as Volumio reports ready.

After editing the config over SSH, reload the daemon:

```bash
sudo systemctl reload vinyltron
```

## Performance

The implementation is deliberately small and Pi 3B-friendly:

- no NumPy
- no new compiled dependency (only Pillow, which Vinyltron already needs)
- compact `bytearray` grids for automaton state
- precomputed neighbor indexes
- one RGB byte buffer per frame
- modest default speed: 6 FPS

The generated frame is handed to the same display path as album art and fallback images, so
gamma correction, overlays, and the matrix driver's double-buffered `SwapOnVSync` path still
apply.

## Simulator

Use the browser simulator to preview colors and motion before installing on hardware:

```bash
python3 tools/matrix-sim.py
```

Then open:

```text
http://127.0.0.1:8765
```

See [matrix-simulator.md](matrix-simulator.md) for details.
