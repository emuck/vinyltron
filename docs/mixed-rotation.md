# Mixed Rotation

Under **When Idle**, set **Show** to **Mixed Rotation**. Choose what to include, the **Time for Each**
(at least five seconds) and the **Order**, then save.

- **Photos:** one of your photos at random per turn; the built-in picture if there are none.
- **Screensavers:** as chosen in the Screensaver section. Their
  Random options pick new choices whenever a screensaver slot starts.
- **Weather:** the display configured in Weather settings.
- **Album Art:** eligible only during active playback with available artwork.
  It can take part even when **While Music Plays** is set to **Use Idle Display**: that only
  stops new albums from interrupting.

Sequential follows the order above, skipping disabled or unavailable categories.
Shuffle visits each available category once per round in random order and avoids
immediate repeats across rounds when possible. Newly available artwork joins the next
round. A single eligible category may repeat. If nothing is eligible, show the default
image until a category becomes available.

The slot duration owns all mixed-mode transitions. **Photo Time** and the screensaver's
**Change Every** still apply in their fixed modes, but do not run inside Mixed Rotation.
Weather and screensaver animation speeds remain independent of slot duration.

With **While Music Plays** set to **Album Art, Then Idle Display**, a new album interrupts rotation for
**Album Art Time**, then rotation resumes with the next category and a fresh slot. Tracks from the same
album do not interrupt or extend the window. With **Album Art**, the art stays up while playing or paused
and nothing rotates. Pausing or
stopping playback ends an album-art rotation slot immediately. Unavailable art is skipped.

**Display On** and the [daily schedule](settings.md#playing-music-outside-the-schedule) still apply.

Run scheduler regression checks with `python3 tools/test-mixed-rotation.py` (Python 3.11+,
Pillow, and requests). Tests substitute hardware, networking, and timers; they do not
connect to the Pi or change its settings.
Run `node tools/test-settings.js` to verify settings persistence and UI hydration
against in-memory files and configuration.
