"""Hardware-free radio display regression checks. Run with Python 3.11+.

Covers how the real daemon handles Volumio states pushed by the rtlsdr-radio plugin
(service "rtlsdr_radio"). The display, timers, network and Volumio client are faked, so this
validates state handling and what is sent to the renderer, NOT LED panel timing, a real
Volumio push, or over-the-air reception.
"""
import importlib.util
import logging
import pathlib
import sys
import tomllib
import types
import unittest
from io import BytesIO
from unittest.mock import MagicMock, patch

# Import Pillow (and its PNG plugin) before the sys.modules patch below: patch.dict drops modules
# first imported inside it, which would leave the daemon with a Pillow copy that has no plugins.
import PIL.Image  # noqa: E402,F401
import PIL.PngImagePlugin  # noqa: E402,F401

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def load_toml(path):
    with open(path, 'rb') as stream:
        return tomllib.load(stream)


spec = importlib.util.spec_from_file_location('radio_daemon', ROOT / 'vinyltron.py')
daemon = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, {
    'display': types.SimpleNamespace(Display=MagicMock()),
    'volumio_client': types.SimpleNamespace(VolumioClient=MagicMock()),
    'toml': types.SimpleNamespace(load=load_toml),
}):
    spec.loader.exec_module(daemon)
logging.getLogger('vinyltron').disabled = True

SVG = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10"/></svg>'


def fm_state(**over):
    state = {
        'status': 'play', 'service': 'rtlsdr_radio', 'uri': 'rtlsdr://fm/90.5',
        'title': 'KUT', 'artist': 'Some Artist', 'album': 'Rock',
        'albumart': 'http://volumio.local:3000/albumart?a=1',
        'trackType': 'FM ●●●◦◦', 'samplerate': '48 KHz',
        'bitdepth': '16 bit', 'channels': 2, 'isStreaming': True,
    }
    state.update(over)
    return state


def png_bytes():
    out = BytesIO()
    daemon.Image.new('RGB', (64, 64), (10, 20, 30)).save(out, 'PNG')
    return out.getvalue()


