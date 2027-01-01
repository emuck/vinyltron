# Current Weather

Vinyltron can show the weather when idle: temperature, high and low, an icon for the conditions, the next
sunrise or sunset, and humidity, air quality or wind. At night it can show the phase of the moon.

## Enable

1. In the **Weather** section, enter your **Latitude** and **Longitude**, then save.
2. Under **When Idle**, set **Show** to `Weather`, then save. Or include it in
   [Mixed Rotation](mixed-rotation.md).

Saving a valid location switches to live data. Until the first forecast arrives, and without a location, the
display shows made-up sample weather.

To find your coordinates, right-click your town in Google Maps. The first number is the latitude. The
settings page does not look up town names.

Album art comes first. With **Album Art, Then Idle**, weather returns after the chosen time while the music
plays on.

The same forecast gives the temperature for the [clock](clock-and-temperature.md).

## Settings

- **Location Name**: optional, for your own reference
- **Units**: `Imperial` or `Metric`
- **Picture at Night**: the moon phase, or the weather icon
- **Bottom Left**: `Humidity`, `Air Quality` (US index) or `Wind`

How often the forecast is fetched and the animation speed are in
[`config.toml`](settings.md#settings-in-configtoml).

## Live Data

Forecasts come from [Open-Meteo](https://open-meteo.com/), which needs an internet connection and receives
the coordinates you entered. If an update fails, the weather display keeps the last forecast. The temperature
with the clock goes away after three hours without a new one. The moon phase is worked out on the
player.

## Preview

The [matrix simulator](matrix-simulator.md) draws the same display on a computer. Set **Engine** to `Weather`
and choose the condition, time, moon phase and bottom metric.

On the player, `source = "mock"` shows sample weather instead of the live forecast:

```toml
[weather]
source = "mock"                  # mock | open_meteo
mock_condition = "partly_cloudy" # clear | partly_cloudy | cloudy | rain | storm | snow | fog
mock_night = false               # true shows the night display
mock_moon_phase = 0.55           # 0.0 new, 0.5 full, 1.0 new
```
