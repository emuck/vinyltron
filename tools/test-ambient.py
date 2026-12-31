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
NOON = time.mktime((2026, 6, 1, 12, 0, 0, 0, 0, -1))


CLOCK = {'small': ('20:48',), 'medium': ('20', '48'), 'large': ('20', '48')}


def info(forecast=SUNNY, **section):
    return AmbientInfo({'enabled': True, **section}, lambda: forecast)


def at(ambient_info, now, idle=False, wall=NOON):
    return ambient_info.look(idle, now, wall)[0]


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

    def test_too_little_space_shows_nothing(self):
        for size in SIZES:
            for reserve in range(0, 70):
                drawing = Ambient(size=size)
                masks = drawing._placed(CLOCK[size], (64, 64), 'bottom_right', 0, reserve)
                if masks is None:
                    self.assertGreater(reserve, 28, size)
                    self.assertIs(drawing.draw(GRAY, CLOCK[size], reserve=reserve), GRAY)
                else:
                    self.assertLessEqual(masks[0].getbbox()[3], 64 - reserve)

    def test_rain_and_snow_end_above_small_numerals(self):
        white = Image.new('RGB', (64, 64), (255, 255, 255))
        for weather in ('rain', 'snow'):
            for place in PLACES + ('drift',):
                for now in range(0, 40):
                    drawn = Ambient(size='small', presence=1.0).draw(white, ('-18\u00b0',), place, now, 1.0, weather, reserve=3)
                    strip = drawn.crop((0, 49, 64, 64)).convert('L')
                    self.assertEqual(strip.getpixel((32, 0)), 0)
                    dry = Ambient(size='small', presence=1.0)._placed(('-18\u00b0',), (64, 64), 'bottom_left' if 'left' in place else 'bottom_right', 0, 3)[0]
                    lit = strip.point([0] * 128 + [255] * 128)
                    self.assertIsNone(changed(lit, dry.crop((0, 49, 64, 64))))  # numerals and nothing else
        half = Ambient(size='small').draw(white, ('7',), fade=0.5, weather='snow').getpixel((5, 60))[0]
        self.assertTrue(100 < half < 156)  # the strip comes and goes with them

    def test_color_glides_to_a_new_picture(self):
        red, blue = Image.new('RGB', (64, 64), (200, 0, 0)), Image.new('RGB', (64, 64), (0, 0, 200))
        drawing = Ambient()
        drawing.draw(red, ('1',), now=100.0)
        self.assertTrue(drawing.settled)
        first = drawing._tint
        drawing.draw(blue, ('1',), now=100.05)
        self.assertEqual((drawing._tint, drawing.settled), (first, False))
        for step in range(1, 40):
            drawing.draw(blue, ('1',), now=100 + step / 4)
        self.assertTrue(drawing.settled)
        self.assertGreater(drawing._tint[2], drawing._tint[0] + 100)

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
                                        'place': 'middle', 'weather_effects': 'yes', 'fade_seconds': float('nan')}), Settings())
        got = read_settings({'enabled': True, 'style': ' Etched ', 'presence': 7, 'clock_seconds': 1, 'temperature_seconds': -3, 'fade_seconds': 99})
        self.assertEqual((got.style, got.presence, got.clock_seconds, got.temperature_seconds, got.fade_seconds), ('etched', 1.0, 5.0, 4.0, 10.0))


def timeline(ambient_info, seconds, before=lambda now: None):
    """[(second, moment)] of every change, waiting between looks as the daemon does."""
    now, changes = 0.0, []
    while now < seconds:
        before(now)
        moment, wait = ambient_info.look(False, now, NOON + now)
        if not changes or changes[-1][1] != moment:
            changes.append((round(now, 2), moment))
        now += max(0.02, min(1.0, wait))
    return changes


def begins(changes):
    """[(second, 'clock', 'temperature' or None)] whenever that changes."""
    seen = []
    for second, moment in changes:
        what = None if moment is None else 'temperature' if '\u00b0' in moment.lines[0] else 'clock'
        if not seen or seen[-1][1] != what:
            seen.append((round(second), what))
    return seen