class RadioDisplayTests(unittest.TestCase):
    def setUp(self):
        for target, attr in ((daemon.signal, 'signal'),):
            p = patch.object(target, attr)
            p.start()
            self.addCleanup(p.stop)
        timers = patch.object(daemon.threading, 'Timer')
        timers.start().side_effect = lambda *a, **k: MagicMock()
        self.addCleanup(timers.stop)
        self.app = daemon.Vinyltron(str(ROOT / 'config.toml'))
        self.app._cfg['fallback']['mode'] = 'single'
        self.app._cfg['overlays']['format_badge'] = True
        self.app._cfg['overlays']['progress_bar_height'] = 3
        self.app._idle_ready_to_start = lambda: True
        self.app._display = MagicMock()
        self.app._display_on = True
        self.fetched = []
        self.fetch_result = daemon.Image.new('RGB', (64, 64))
        def fake_fetch(url):
            self.fetched.append(url)
            return self.fetch_result
        self.app._fetch_albumart = fake_fetch
        # run artwork workers inline so ordering is deterministic
        worker = patch.object(daemon.threading, 'Thread')
        worker.start().side_effect = lambda **kw: types.SimpleNamespace(start=lambda: kw['target'](*kw['args']))
        self.addCleanup(worker.stop)

    # --- badge --------------------------------------------------------------------------
    def label(self, state):
        return self.app._format_label(state, self.app._format_category(state))

    def test_badge_labels(self):
        self.assertEqual(self.label(fm_state()), 'FM')
        self.assertEqual(self.label(fm_state(uri='rtlsdr://dab/12C/x')), 'DAB')
        self.assertEqual(self.label(fm_state(uri='rtlsdr://hd/90500000/1',
                                             radio={'mode': 'hd', 'program_label': 'HD2'})), 'HD2')
        self.assertEqual(self.label(fm_state(uri='rtlsdr://hd/90500000/0', radio={'mode': 'hd'})), 'HD')

    def test_stereo_only_when_the_state_says_so(self):
        # today's plugin sends channels=2 for mono FM too: that proves nothing
        self.assertEqual(self.label(fm_state(channels=2)), 'FM')
        self.assertEqual(self.label(fm_state(radio={'mode': 'fm', 'stereo': True})), 'FM ST')
        self.assertEqual(self.label(fm_state(radio={'mode': 'fm', 'stereo': False})), 'FM')

    def test_badge_is_read_from_track_type_because_volumio_drops_a_radio_object(self):
        # Volumio rebuilds its state from a fixed field list: only trackType carries this
        self.assertEqual(self.label(fm_state(trackType='FM ST ●●●●◦')), 'FM ST')
        self.assertEqual(self.label(fm_state(trackType='FM MONO ●●◦◦◦')), 'FM')
        self.assertEqual(self.label(fm_state(trackType='FM ●●●◦◦')), 'FM')
        self.assertEqual(self.label(fm_state(uri='rtlsdr://hd/90500000/1', trackType='HD2 ●●●●◦')), 'HD2')
        self.assertEqual(self.label(fm_state(uri='rtlsdr://hd/90500000/0', trackType='HD1 ●●◦◦◦')), 'HD1')
        self.assertEqual(self.label(fm_state(uri='rtlsdr://hd/90500000/0', trackType='HD ●●◦◦◦')), 'HD')
        # a station merely called "FM ST..." in the title is not stereo
        self.assertEqual(self.label(fm_state(title='FM ST Radio')), 'FM')
        # an explicit radio object still wins when one is present
        self.assertEqual(self.label(fm_state(trackType='FM ST ●●●●◦', radio={'mode': 'fm', 'stereo': False})), 'FM')

    def test_radio_is_never_labelled_as_a_file_format(self):
        for state in (fm_state(), fm_state(trackType='flac', bitdepth=24, samplerate='96 kHz'),
                      fm_state(uri='rtlsdr://hd/1/0', radio={'mode': 'hd'})):
            self.assertEqual(self.app._format_category(state), 'radio')
            self.assertNotIn('LOSSLESS', self.label(state).upper())
            self.assertNotIn('MP3', self.label(state).upper())

    def test_non_radio_badges_unchanged(self):
        flac = {'service': 'mpd', 'trackType': 'flac', 'bitdepth': '24 bit', 'samplerate': '96 kHz'}
        self.assertEqual(self.app._format_category(flac), 'lossless')
        self.assertIsNone(self.app._radio_info({'service': 'mpd', 'uri': 'rtlsdr://fm/90.5'}))
        self.assertEqual(self.app._format_category({'service': 'webradio', 'trackType': 'webradio'}), 'mp3')

    # --- art lifecycle --------------------------------------------------------------------
    def test_radio_art_is_shown(self):
        self.app._on_state(fm_state())
        self.assertEqual(self.fetched, ['http://volumio.local:3000/albumart?a=1'])
        self.app._display.show_image.assert_called_once()

    def test_missing_art_clears_previous_song_art(self):
        self.app._on_state(fm_state())
        self.assertFalse(self.app._fallback_visible)
        self.app._display.reset_mock()
        self.app._on_state(fm_state(albumart='', title='KUT', artist='Next Song'))
        self.assertIsNone(self.app._current_track_key)
        self.assertIsNone(self.app._current_albumart)
        self.assertTrue(self.app._fallback_visible)
        self.app._display.show_fallback.assert_called()

    def test_art_returns_after_a_gap(self):
        self.app._on_state(fm_state())
        self.app._on_state(fm_state(albumart=''))
        self.app._display.reset_mock()
        self.app._on_state(fm_state(albumart='http://volumio.local:3000/albumart?a=2'))
        self.app._display.show_image.assert_called_once()
        self.assertFalse(self.app._fallback_visible)

    def test_art_change_shows_even_though_album_field_is_constant(self):
        # FM puts the programme type in "album"; it does not change per song
        self.app._on_state(fm_state(albumart='http://h/a.png'))
        self.app._display.reset_mock()
        self.app._on_state(fm_state(albumart='http://h/b.png'))   # only the picture changes
        self.assertEqual(self.fetched[-1], 'http://h/b.png')
        self.app._display.show_image.assert_called_once()

    def test_same_station_new_generation_is_a_new_tune(self):
        a = fm_state(radio={'mode': 'fm', 'generation': 7})
        b = fm_state(radio={'mode': 'fm', 'generation': 8})
        self.assertNotEqual(self.app._track_key(a, a['albumart']), self.app._track_key(b, b['albumart']))
        self.assertEqual(self.app._track_key(a, a['albumart']), self.app._track_key(dict(a), a['albumart']))

    def test_stale_fetch_for_old_station_is_discarded(self):
        pending = []
        with patch.object(daemon.threading, 'Thread') as worker:
            worker.side_effect = lambda **kw: types.SimpleNamespace(start=lambda: pending.append(kw))
            self.app._on_state(fm_state(uri='rtlsdr://fm/90.5', albumart='http://h/a.png'))
            self.app._on_state(fm_state(uri='rtlsdr://fm/101.1', title='Other', albumart='http://h/b.png'))
        self.assertEqual(len(pending), 2)
        self.app._display.reset_mock()
        pending[1]['target'](*pending[1]['args'])   # the newer one finishes first
        pending[0]['target'](*pending[0]['args'])   # the older one finishes late
        self.app._display.show_image.assert_called_once()
        self.assertIn('101.1', self.app._current_track_key)

    def test_artwork_in_flight_never_lights_a_panel_that_was_cleared(self):
        for name in ('_running', '_display_on'):
            for image in (self.fetch_result, None):
                with self.subTest(off=name, image=bool(image)):
                    self.app._clear_current_track_state()
                    self.app._running = self.app._display_on = True
                    pending = []
                    with patch.object(daemon.threading, 'Thread') as worker:
                        worker.side_effect = lambda **kw: types.SimpleNamespace(start=lambda: pending.append(kw))
                        self.app._on_state(fm_state())
                    self.app._display.reset_mock()
                    self.fetch_result = image
                    lock = MagicMock()  # the panel goes off while the worker waits for the lock
                    lock.__enter__.side_effect = lambda *_: setattr(self.app, name, False)
                    with patch.object(self.app, '_overlay_lock', lock):
                        pending[0]['target'](*pending[0]['args'])
                    self.assertEqual(self.app._display.method_calls, [])

    def test_artwork_overtaken_while_waiting_for_the_lock_is_not_drawn(self):
        pending = []
        with patch.object(daemon.threading, 'Thread') as worker:
            worker.side_effect = lambda **kw: types.SimpleNamespace(start=lambda: pending.append(kw))
            self.app._on_state(fm_state())
        self.app._display.reset_mock()
        lock = MagicMock()
        lock.__enter__.side_effect = lambda *_: setattr(self.app, '_state_seq', self.app._state_seq + 1)
        with patch.object(self.app, '_overlay_lock', lock):
            pending[0]['target'](*pending[0]['args'])
        self.app._display.show_image.assert_not_called()

    def test_progress_is_not_drawn_on_a_panel_that_was_switched_off(self):
        lock = MagicMock()
        lock.__enter__.side_effect = lambda *_: setattr(self.app, '_display_on', False)
        self.app._display.reset_mock()
        with patch.object(self.app, '_overlay_lock', lock):
            self.app._sync_progress_from_state({'status': 'play', 'service': 'mpd', 'duration': 200, 'seek': 1000})
        self.assertEqual(self.app._display.method_calls, [])
        self.assertIsNone(self.app._progress_timer)

    def test_a_badge_worked_out_during_shutdown_is_not_drawn(self):
        def slow_label(*_):
            self.app._running = False
            return 'FM'
        with patch.object(self.app, '_format_label', slow_label):
            self.app._on_state(fm_state())
        self.app._display.show_image.assert_called_once()
        self.app._display.show_text.assert_not_called()

    def test_svg_artwork_falls_back_instead_of_showing_garbage(self):
        del self.app._fetch_albumart    # use the real fetcher with a fake network
        response = MagicMock(content=SVG)
        with patch.object(daemon.requests, 'get', return_value=response):
            self.assertIsNone(self.app._fetch_albumart('http://h/logo.svg'))
            self.app._on_state(fm_state(albumart='http://h/logo.svg'))
        self.app._display.show_image.assert_not_called()
        self.assertTrue(self.app._fallback_visible)

    def test_running_station_text_does_not_redraw(self):
        del self.app._fetch_albumart
        with patch.object(daemon.requests, 'get', return_value=MagicMock(content=SVG)) as get:
            self.app._on_state(fm_state(albumart='http://h/fm.svg', title='Heaven'))
            self.app._display.reset_mock()
            for word in ('or Las', 'Vegas', 'Cocteau', 'Twins', 'Heaven'):
                self.app._on_state(fm_state(albumart='http://h/fm.svg', title=word, artist=word, album=word))
        self.assertEqual(get.call_count, 1)
        self.assertEqual(self.drawn(), [])
        self.assertTrue(self.app._fallback_visible)

    def test_running_station_text_leaves_the_picture_up(self):
        self.app._on_state(fm_state(title='Heaven'))
        self.app._display.reset_mock()
        self.app._on_state(fm_state(title='or Las'))
        self.assertEqual(len(self.fetched), 1)
        self.assertEqual(self.drawn(), [])

    def drawn(self):
        # clear_progress draws nothing where there is no progress bar (tested below)
        return [c for c in self.app._display.method_calls if c[0] != 'clear_progress']

    def test_clearing_a_progress_bar_that_is_not_there_draws_nothing(self):
        spec = importlib.util.spec_from_file_location('radio_display', ROOT / 'display.py')
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'rgbmatrix': MagicMock()}):
            spec.loader.exec_module(module)
        display = object.__new__(module.Display)
        display._render = MagicMock()
        display._progress_overlay = None
        display.clear_progress()
        display._render.assert_not_called()
        display._progress_overlay = object()
        display.clear_progress()
        display._render.assert_called_once()

    def test_the_plugins_generic_drawing_gives_the_idle_setting_without_a_fetch(self):
        base = 'http://volumio.local:3000/albumart?sourceicon=music_service/rtlsdr_radio/'
        self.app._on_state(fm_state())                       # a picture is up
        self.app._display.reset_mock()
        self.app._on_state(fm_state(albumart=base + 'assets/fm.svg&v=abc', title='Next'))
        self.assertEqual(len(self.fetched), 1)
        self.assertTrue(self.app._fallback_visible)
        self.app._display.show_fallback.assert_called_once()
        self.app._display.reset_mock()
        self.app._on_state(fm_state(albumart=base + 'assets/fm.svg&v=abc', title='Again'))
        self.assertEqual(self.drawn(), [])
        self.app._on_state(fm_state(albumart=base + 'logos/fm-9270.png'))   # a station logo is shown
        self.assertEqual(self.fetched[-1], base + 'logos/fm-9270.png')

    def test_looked_up_artwork_that_names_the_drawing_as_its_fallback_is_shown(self):
        art = ('http://volumio.local:3000/albumart?web=AC%2FDC/The%20Very%20Best/extralarge'
               '&sourceicon=music_service/rtlsdr_radio/assets/fm.svg&v=abc')
        self.app._on_state(fm_state(albumart=art))
        self.assertEqual(self.fetched, [art])
        self.app._display.show_image.assert_called_once()

    def test_mixed_rotation_is_not_restarted_by_further_radio_states(self):
        self.app._cfg['fallback']['mode'] = 'mixed'
        self.app._cfg['rotation'] = {'photos': True, 'slot_seconds': 30, 'order': 'shuffle'}
        art = 'http://v/albumart?sourceicon=music_service/rtlsdr_radio/assets/fm.svg'
        with patch.object(self.app, '_start_mixed_slot_locked', wraps=self.app._start_mixed_slot_locked) as slot:
            for word in ('Heaven', 'or Las', 'Vegas'):
                self.app._on_state(fm_state(albumart=art, title=word))
        self.assertEqual(slot.call_count, 1)
        self.assertEqual(self.fetched, [])

    def test_png_artwork_still_decodes(self):
        del self.app._fetch_albumart
        with patch.object(daemon.requests, 'get', return_value=MagicMock(content=png_bytes())):
            self.assertEqual(self.app._fetch_albumart('http://h/a.png').size, (64, 64))

    # --- progress -------------------------------------------------------------------------
    def test_no_live_progress_for_radio_even_with_a_duration(self):
        self.app._draw_progress_locked = MagicMock()
        self.app._sync_progress_from_state(fm_state(duration=200, seek=5000))
        self.app._draw_progress_locked.assert_not_called()
        self.assertEqual(self.app._progress_duration_ms, 0)

    def test_progress_clears_when_switching_from_a_file_to_radio(self):
        file_state = {'status': 'play', 'service': 'mpd', 'uri': 'x.flac', 'duration': 200, 'seek': 1000,
                      'albumart': 'http://h/f.png', 'title': 'T', 'artist': 'A', 'album': 'B'}
        self.app._on_state(file_state)
        self.assertGreater(self.app._progress_duration_ms, 0)
        self.app._on_state(fm_state())           # radio plugin omits duration entirely
        self.assertEqual(self.app._progress_duration_ms, 0)
        self.assertIsNone(self.app._progress_timer)

    def test_file_playback_progress_still_works(self):
        self.app._on_state({'status': 'play', 'service': 'mpd', 'uri': 'x.flac', 'duration': 200, 'seek': 1000,
                            'albumart': 'http://h/f.png', 'title': 'T', 'artist': 'A', 'album': 'B'})
        self.assertEqual(self.app._progress_duration_ms, 200000)

    # --- source changes -------------------------------------------------------------------
    def test_stop_after_radio_returns_to_fallback(self):
        self.app._on_state(fm_state())
        self.app._on_state({'status': 'stop', 'service': 'rtlsdr_radio'})
        # the fallback is deliberately delayed after a stop, as for any source
        self.assertIsNotNone(self.app._fallback_timer)
        self.assertFalse(self.app._fallback_visible)
        self.app._show_fallback_from_timer(self.app._fallback_timer_id, 'stop')
        self.assertTrue(self.app._fallback_visible)


if __name__ == '__main__':
    unittest.main(verbosity=2)
