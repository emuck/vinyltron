# Radio and Scrolling Text

Vinyltron understands the FM, HD and DAB radio plugin for Volumio (`rtlsdr_radio`), and can
scroll the title, artist and album across the panel while something plays.

## FM, HD and DAB radio

When the radio plugin is playing, Vinyltron shows the station the way it shows any other
source, with three differences:

- **Format label.** If the **Format Badge** is on, it names the kind of radio instead of a
  bitrate: `FM`, `FM ST` (stereo), `HD`, `HD1` to `HD4` (the HD programme), `DAB` or `RADIO`. It
  is drawn in orange. Stereo and the HD programme come from the text the radio plugin sends.
  Nothing is guessed from the audio format, which the plugin always outputs as 48 kHz / 16 bit.
- **No picture, no stale picture.** The radio plugin sends a generic drawing when a station has
  no artwork of its own. Vinyltron ignores those drawings and shows your idle display instead,
  so the artwork of the last song never stays up under a station.
- **Text changes don't redraw the display.** Some FM stations rewrite their text every few
  seconds. Only a new station, a new picture or retuning counts as a new display. Retuning to a
  station you already heard counts as new.

### Which radio plugin

The radio plugin in the Volumio store, by [foonerd](https://github.com/foonerd/rtlsdr-radio),
plays FM and DAB. FM stereo and HD Radio, for listeners in the United States and Canada, need a
modified version of it that is not published yet. The `FM ST` and `HD` labels appear only with
that version.

Nothing needs to be configured in Vinyltron for radio. It works as soon as the radio plugin plays.

Two limits: a station with no artwork of its own usually gets no format badge, and artwork that fails to
load is not tried again until the station changes.

## Scrolling text

A line of title, artist and album can pass across the bottom of the panel on a black strip, in
the **Text Font**. It is off by default. In the plugin settings, find **Scrolling Text** under **On Top
of the Picture**.

| Setting | What it does |
|---|---|
| Scrolling Text | On or off. |
| For | `All Music`, `All Radio` (web, FM, HD and DAB) or `Web Radio Only`. |
| Over Idle Display | Off: no new pass starts once the idle display is showing (one already under way finishes), so a station with no picture never scrolls. On: keep scrolling over the idle display too. |
| Color | White, amber, green or cyan. |
| `scroll_offset` * | Pixels between the strip and the bottom edge, or the progress bar if one is showing. 0 to 56, default 2. |
| `scroll_pause_seconds` * | Seconds of rest after the text has gone by. 0 repeats without a break. Default 20. |
| Speed | Slow (12 pixels a second), medium (20) or fast (32). |

\* Only in [`config.toml`](settings.md#settings-in-configtoml).

The line reads `Title / Artist / Album`, leaving out blanks and repeats (and the radio plugin's
"FM Radio" / "HD Radio" filler). A new file, stream or station ends the pass under way, and its text starts at
once if scrolling is allowed then (see the settings above). Text that changes within the same stream
or station, such as the next song on the radio, waits for the pass under way, then rests for up to
two seconds.
Accents are removed, because the small fonts have none, and any character the chosen font cannot
draw is dropped. Capitals-only fonts show capitals.

Over the Globe screensaver the strip can cover the place name. A larger `scroll_offset` keeps it clear.

All of them live in the `[overlays]` section of `config.toml` as `scroll_info`,
`scroll_after_art`, `scroll_color`, `scroll_offset`, `scroll_pause_seconds` and `scroll_speed`.
See the [engineering spec](engineering-spec.md) for the file format.
