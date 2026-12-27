"""Weather parsing and the forecast kept between renderers. No network."""
import os
import pathlib
import sys
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import weather  # noqa: E402


def forecast(time):
    return {
        'current': {'time': '2026-06-01T' + time, 'temperature_2m': 71.6, 'relative_humidity_2m': 40,
                    'is_day': 1, 'weather_code': 0, 'wind_speed_10m': 5},
        'daily': {'temperature_2m_max': [80, 90], 'temperature_2m_min': [60, 50],
                  'sunrise': ['2026-06-01T05:48', '2026-06-02T05:47'],
                  'sunset': ['2026-06-01T20:25', '2026-06-02T20:26']},
    }


class WeatherTests(unittest.TestCase):
    def setUp(self):
        weather._service = (None, None)

    def parse(self, time):
        return weather.WeatherService(1, 2)._parse_forecast(forecast(time))

    def test_the_sun_event_is_the_next_one(self):
        for time, event, minutes in (('04:00', 'rise', 5 * 60 + 48), ('12:00', 'set', 20 * 60 + 25),
                                     ('21:00', 'rise', 5 * 60 + 47)):
            with self.subTest(time=time):
                data = self.parse(time)
                self.assertEqual((data.sun_event, data.sun_event_min), (event, minutes))

    def test_high_and_low_are_todays(self):
        self.assertEqual((self.parse('21:00').high, self.parse('21:00').low), (80, 60))

    def test_a_new_renderer_starts_with_the_last_forecast(self):
        real = self.parse('12:00')
        with mock.patch.object(weather.WeatherService, '_start_fetch_if_needed'):
            first = weather.MockWeatherRenderer(source='open_meteo', latitude=1, longitude=2)
            self.assertNotEqual(first._current_weather(), real)  # nothing fetched yet: the sample
            first.service._data = real
            again = weather.MockWeatherRenderer(source='open_meteo', latitude=1, longitude=2)
            self.assertEqual(again._current_weather(), real)
            moved = weather.MockWeatherRenderer(source='open_meteo', latitude=3, longitude=2)
            self.assertNotEqual(moved._current_weather(), real)  # another place: not its weather


if __name__ == '__main__':
    unittest.main()
