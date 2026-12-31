#!/usr/bin/env python3
"""Ambient info: legible on any picture, and quiet about it."""
import pathlib
import sys
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from PIL import Image, ImageChops  # noqa: E402

from ambient import LAYOUTS, PLACES, STYLES, WEATHER, Ambient, Turns, clock_lines  # noqa: E402

GRAY = Image.new('RGB', (64, 64), (110, 120, 130))


class AmbientTests(unittest.TestCase):
    def test_every_combination_draws_inside_the_panel(self):
        for layout in LAYOUTS:
            lines = clock_lines(time.struct_time((2026, 1, 1, 20, 48, 0, 0, 1, 0)), layout, twelve_hour=False)
            for style in STYLES:
                for place in PLACES:
                    drawn = Ambient(style, layout, place, 1.0).draw(GRAY, lines, 77.0)
                    box = ImageChops.difference(drawn, GRAY).getbbox()
                    self.assertEqual(drawn.size, (64, 64))
                    self.assertIsNotNone(box)
                    strokes = Ambient(style, layout, place)._placed(lines, (64, 64), 77.0)[0].getbbox()
                    self.assertTrue(strokes[0] >= 1 and strokes[1] >= 1 and strokes[2] <= 63 and strokes[3] <= 63,
                                    (layout, place, strokes))

    def test_numerals_stand_out_on_black_white_and_gray(self):
        for level in (0, 110, 255):
            picture = Image.new('RGB', (64, 64), (level,) * 3)
            low, high = Ambient('glass', presence=0.7).draw(picture, ('10', '42')).convert('L').getextrema()
            self.assertGreater(high - low, 60, level)

    def test_the_rest_of_the_picture_is_untouched(self):
        drawn = Ambient('glass', 'quarter', 'bottom_right', 1.0).draw(GRAY, ('10', '42'))
        self.assertEqual(drawn.crop((0, 0, 24, 64)).tobytes(), GRAY.crop((0, 0, 24, 64)).tobytes())

    def test_nothing_to_show_changes_nothing(self):
        self.assertIs(Ambient().draw(GRAY, ()), GRAY)
        self.assertIs(Ambient().draw(GRAY, ('1',), fade=0), GRAY)

    def test_every_weather_draws(self):
        for weather in WEATHER:
            Ambient(weather=weather).draw(GRAY, ('72\u00b0',), 12.3)

    def test_clock_and_temperature_take_turns_through_nothing(self):
        turns = Turns()
        self.assertEqual(turns.at(10, ('10',), ('72',)), (('10',), 1.0, False))
        self.assertEqual(turns.at(24, ('10',), ('72',)), (('72',), 1.0, True))
        self.assertEqual(turns.at(20, ('10',), ('72',))[1], 0.0)
        self.assertEqual(turns.at(24, ('10',), ()), (('10',), 1.0, False))  # no weather yet

    def test_clock(self):
        midnight = time.struct_time((2026, 1, 1, 0, 5, 0, 0, 1, 0))
        self.assertEqual(clock_lines(midnight, 'quarter'), ('12', '05'))
        self.assertEqual(clock_lines(midnight, 'half', twelve_hour=False), ('00:05',))


if __name__ == '__main__':
    unittest.main()
