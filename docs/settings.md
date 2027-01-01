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

## More Settings

The clock's style, the Globe's options, fine tuning of the screensavers and more are in a file on the player.
[Advanced settings](advanced.md) shows how to change it, and lists every setting.