class TurnTests(unittest.TestCase):
    def test_clock_and_temperature_take_turns(self):
        both = info(weather_effects=False)
        self.assertEqual(begins(timeline(both, 60)), [(0, 'clock'), (20, 'temperature'), (28, 'clock'), (48, 'temperature'), (56, 'clock')])
        both = info()
        for second, fade in ((0, 0.0), (10, 1.0), (20, 0.0), (24, 1.0), (28, 0.0)):
            self.assertEqual(at(both, second).fade, fade)
        self.assertEqual((at(both, 52).lines, at(both, 52).weather), (('72\u00b0',), 'sun'))

    def test_comes_and_goes(self):
        for left_out, visit in (({}, [(0, 'clock'), (20, 'temperature'), (28, None)]),
                                ({'temperature_seconds': 0}, [(0, 'clock'), (20, None)]),
                                ({'clock_seconds': 0}, [(0, 'temperature'), (8, None)])):
            got = begins(timeline(info(every_seconds=60, weather_effects=False, **left_out), 119))
            self.assertEqual(got, visit + [(second + 60, what) for second, what in visit])
        visits = info(every_seconds=60)
        at(visits, 0)
        self.assertLess(at(visits, 27.9).fade, 0.05)  # gone before it is taken away

    def test_a_visit_longer_than_the_interval_never_leaves(self):
        self.assertNotIn(None, [moment for _, moment in timeline(info(every_seconds=28), 200)])

    def test_changes_at_once_without_a_fade(self):
        changes = timeline(info(fade_seconds=0, weather_effects=False), 59)
        self.assertEqual([second for second, _ in changes], [0, 20, 28, 48, 56])

    def test_a_still_clock_only_changes_with_the_minute(self):
        changes = [second for second, _ in timeline(info(temperature_seconds=0, fade_seconds=0), 200)]
        self.assertEqual(changes, [0, 60, 120, 180])

    def test_a_long_fade_still_shows_everything(self):
        slow = info(clock_seconds=0, every_seconds=60, fade_seconds=10)
        at(slow, 0)
        self.assertEqual(at(slow, 4).fade, 1.0)

    def test_finding_the_time_does_not_disturb_the_visit(self):
        visits = info(every_seconds=60)
        at(visits, 0, wall=0)
        self.assertEqual(at(visits, 10, wall=NOON), ambient.Moment(('12', '00'), 1.0, 'none', 'bottom_right'))
        self.assertIsNone(at(visits, 30, wall=5))
        self.assertIsNotNone(at(visits, 61, wall=NOON))

    def test_weather_joins_and_leaves_without_a_jump(self):
        weather = [None]
        joined = AmbientInfo({'enabled': True, 'weather_effects': False}, lambda: weather[0])
        self.assertEqual({at(joined, second).lines for second in range(2, 100)}, {('12', '00')})
        weather[0] = SUNNY
        self.assertEqual(at(joined, 100).fade, 1.0)  # the clock stays as it is, and the turns begin
        self.assertEqual(at(joined, 122).lines, ('72\u00b0',))
        weather[0] = None
        self.assertIsNone(at(joined, 123))  # old weather is not shown
        self.assertEqual({len(at(joined, second).lines) for second in range(128, 200)}, {2})

    def test_weather_waits_for_the_next_visit(self):
        weather = [None]
        visits = AmbientInfo({'enabled': True, 'every_seconds': 60}, lambda: weather[0])
        self.assertIsNotNone(at(visits, 0))
        self.assertIsNone(at(visits, 23))
        weather[0] = SUNNY
        self.assertIsNone(at(visits, 24))
        self.assertEqual(len(at(visits, 65).lines), 2)
        self.assertEqual(at(visits, 84).lines, ('72\u00b0',))

    def test_no_temperature_until_the_weather_is_known(self):
        self.assertIsNone(at(info(None, clock_seconds=0), 0))

    def test_clock_alone_never_asks_for_the_weather(self):
        at(AmbientInfo({'enabled': True, 'temperature_seconds': 0}, lambda: self.fail('asked')), 0)

    def test_nothing_to_show(self):
        for nothing in (info(clock_seconds=0, temperature_seconds=0), AmbientInfo(), info(when='idle')):
            self.assertIsNone(at(nothing, 0))
            self.assertIs(nothing.draw(GRAY, None), GRAY)
        self.assertIsNotNone(at(info(when='idle'), 0, idle=True))

    def test_drifts_only_when_idle_and_a_corner_is_kept(self):
        self.assertEqual(at(info(), 5, idle=True).place, 'drift')
        self.assertEqual(at(info(), 5).place, 'bottom_right')
        for corner in PLACES:
            self.assertEqual({at(info(place=corner), 5, idle=idle).place for idle in (True, False)}, {corner})

    def test_clock_formats(self):
        midnight = time.mktime((2026, 1, 2, 0, 5, 0, 0, 0, -1))
        self.assertEqual(at(info(), 0, wall=midnight).lines, ('12', '05'))
        self.assertEqual(at(info(size='small', clock_hours=24), 0, wall=midnight).lines, ('00:05',))

    def test_weather_effects(self):
        for forecast, effect in ((SUNNY, 'sun'), (Forecast(50, 'clear', False), 'moon'), (Forecast(50, 'fog'), 'none'),
                                 (Forecast(50, 'storm'), 'rain'), (Forecast(20, 'snow'), 'snow')):
            for size in SIZES:
                shown = info(forecast, clock_seconds=0, size=size, fade_seconds=0)
                moment = at(shown, 0)
                self.assertEqual(moment.weather, effect)
                self.assertIsNotNone(changed(shown.draw(GRAY, moment, now=0)))
        self.assertEqual(at(info(clock_seconds=0, weather_effects=False), 0).weather, 'none')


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
        self.app._configure_locked({**self.app._cfg, 'ambient': {'enabled': True, 'fade_seconds': 0, **section}})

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

    def step(self, now):
        with patch.object(ambient.time, 'monotonic', lambda: now), patch.object(ambient.time, 'time', lambda: NOON + now):
            return self.app._ambient_step_locked()

    def test_a_still_picture_is_sent_again_only_for_a_new_minute(self):
        with patch.object(ambient.time, 'monotonic', lambda: 0.0), patch.object(ambient.time, 'time', lambda: NOON):
            self.display.show_image(GRAY)
        self.assertEqual([self.step(now) for now in range(0, 60)], [1.0] * 60)
        self.assertEqual(len(self.sent), 1)
        self.step(60)
        self.assertEqual(len(self.sent), 2)
        self.app._cfg['overlays']['progress_bar_height'] = 3
        self.app._last_state = {'status': 'play'}  # the progress bar needs space
        self.step(61)
        self.assertEqual(len(self.sent), 3)
        self.assertEqual(self.display._current_image.tobytes(), GRAY.tobytes())  # nothing piles up

    def test_a_drifting_clock_keeps_moving(self):
        with patch.object(ambient.time, 'monotonic', lambda: 0.0):
            self.display.show_screensaver_frame(GRAY)
        self.assertEqual(self.step(1), 0.25)
        self.assertEqual(len(self.sent), 2)

    def test_unrelated_settings_leave_the_clock_alone(self):
        before = self.app._ambient
        self.app._configure_locked({**self.app._cfg, 'display': {'brightness': 5}})
        self.assertIs(self.app._ambient, before)
        self.app._ambient_weather = object()
        self.app._configure_locked({**self.app._cfg, 'weather': {'latitude': 1}})
        self.assertIsNone(self.app._ambient_weather)
        self.display.show_image(GRAY)
        self.set(style='outline')
        self.assertIsNot(self.app._ambient, before)
        self.app._ambient_step_locked()
        self.assertEqual(len(self.sent), 2)  # the new style shows at once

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
        for _ in range(3):
            self.app._ambient_step_locked()
        self.assertEqual(len(self.sent), 3)  # once more, to take the clock away
        self.assertIsNone(changed(self.sent[-1], GRAY.point(self.display._gamma_lut)))

    def test_sample_weather_is_never_shown(self):
        self.app._cfg['weather'] = {'source': 'mock'}
        self.assertIsNone(self.app._ambient_forecast())

    def test_live_weather_must_be_recent(self):
        service = MagicMock()
        service.recent.return_value = types.SimpleNamespace(temperature=41, condition='rain', is_day=False)
        self.app._cfg['weather'] = {'source': 'open_meteo'}
        self.app._ambient_weather = types.SimpleNamespace(service=service)
        self.assertEqual(self.app._ambient_forecast(), Forecast(41, 'rain', False))
        service.recent.return_value = None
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
