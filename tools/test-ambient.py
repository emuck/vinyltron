#!/usr/bin/env python3
"""Clock and temperature: legible on any picture, honest about the weather, out of the way."""
import importlib.util
import logging
import os
import pathlib
import sys
import time
import tomllib
import types
import unittest
from unittest.mock import MagicMock, patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from PIL import Image, ImageChops  # noqa: E402

import ambient  # noqa: E402
from ambient import PLACES, SIZES, STYLES, Ambient, AmbientInfo, Forecast, Settings, read_settings  # noqa: E402

GRAY = Image.new('RGB', (64, 64), (110, 120, 130))
SUNNY = Forecast(72, 'clear', True)
START = 28 * 1000000  # a turn of the default 20 + 8 seconds begins here


CLOCK = {'small': ('20:48',), 'medium': ('20', '48'), 'large': ('20', '48')}


def info(forecast=SUNNY, **section):
    return AmbientInfo({'enabled': True, **section}, lambda: forecast)


def changed(picture, original=GRAY):
    return ImageChops.difference(picture, original).getbbox()


class DrawingTests(unittest.TestCase):
    def test_every_combination_stays_inside_the_panel(self):
        for size in SIZES:
            for lines in (CLOCK[size], ('-18\u00b0',), ('104\u00b0',)):
                for style in STYLES:
                    for place in PLACES + ('drift',):
                        drawing = Ambient(style, size, 1.0)
                        self.assertIsNotNone(changed(drawing.draw(GRAY, lines, place, 77.0)))
                        box = drawing._placed(lines, (64, 64), place, 77.0, 0)[0].getbbox()
                        self.assertTrue(min(box[:2]) >= 1 and max(box[2:]) <= 63, (size, lines, place, box))

    def test_numerals_stand_out_on_black_white_and_gray(self):
        for level in (0, 110, 255):
            picture = Image.new('RGB', (64, 64), (level,) * 3)
            for size in SIZES:
                low, high = Ambient(size=size).draw(picture, CLOCK[size]).convert('L').getextrema()
                self.assertGreater(high - low, 60, (level, size))

    def test_the_rest_of_the_picture_is_untouched(self):
        drawn = Ambient(presence=1.0).draw(GRAY, ('10', '42'))
        self.assertGreaterEqual(changed(drawn)[0], 24)

    def test_reserved_rows_stay_clear(self):
        for size in SIZES:
            for place in PLACES + ('drift',):
                for now in (0, 100, 155):
                    drawing = Ambient(size=size)
                    box = drawing._placed(CLOCK[size], (64, 64), place, now, 12)[0].getbbox()
                    self.assertLessEqual(box[3], 52, (size, place))

    def test_sizes_cover_what_they_promise(self):
        def covered(size, lines):
            left, top, right, bottom = Ambient(size=size)._placed(lines, (64, 64), 'bottom_right', 0, 0)[0].getbbox()
            return (right - left) * (bottom - top) / 4096
        self.assertGreater(covered('large', CLOCK['large']), 0.5)
        self.assertGreater(covered('medium', CLOCK['medium']), 0.25)
        self.assertLess(covered('small', CLOCK['small']), 0.05)

    def test_small_numerals_stay_sharp_while_drifting(self):
        small = Ambient(size='small')
        for now in range(0, 300, 7):
            stroke = small._placed(('12:58',), (64, 64), 'drift', now, 0)[0]
            self.assertEqual({level for _, level in stroke.getcolors()}, {0, 255})

    def test_fading_starts_from_nothing(self):
        def strength(fade):
            return max(high for _, high in ImageChops.difference(Ambient().draw(GRAY, ('1',), fade=fade), GRAY).getextrema())
        self.assertLessEqual(strength(0.02), 6)
        self.assertLess(strength(0.3), strength(1.0))


class SettingsTests(unittest.TestCase):
    def test_config_file_holds_exactly_the_defaults(self):
        section = tomllib.loads((ROOT / 'config.toml').read_text())['ambient']
        self.assertEqual(section, Settings()._asdict())
        self.assertEqual(read_settings(section), Settings())

    def test_bad_values_fall_back_or_are_brought_into_range(self):
        self.assertEqual(read_settings(None), Settings())
        self.assertEqual(read_settings({'enabled': 3, 'style': 'neon', 'presence': 'high', 'clock_hours': 13,
                                        'drift_when_idle': 'yes', 'fade_seconds': float('nan')}), Settings())
        got = read_settings({'enabled': True, 'style': ' Etched ', 'presence': 7, 'clock_seconds': 1, 'temperature_seconds': 0, 'fade_seconds': 99})
        self.assertEqual((got.style, got.presence, got.clock_seconds, got.temperature_seconds, got.fade_seconds), ('etched', 1.0, 5.0, 0.0, 10.0))


