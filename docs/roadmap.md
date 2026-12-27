# Roadmap: Public Release → Volumio Plugin Store

## M1 — Public Launch

_Privacy and licensing checks are done; the repo is ready for the public-launch checklist
below. End-to-end Bookworm testing (M4) is complete._

- [x] MIT license added
- [x] Home network IP scrubbed from docs
- [x] README updated — plugin install as the lead path, legacy scripts noted as dev tools
- [x] Stale branch reference in `next-steps.md` removed or updated
- [x] Repo flipped to public on GitHub

---

## M2 — Code Audit

_Completed before the plugin store submission (0.4 series). Code added since, such as the
Globe screensaver, radio display and scrolling info, has had its own reviews._

- [x] `vinyltron.py` — orchestrator logic, state machine, SIGHUP handling
- [x] `display.py` — image pipeline, gamma, overlays, schedule
- [x] `volumio_client.py` — Socket.io reconnect loop, state parsing
- [x] `photo_upload_convert.py` — upload pipeline, EXIF handling
- [x] `plugin/index.js` — plugin lifecycle, photo manager server, TOML patching
- [x] Comments audit: keep only where the *why* is non-obvious; remove the rest
- [x] No dead code, no TODO comments, no unused config keys

---

## M3 — Plugin Integration Test

_End-to-end verified on Volumio 3 / Buster hardware and Volumio 4 / Bookworm._

- [x] Install from zip on a fresh Volumio Bookworm install
- [x] The UI settings sections save and round-trip correctly to `config.toml`
- [x] Service lifecycle: start, stop, reload (SIGHUP), restart all behave correctly
- [x] Photo manager: upload, preview, select, delete, random mode
- [x] Uninstall cleans up cleanly; reinstall works from scratch

---

## M4 — Bookworm / Volumio 4 Compatibility

_Plugin targets the current platform._

- [x] `package.json` architectures updated to Bookworm format (`armhf`, `os: ["bookworm"]`, `engines: {node: ">=20", volumio: ">=4"}`)
- [x] `index.js` verified compatible with Node ≥ 20 — replaced deprecated `url.parse()` with `new URL()`
- [x] `plugin/install.sh` updated for Bookworm pip behavior (PEP 668 / `--break-system-packages`)
- [x] `plugin/UIConfig.json` reviewed against current Volumio UI framework — no changes needed
- [x] End-to-end test on Volumio 4 / Bookworm hardware
- [x] Hardware-pulse mode verified on Volumio 4 / Bookworm by disabling `snd_bcm2835`
  with `/boot/userconfig.txt` and `/boot/cmdline.txt` boot args; see
  `docs/engineering-spec.md`.

---

## M5 — Documentation Polish

_Docs are accurate, sparse, and useful to a new user finding the repo cold._

- [x] README is the single entry point: quick start via plugin, hardware wiring, architecture diagram
- [x] `docs/next-steps.md` converted from dev log to forward-looking notes or removed
- [x] `docs/features.md` removed — content folded into engineering-spec.md
- [x] `CHANGELOG.md` current through store submission version
- [x] Internal dev scripts (`deploy.sh`, `dev-install-plugin.sh`) have one-line headers explaining their purpose

---

## M6 — Plugin Store Submission ✓

_Goal: get the plugin live in the Volumio beta channel._

- [x] Fork `volumio/volumio-plugins-sources-bookworm`
- [x] Add plugin to fork under top-level `vinyltron/`
- [x] Run `volumio plugin submit` from a running Volumio device
- [x] PR opened; submission checklist completed
- [x] Respond to Volumio team review feedback
- [x] Plugin live in beta channel

---

## Future — Photo Manager Hardening

_For now the home network is trusted: the Photo Manager has no password and listens on every
network interface of the Pi._

- [ ] Optional password for the Photo Manager, and a setting to turn it off or limit it to the
      local network
- [ ] Keep every photo that the current book or its backup refers to, so that restoring
      `places.json.bak` also restores the pictures
- [ ] Roll back to the previous version when an update fails part-way
- [ ] Move the root-owned PWM setup state out of the folder that the `volumio` user owns

---

## Known Limitations

_Accepted for 0.5.0; none has been seen to cause a problem in normal use._

- A slow album-art fetch can, rarely, show the previous track's art, and a reload applies new
  settings piece by piece rather than all at once
- After a clean Volumio disconnect the display keeps its last picture until the reconnect
- The Globe loads map tiles on a background thread; a slow card can show detail late
- Editing photos in a long batch can reload the daemon more than once
- Radio: no format label for a station without artwork, no retry of failed artwork, and
  scrolling text can cover the Globe's place name
- The photo book has no format version and its entries no permanent ids; the plugin reads
  `config.toml` with patterns, not a TOML parser
- Some code is repeated between the daemon, the helpers and the simulator
- Old private network addresses remain in the project's history, which was deliberately kept

---

## Future — Display Backend Interface

_Vinyltron reaches the panel through one library, `rgbmatrix` (GPL-2.0), used only in
`display.py`. Putting a small interface between the two lets the panel driver be replaced, for
example in a closed-source product, without touching the rest of the code._

The part of the library that Vinyltron uses is small:

- create the matrix from options (size, chain, hardware mapping, PWM bits, refresh limit, slowdown)
- make an off-screen frame, draw a 64x64 image into it, and swap it in on the next vertical sync
- set brightness, and clear

- [ ] Define a `Panel` interface with those calls (`show(image)`, `set_brightness(value)`,
      `clear()`, `close()`) and a simulator/test implementation that needs no hardware
- [ ] Move all `rgbmatrix` code behind it as the default backend; no behaviour change
- [ ] Settle which hardware options are common to every backend and which belong to one
- [ ] A second backend, only when a use needs one: a licensed or permissively licensed driver, or
      an own implementation (note: HUB75 has no formal standard. It is a convention for
      shift-register panels, and a driver has to meet the timing of the panel's driver chips on
      its own. The Pi's PWM/DMA hardware, bit-plane timing and chip start-up sequences are the
      hard part, not the interface.)
- [ ] Review the licensing of the whole package before any closed-source use

---

## Future — Turntable Listening Mode

_The name Vinyltron points here._

The long-term idea is automatic artwork display for records and other analog sources:
put the needle down, let Vinyltron listen, identify the track, fetch the artwork, and show
it on the same matrix.

Possible flow:

```text
IDLE
  audio level rises above threshold for a few seconds
DETECTING
  capture short audio clip and send it to a recognition backend
MATCHED
  resolve artist/album/track metadata and fetch artwork
DISPLAYING
  keep showing artwork until a long silence suggests the record stopped or the side changed
IDLE
```

Open research items:

- [ ] Find a free, low-cost, or self-hostable Shazam-like recognition backend suitable for
      personal/home use
- [ ] Prototype USB microphone or line-input capture on the Pi without interfering with
      Volumio playback or the GPIO matrix timing
- [ ] Tune onset and silence detection so between-track gaps do not cause false lookups,
      but flipping a record side does
- [ ] Fetch artwork from a reliable source such as MusicBrainz / Cover Art Archive after a
      recognition match
- [ ] Decide whether this belongs inside the Volumio plugin or as a separate companion
      service feeding the same display daemon

UX goal: put needle on record, artwork appears a few seconds later, no app interaction.
