"""Hardware-free checks of the scrolling track info. Run with Python 3.11+.

The daemon's display, timers and Volumio client are faked, so this says nothing about how the
motion looks on the panel.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('radio_tests', ROOT / 'tools/test-radio-display.py')
radio = importlib.util.module_from_spec(spec)
spec.loader.exec_module(radio)  # loads the daemon with its hardware faked
import scroller  # noqa: E402


def web_state(**over):
    state = {'status': 'play', 'service': 'webradio', 'trackType': 'webradio', 'uri': 'https://x/a.aac',
             'title': 'John Ireland - A Downland Suite', 'artist': 'KDFCFM', 'album': None,
             'albumart': '/albumart?web=KDFCFM'}
    state.update(over)
    return state


class TextTests(unittest.TestCase):
    def test_blanks_and_repeats_are_left_out(self):
        self.assertEqual(scroller.compose(web_state()), 'John Ireland - A Downland Suite / KDFCFM')
        self.assertEqual(scroller.compose({'title': 'A', 'artist': 'a', 'album': 'undefined'}), 'A')
        self.assertEqual(scroller.compose({}), '')

    def test_radio_filler_is_left_out(self):
        hd = {'service': 'rtlsdr_radio', 'title': 'KQED', 'artist': 'HD1 88.5 MHz', 'album': 'HD Radio'}
        self.assertEqual(scroller.compose(hd), 'KQED / HD1 88.5 MHz')
        self.assertEqual(scroller.compose(dict(hd, album='Song')), 'KQED / HD1 88.5 MHz / Song')

    def test_accents_become_plain_letters(self):
        self.assertEqual(scroller.plain_text('Dvořák – Björk’s Ø'), "Dvorak - Bjork's O")

    def test_capitals_only_font(self):
        self.assertEqual(scroller.fit_to_font("Ab's", set(' ABS')), 'ABS')
        self.assertEqual(scroller.fit_to_font('Ab', set(' Aab')), 'Ab')


class PassTests(unittest.TestCase):
    def step(self, s, now, text='ab', identity='u', pause=20, may_start=True):
        return s.step(now, identity, text, lambda t: 2 * len(t), 8, 20, pause, may_start)[0]

    def run_pass(self, s, now=0.0, **kw):
        frames = []
        while True:
            frame = self.step(s, now, **kw)
            if frame is None:
                return frames
            frames.append(frame)

    def test_crosses_the_panel_then_rests(self):
        s = scroller.Scroller()
        frames = self.run_pass(s)
        self.assertEqual((frames[0], frames[-1]), (('ab', 7), ('ab', -3)))
        self.assertIsNone(self.step(s, 19.9))
        self.assertEqual(self.step(s, 20.0), ('ab', 7))

    def test_new_track_starts_at_once(self):
        s = scroller.Scroller()
        self.step(s, 0)
        self.assertEqual(self.step(s, 0.1, text='cd', identity='v'), ('cd', 7))

    def test_changed_radio_text_waits_for_the_pass(self):
        s = scroller.Scroller()
        self.step(s, 0)
        self.assertEqual(self.step(s, 0.1, text='cd'), ('ab', 6))
        self.run_pass(s, 1.0, text='cd')
        self.assertIsNone(self.step(s, 2.0, text='cd'))
        self.assertEqual(self.step(s, 3.1, text='cd'), ('cd', 7))

    def test_a_pass_under_way_finishes_when_no_new_one_may_start(self):
        s = scroller.Scroller()
        self.step(s, 0)
        self.assertEqual(len(self.run_pass(s, may_start=False)), 10)
        self.assertIsNone(self.step(s, 100, may_start=False))


class DaemonTests(unittest.TestCase):
    def setUp(self):
        radio.RadioDisplayTests.setUp(self)
        self.app._cfg['overlays'].update(scroll_info='webradio', scroll_after_art=False)
        self.app._display.font_glyphs = {c: None for c in map(chr, range(32, 127))}
        self.app._display.text_width = lambda text: 5 * len(text)
        self.app._last_state = web_state()
        self.app._current_albumart = 'art'
        self.app._fallback_visible = False

    def step(self, now=0.0):
        self.app._display.reset_mock()
        self.app._scroll_step_locked(now)
        return self.app._display.show_scroll.called

    def test_only_the_chosen_sources(self):
        self.assertTrue(self.step())
        self.app._last_state = web_state(service='mpd', trackType='flac')
        self.assertFalse(self.step())
        self.app._last_state = radio.fm_state()
        self.assertFalse(self.step())
        self.app._cfg['overlays']['scroll_info'] = 'radio'
        self.assertTrue(self.step())
        self.app._last_state = web_state()
        self.assertTrue(self.step(1.0))
        self.app._last_state = web_state(service='mpd', trackType='flac')
        self.assertFalse(self.step(2.0))
        self.app._cfg['overlays']['scroll_info'] = 'all'
        self.assertTrue(self.step(3.0))
        self.app._cfg['overlays']['scroll_info'] = 'off'
        self.assertFalse(self.step())

    def test_pause_stop_and_display_off_take_it_away(self):
        for change in ({'status': 'pause'}, {'status': 'stop'}, None):
            self.app._last_state, self.app._display_on = web_state(), True
            self.assertTrue(self.step())
            if change:
                self.app._last_state = web_state(**change)
            else:
                self.app._display_on = False
            self.assertFalse(self.step())
            self.app._display.clear_scroll.assert_called_once()

    def test_after_the_artwork_only_when_chosen(self):
        self.app._fallback_visible = True
        self.assertFalse(self.step())
        self.app._cfg['overlays']['scroll_after_art'] = True
        self.assertTrue(self.step())

    def test_settings_reach_the_display(self):
        self.app._cfg['overlays'].update(scroll_offset=99, scroll_color=[1, 2, 3])
        self.step()
        self.assertEqual(self.app._display.show_scroll.call_args.args[2:], (56, (1, 2, 3)))


if __name__ == '__main__':
    unittest.main()