class TurnTests(unittest.TestCase):
    def test_clock_and_temperature_take_turns(self):
        both = info()
        clock, temperature = both._moment(True, START + 10), both._moment(True, START + 24)
        self.assertEqual((len(clock.lines), clock.weather, clock.fade), (2, 'none', 1.0))
        self.assertEqual((temperature.lines, temperature.weather, temperature.fade), (('72\u00b0',), 'sun', 1.0))
        self.assertEqual(both._moment(True, START + 20).fade, 0.0)

    def test_comes_and_goes(self):
        visits = info(every_seconds=60)
        seen = {}
        for tenth in range(0, 1300):
            moment = visits._moment(False, START + 7 + tenth / 10)  # a visit begins with the first picture
            seen[tenth / 10] = (len(moment.lines), round(moment.fade, 2)) if moment else None
        self.assertEqual((seen[0], seen[10], seen[20], seen[24]), ((2, 0.0), (2, 1.0), (1, 0.0), (1, 1.0)))
        self.assertEqual((seen[28], seen[59.9], seen[60], seen[70]), (None, None, (2, 0.0), (2, 1.0)))
        self.assertLess(seen[27.9][1], 0.05)  # gone before it is taken away
        self.assertIs(visits.draw(GRAY, False, now=START + 7 + 40), GRAY)

    def test_a_still_picture_wakes_up_for_the_next_visit(self):
        for left_out, length in (({}, 28), ({'temperature_seconds': 0}, 20), ({'clock_seconds': 0}, 8)):
            visits, now, frames = info(every_seconds=60, **left_out), float(START), 0
            visible = []
            while now < START + 130:
                visible.append((now - START, visits._moment(False, now) is not None))
                now += min(1.0, visits.still_until(False, now))  # as the daemon does
                frames += 1
            starts = [b[0] for a, b in zip(visible, visible[1:]) if b[1] and not a[1]]
            ends = [b[0] for a, b in zip(visible, visible[1:]) if a[1] and not b[1]]
            self.assertAlmostEqual(starts[0], 60, delta=0.2)
            self.assertAlmostEqual(ends[0], length, delta=0.2)
            self.assertLess(frames, 1000, left_out)

    def test_a_visit_longer_than_the_interval_never_leaves(self):
        for second in range(0, 200):
            self.assertIsNotNone(info(every_seconds=28)._moment(False, START + second))

    def test_a_long_fade_still_shows_everything(self):
        slow = info(clock_seconds=0, every_seconds=60, fade_seconds=10)
        slow._moment(False, START)
        self.assertEqual(slow._moment(False, START + 4).fade, 1.0)

    def test_no_temperature_until_the_weather_is_known(self):
        self.assertEqual(len(info(None)._moment(True, START + 24).lines), 2)
        self.assertIsNone(info(None, clock_seconds=0)._moment(True, START))
        self.assertIs(info(None, clock_seconds=0).draw(GRAY, True, now=START), GRAY)

    def test_clock_alone_never_asks_for_the_weather(self):
        AmbientInfo({'enabled': True, 'temperature_seconds': 0}, lambda: self.fail('asked'))._moment(True, START)

    def test_both_left_out_shows_nothing(self):
        nothing = info(clock_seconds=0, temperature_seconds=0)
        self.assertIs(nothing.draw(GRAY, True, now=START), GRAY)
        self.assertGreater(nothing.still_until(True, START), 1)

    def test_off_and_idle_only(self):
        self.assertIs(AmbientInfo().draw(GRAY, True), GRAY)
        self.assertIs(info(when='idle').draw(GRAY, False, now=START + 5), GRAY)
        self.assertIsNotNone(changed(info(when='idle').draw(GRAY, True, now=START + 5)))

    def test_drifts_only_when_idle(self):
        self.assertEqual(info()._moment(True, START + 5).place, 'drift')
        self.assertEqual(info()._moment(False, START + 5).place, 'bottom_right')
        self.assertEqual(info(drift_when_idle=False)._moment(True, START + 5).place, 'bottom_right')

    def test_clock_formats(self):
        midnight = time.mktime((2026, 1, 1, 0, 5, 0, 0, 1, -1))
        self.assertEqual(info(temperature_seconds=0)._moment(True, midnight).lines, ('12', '05'))
        self.assertEqual(info(temperature_seconds=0, size='small', clock_hours=24)._moment(True, midnight).lines, ('00:05',))

    def test_a_still_picture_waits_for_the_next_change(self):
        minute = 60.0 * 1000000
        self.assertAlmostEqual(info(temperature_seconds=0).still_until(False, minute + 58), 2.0)
        self.assertAlmostEqual(info(temperature_seconds=0).still_until(True, minute), 0.25)
        for second in range(0, 280):
            self.assertGreater(info().still_until(False, START + second / 10), 0.04)

    def test_weather_effects(self):
        for forecast, effect in ((SUNNY, 'sun'), (Forecast(50, 'clear', False), 'moon'), (Forecast(50, 'fog'), 'none'),
                                 (Forecast(50, 'storm'), 'rain'), (Forecast(20, 'snow'), 'snow')):
            self.assertEqual(ambient.weather_effect(forecast), effect)
            info(forecast).draw(GRAY, True, now=START + 24)
        self.assertEqual(info(weather_effects=False)._moment(True, START + 24).weather, 'none')


def load(name, path, stubs):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, stubs):
        spec.loader.exec_module(module)
    return module


class DaemonTests(unittest.TestCase):
    """The real display and daemon, with a stand-in for the LED matrix."""

    @classmethod
    def setUpClass(cls):
        import requests  # noqa: F401  (kept out of the patched modules below)
        import screensavers  # noqa: F401
        import weather  # noqa: F401
        cls.display_module = load('real_display', 'display.py', {
            'rgbmatrix': types.SimpleNamespace(RGBMatrix=MagicMock(), RGBMatrixOptions=MagicMock())})
        cls.daemon = load('ambient_daemon', 'vinyltron.py', {
            'display': cls.display_module,
            'volumio_client': types.SimpleNamespace(VolumioClient=MagicMock()),
            'toml': types.SimpleNamespace(load=lambda path: tomllib.loads(pathlib.Path(path).read_text()))})
        for name in ('vinyltron', 'real_display'):
            logging.getLogger(name).setLevel(logging.ERROR)

    def setUp(self):
        for target, attr in ((self.daemon.signal, 'signal'), (self.daemon, 'write_pwm_status'),
                             (self.display_module, 'write_pwm_status')):
            p = patch.object(target, attr)
            p.start()
            self.addCleanup(p.stop)
        self.app = self.daemon.Vinyltron(str(ROOT / 'config.toml'))
        self.app._display_on = True
        self.set(temperature_seconds=0)
        self.display = self.app._ensure_display()
        self.sent = []
        self.display._canvas = self.display._matrix.SwapOnVSync.return_value = types.SimpleNamespace(
            SetImage=lambda image, *a, **k: self.sent.append(image.copy()), Clear=lambda: None)

    def set(self, **section):
        self.app._cfg['ambient'] = {'enabled': True, **section}
        self.app._ambient = self.app._new_ambient()

    def test_drawn_on_art_and_idle_but_not_on_the_weather_screen(self):
        plain = GRAY.point(self.display._gamma_lut)
        self.display.show_image(GRAY)
        self.assertIsNotNone(changed(self.sent[-1], plain))
        self.display.show_screensaver_frame(GRAY)
        self.assertIsNotNone(changed(self.sent[-1], plain))
        self.display.show_weather_frame(GRAY)
        self.assertIsNone(changed(self.sent[-1], plain))
        self.set(enabled=False)
        self.display.show_image(GRAY)
        self.assertIsNone(changed(self.sent[-1], plain))

    def test_redrawing_does_not_pile_up(self):
        self.display.show_image(GRAY)
        for _ in range(3):
            self.app._ambient_step_locked()
        self.assertEqual(self.display._current_image.tobytes(), GRAY.tobytes())
        self.assertEqual(len(self.sent), 4)

    def test_no_redraw_when_dark_off_or_moving_by_itself(self):
        self.app._ambient_step_locked()
        self.display.show_screensaver_frame(GRAY)
        self.app._screensaver = object()
        self.app._ambient_step_locked()
        self.app._screensaver = None
        self.display.clear()
        self.app._ambient_step_locked()
        self.display.show_image(GRAY)
        self.set(enabled=False)
        self.app._ambient_step_locked()
        self.assertEqual(len(self.sent), 2)

    def test_sample_weather_is_never_shown(self):
        self.app._cfg['weather'] = {'source': 'mock'}
        self.assertIsNone(self.app._ambient_forecast())

    def test_live_weather_must_be_recent(self):
        service = MagicMock()
        service.snapshot.return_value = types.SimpleNamespace(temperature=41, condition='rain', is_day=False)
        self.app._cfg['weather'] = {'source': 'open_meteo'}
        self.app._ambient_weather = types.SimpleNamespace(service=service)
        service.is_recent.return_value = True
        self.assertEqual(self.app._ambient_forecast(), Forecast(41, 'rain', False))
        service.is_recent.return_value = False
        self.assertIsNone(self.app._ambient_forecast())

    def test_rows_reserved_only_for_music(self):
        self.app._cfg['overlays'].update(progress_bar_height=3, scroll_info='all', scroll_offset=2)
        self.assertEqual(self.app._ambient_reserve(), 0)
        self.app._last_state = {'status': 'play'}
        self.assertEqual(self.app._ambient_reserve(), 3 + 2 + self.display.scroll_height())

    def test_a_fault_leaves_the_picture(self):
        self.app._ambient = MagicMock()
        self.app._ambient.draw.side_effect = ValueError
        with self.assertLogs('vinyltron', 'ERROR') as logs:
            self.display.show_image(GRAY)
            self.display.show_image(GRAY)
        self.assertEqual(len(logs.records), 1)
        self.assertIsNone(changed(self.sent[-1], GRAY.point(self.display._gamma_lut)))


if __name__ == '__main__':
    unittest.main()
