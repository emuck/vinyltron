"""City tour, photo books, picking, dots and text. All data is made up."""
import json
import math
import pathlib
import random
import shutil
import sys
import tempfile
import unittest
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageChops, ImageStat  # noqa: E402

import globe  # noqa: E402
import places  # noqa: E402
import screensavers  # noqa: E402
from screensavers import Globe  # noqa: E402

FIXTURE = ROOT / 'tools' / 'fixtures' / 'places-sample'


def sample():
    return places.load_places(FIXTURE)


class DataTests(unittest.TestCase):
    def test_fixture_loads_with_its_photos(self):
        loaded = sample()
        self.assertEqual(len(loaded), 10)
        for place in loaded:
            for name in place.photos:
                self.assertTrue((FIXTURE / 'photos' / name).is_file())

    def book(self, folder, text):
        pathlib.Path(folder, 'places.json').write_text(text, encoding='utf-8')
        return places.load_places(folder)

    def test_only_coordinates_are_required(self):
        with tempfile.TemporaryDirectory() as folder:
            # A byte order mark, as some Windows editors add.
            (place,) = self.book(folder, '\ufeff{"places": [{"lat": 34.97, "lng": 135.77}]}')
            self.assertEqual((place.name, place.visits, place.first, place.photos), ('', 1, '', ()))

    def test_places_alike_in_spot_but_not_album_or_entry_get_their_own_ids(self):
        with tempfile.TemporaryDirectory() as folder:
            same = {'lat': 48.85, 'lng': 2.35, 'city': 'Paris'}
            loaded = self.book(folder, json.dumps({'places': [
                dict(same, album='A'), dict(same, album='B'), dict(same, album='B')]}))
            self.assertEqual(len({p.id for p in loaded}), 3)

    def test_album_names_are_spelled_one_way_by_editor_and_globe(self):
        with tempfile.TemporaryDirectory() as folder:
            book = {'show': ' Summer   Trips ', 'places': [
                {'lat': 1, 'lng': 2, 'album': 'Summer  Trips'}, {'lat': 3, 'lng': 4, 'album': 'Other'}]}
            self.assertEqual([p.album for p in self.book(folder, json.dumps(book))], ['Summer Trips'])
            self.assertEqual(places.album_name('  '), places.DEFAULT_ALBUM)

    def test_an_absurd_number_skips_that_place_only(self):
        with tempfile.TemporaryDirectory() as folder:
            loaded = self.book(folder, '{"places": [{"lat": 1, "lng": 2, "visits": 1e400}, {"lat": 3, "lng": 4}]}')
            self.assertEqual([p.lat for p in loaded], [3.0])

    def test_a_photo_that_is_a_link_is_left_out(self):
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as elsewhere:
            photos = pathlib.Path(folder, 'photos')
            photos.mkdir()
            Image.new('RGB', (8, 8)).save(photos / 'real.png')
            Image.new('RGB', (8, 8)).save(pathlib.Path(elsewhere, 'secret.png'))
            (photos / 'link.png').symlink_to(pathlib.Path(elsewhere, 'secret.png'))
            (place,) = self.book(folder, '{"places": [{"lat": 1, "lng": 2, "photos": ["real.png", "link.png"]}]}')
            self.assertEqual(place.photos, ('real.png',))

    def test_dates_set_the_first_visit_and_the_days(self):
        with tempfile.TemporaryDirectory() as folder:
            (place,) = self.book(folder, json.dumps({'places': [
                {'lat': 1, 'lng': 2, 'date': '2025-04-02', 'dates': ['2021-12-31', '2025-04']}]}))
            self.assertEqual((place.first, place.days, place.visits), ('2021-12-31', ('12-31', '04-02'), 3))

    def test_bad_entries_missing_and_unsafe_photos_are_left_out(self):
        with tempfile.TemporaryDirectory() as folder:
            (pathlib.Path(folder) / 'photos').mkdir()
            Image.new('RGB', (8, 8)).save(pathlib.Path(folder, 'photos', 'a.png'))
            good = {'lat': 1, 'lng': 2, 'photos': ['../places.json', '.hidden', 'gone.jpg', 'a.png']}
            with self.assertLogs('vinyltron', 'WARNING'):
                (place,) = self.book(folder, json.dumps(
                    {'places': [good, {'name': 'x'}, {'lat': 99, 'lng': 0}, 7]}))
            self.assertEqual(place.photos, ('a.png',))

    def test_a_broken_file_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            for text in ('{"places": [', '[]', '{"places": []}'):
                with self.assertRaises(ValueError):
                    self.book(folder, text)

    def test_phone_photos_are_turned_upright_and_cropped(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Image.new('RGB', (1600, 800), (200, 0, 0))
            source.paste((0, 0, 200), (400, 0, 1200, 800))  # the central square
            exif = Image.Exif()
            exif[274] = 6  # rotate when shown
            path = str(pathlib.Path(folder, 'phone.jpg'))
            source.save(path, quality=95, exif=exif)
            image = places.load_photo(path, 64, 64)
            self.assertEqual((image.size, image.mode), ((64, 64), 'RGB'))
            for corner in ((2, 2), (61, 61)):
                red, _, blue = image.getpixel(corner)
                self.assertTrue(blue > 150 and red < 60, image.getpixel(corner))

    def test_native_country_names_are_english_and_findable(self):
        countries = globe.decode_countries((ROOT / 'assets/globe/countries.bin').read_bytes())
        picker = places.Picker(sample(), 'even', random.Random(1), countries, prefer_photos=False)
        by_id = {v.id: v for v in sample()}
        seen = {}
        for _ in range(200):
            target = picker([])
            seen[by_id[target[0]].country] = target[3]
        self.assertEqual((seen['Deutschland'], seen['日本'], seen['Scotland']), ('DEU', 'JPN', 'GBR'))
        kyoto = next(v for v in sample() if v.city == 'Kyoto')
        self.assertEqual(places.describe(kyoto)[0][0], 'Kyoto, Japan')


class CityTests(unittest.TestCase):
    def test_every_city_has_a_label_the_panel_can_show(self):
        cities = places.load_cities(ROOT / 'assets' / 'globe' / 'cities.json')
        self.assertGreater(len(cities), 300)
        self.assertEqual(len({c.id for c in cities}), len(cities))
        glyphs = places._load_bdf_font(places.FONT_PATH, 'spleen').glyphs
        for city in cities:
            label = places.describe(city)[0][0]
            self.assertTrue(label, city)
            self.assertTrue(all(ch in glyphs for ch in places.plain_text(label)), label)
        labels = {places.describe(c)[0][0] for c in cities}
        self.assertTrue({'Denver, CO', 'London, UK', 'Tokyo, Japan'} <= labels)

    def test_without_a_book_the_cities_are_toured_by_name(self):
        engine = Globe(64, 64, seed='s', data_dir='/nonexistent')
        self.assertIsNone(engine.dots)
        target = engine.director.pick()
        strip, photos = engine._visit_for(target[0])
        self.assertGreater(strip.width, 0)
        self.assertEqual(photos, [])

    def test_one_named_city(self):
        engine = Globe(64, 64, seed='s', target='Suva')
        strip, _ = engine._visit_for(engine.director.pick()[0])
        self.assertIsNotNone(strip)


class StateTests(unittest.TestCase):
    def setUp(self):
        self.saved = screensavers._globe_state
        self.addCleanup(setattr, screensavers, '_globe_state', self.saved)

    def engine_for(self, folder, show):
        entries = [{'lat': 10, 'lng': 10, 'album': 'A'}, {'lat': -20, 'lng': 30, 'album': 'B'}]
        pathlib.Path(folder, 'places.json').write_text(json.dumps({'show': show, 'places': entries}))
        return Globe(64, 64, data_dir=str(folder), persist=True)

    def test_a_visit_in_another_album_is_not_carried_on(self):
        with tempfile.TemporaryDirectory() as folder:
            engine = self.engine_for(folder, 'B')
            other = next(p for p in places.load_places(folder) if p.album == 'B')
            elsewhere = ('not-in-the-book', 10.0, 10.0, '')
            state = dict(engine.director.snapshot(), target=elsewhere)
            screensavers._globe_state = state
            self.assertNotEqual(self.engine_for(folder, 'B').director.target, elsewhere)
            state = dict(engine.director.snapshot(), target=(other.id, other.lat, other.lng, ''))
            screensavers._globe_state = state
            self.assertEqual(self.engine_for(folder, 'B').director.target[0], other.id)

    def test_damaged_geometry_means_no_layers_not_a_crash(self):
        with tempfile.TemporaryDirectory() as folder:
            shutil.copytree(ROOT / 'assets' / 'globe', folder, dirs_exist_ok=True)
            data = pathlib.Path(folder, 'coast_50.bin')  # a tiled layer: its tile table is cut off
            data.write_bytes(data.read_bytes()[:20])
            self.addCleanup(setattr, screensavers, '_globe_data', screensavers._globe_data)
            self.addCleanup(setattr, screensavers, '_GLOBE_ASSETS', screensavers._GLOBE_ASSETS)
            screensavers._globe_data, screensavers._GLOBE_ASSETS = None, folder
            self.assertEqual(screensavers._load_globe_data().layers, {})


class PickTests(unittest.TestCase):
    def test_even_avoids_recent_and_ignores_visit_counts(self):
        # All one country, so every place should come up about equally.
        loaded = [v._replace(country='United States') for v in sample()]
        picker = places.Picker(loaded, 'even', random.Random(3), prefer_photos=False)
        recent, counts = [], {}
        for _ in range(2000):
            chosen = picker(recent)[0]
            self.assertNotIn(chosen, recent[-5:])
            recent = (recent + [chosen])[-5:]
            counts[chosen] = counts.get(chosen, 0) + 1
        self.assertGreater(max(v.visits for v in loaded), 5 * min(v.visits for v in loaded))
        for place in loaded:
            self.assertAlmostEqual(counts[place.id], 2000 / len(loaded), delta=50)

    def test_on_this_day_and_its_fallback(self):
        loaded = sample()
        picker = places.Picker(loaded, 'on_this_day', random.Random(1), today=lambda: date(2030, 4, 1),
                                    prefer_photos=False)
        self.assertEqual({picker([])[0] for _ in range(30)}, {v.id for v in loaded if '04-01' in v.days})
        picker.today = lambda: date(2030, 12, 25)
        self.assertGreater(len({picker([])[0] for _ in range(60)}), 5)

    def test_recent_goes_newest_first(self):
        picker = places.Picker(sample(), 'recent', random.Random(1), prefer_photos=False)
        first = picker([])
        second = picker([first[0]])
        ordered = sorted(sample(), key=lambda v: v.last, reverse=True)
        self.assertEqual([first[0], second[0]], [ordered[0].id, ordered[1].id])

    def test_recent_walks_its_whole_pool(self):
        many = [sample()[0]._replace(id='p%d' % i, last='%d-06-01' % (1990 + i)) for i in range(45)]
        picker = places.Picker(many, 'recent', random.Random(1), prefer_photos=False)
        history, seen = [], []
        for _ in range(90):
            chosen = picker(history)[0]
            seen.append(chosen)
            history = (history + [chosen])[-picker.memory:]
        self.assertEqual(len(set(seen)), places.RECENT_PLACES)
        self.assertEqual(seen[:places.RECENT_PLACES], seen[places.RECENT_PLACES:2 * places.RECENT_PLACES])


class PreferenceTests(unittest.TestCase):
    def place(self, key, country, photos=('c_1.png',), visits=1):
        return sample()[0]._replace(id=key, country=country, photos=photos, visits=visits)

    def test_only_photo_places_unless_there_are_none(self):
        bare = self.place('bare', 'United States', photos=())
        shot = self.place('shot', 'United States')
        picker = places.Picker([bare, shot], 'even', random.Random(1))
        self.assertEqual({picker([])[0] for _ in range(30)}, {'shot'})
        self.assertEqual(places.Picker([bare], 'even', random.Random(1))([])[0], 'bare')

    def test_home_share_and_one_bucket_abroad(self):
        group = [self.place('us%d' % i, 'United States') for i in range(50)]
        group += [self.place('de%d' % i, 'Deutschland', visits=1) for i in range(30)]
        group += [self.place('jp1', '日本'), self.place('jp2', 'Japan'), self.place('it1', 'Italia')]
        picker = places.Picker(group, 'even', random.Random(2), home_country='US')
        counts = {}
        for _ in range(6000):
            key = picker([])[0][:2]
            counts[key] = counts.get(key, 0) + 1
        self.assertAlmostEqual(counts['us'] / 6000, 0.66, delta=0.03)
        # Abroad is one pool: 33 equal venues, so 30 German ones get most of it.
        self.assertAlmostEqual(counts['de'] / 6000, 0.34 * 30 / 33, delta=0.03)
        self.assertAlmostEqual((counts['jp'] + counts['it']) / 6000, 0.34 * 3 / 33, delta=0.01)

    def test_a_small_home_group_still_gets_its_share_while_avoiding_repeats(self):
        # With a repeat history longer than the abroad group, the share used to shrink.
        group = [self.place('us%d' % i, 'United States') for i in range(50)]
        group += [self.place('de%d' % i, 'Deutschland') for i in range(3)]
        picker = places.Picker(group, 'even', random.Random(3), home_country='US')
        recent, abroad, total = [], 0, 6000
        for _ in range(total):
            chosen = picker(recent)[0]
            abroad += chosen.startswith('de')
            recent = (recent + [chosen])[-20:]
        self.assertAlmostEqual(abroad / total, 0.34, delta=0.03)

    def test_band_text_shortens_countries_and_dates_the_first_visit(self):
        place = self.place('a', 'United States', visits=9)._replace(city='Austin', state='TX', first='2019-03-14')
        self.assertEqual([text for text, _ in places.describe(place)],
                         ['Austin, TX', place.name, 'Mar 2019'])
        self.assertEqual(places.describe(place._replace(city=''))[0][0], 'TX')
        self.assertEqual(places.describe(place._replace(state='Everywhere'))[0][0], 'Austin, US')
        british = place._replace(city='Leeds', country='United Kingdom', first='')
        self.assertEqual(places.describe(british)[0][0], 'Leeds, UK')
        self.assertEqual(places.describe(british)[2][0], '')


class DrawingTests(unittest.TestCase):
    COLORS = ((245, 166, 35), (138, 155, 176))

    def test_dot_lands_where_the_place_projects_and_far_side_is_hidden(self):
        place = next(v for v in sample() if v.photos)
        dots = places.DotField([place])
        for radius in (30.0, 3000.0):
            camera = globe.Camera(radius=radius)
            camera.look(place.lat, place.lng)
            image = dots.draw(Image.new('RGB', (64, 64)), camera.matrix(), radius, self.COLORS)
            left, top, right, bottom = image.getbbox()
            self.assertTrue(30 <= left and right <= 34 and 30 <= top and bottom <= 34, image.getbbox())
            camera.look(-place.lat, place.lng + 180)
            self.assertIsNone(dots.draw(Image.new('RGB', (64, 64)), camera.matrix(), radius, self.COLORS).getbbox())

    def test_crowded_dots_add_up_without_overflow(self):
        place = sample()[3]._replace(visits=1)
        busy = sample()[0]
        camera = globe.Camera(radius=3000.0)
        camera.look(place.lat, place.lng)

        def brightness(group):
            image = places.DotField(group).draw(
                Image.new('RGB', (64, 64)), camera.matrix(), 3000.0, self.COLORS)
            return ImageStat.Stat(image.convert('L')).sum[0]

        one = brightness([place, busy])
        self.assertGreater(brightness([place, place, busy]), one)
        brightness([place] * 500)

    def test_text_strip_scrolls_along_the_bottom(self):
        strip = places.TextStrip(places.describe(sample()[0]),
                                      {'place': (255, 255, 255), 'name': (255, 0, 0), 'detail': (0, 255, 0)})
        self.assertGreater(strip.width, 64)
        base = Image.new('RGB', (64, 64), (0, 0, 90))
        shown = strip.draw(base, 1.5, 24)
        self.assertEqual(ImageChops.difference(shown, base).getbbox()[1], 56)
        gone = strip.draw(base, strip.seconds(64, 24) + 1, 24)
        self.assertIsNone(gone.crop((0, 56, 64, 64)).getbbox())


class TidyTests(unittest.TestCase):
    def test_leftovers_from_missing_characters_are_removed(self):
        cases = {', Japan': 'Japan', 'Life ( )': 'Life', 'Cycle Shop ()': 'Cycle Shop',
                 'Noodle Bar|': 'Noodle Bar', 'Austin, TX': 'Austin, TX', 'Bar (Annex)': 'Bar (Annex)'}
        for raw, wanted in cases.items():
            self.assertEqual(places._tidy(raw), wanted)


class EngineTests(unittest.TestCase):
    def visit(self, **options):
        ticks = [0.0]
        engine = Globe(64, 64, seed='s', data_dir=str(FIXTURE), spin_hold_seconds=1,
                       clock=lambda: ticks[0], **options)
        # Always the place with the most photos.
        place = max(engine.places.values(), key=lambda v: len(v.photos))
        engine.director.picker = lambda recent: (place.id, place.lat, place.lng, 'USA')
        frames = []
        for _ in range(1500):
            ticks[0] += 1 / 15
            image = engine.frame()
            frames.append((engine.director.state, image))
            if engine.director.state == 'spin' and any(s == 'zoom_out' for s, _ in frames[-30:]):
                break
        return engine, place, [image for state, image in frames if state == 'hold']

    def shows(self, frames, name):
        with Image.open(FIXTURE / 'photos' / name) as photo:
            photo = photo.convert('RGB')
        return any(ImageChops.difference(f, photo).getbbox() is None for f in frames)

    def test_hold_shows_text_then_every_photo_then_the_map(self):
        engine, place, hold = self.visit()
        self.assertEqual(len(place.photos), 3)
        for name in place.photos:
            self.assertTrue(self.shows(hold, name), name)
        self.assertFalse(self.shows(hold[-1:], place.photos[-1]))
        self.assertGreater(len(hold) / 15, 3 * 4 + 8)

    def test_photos_can_be_turned_off(self):
        _, place, hold = self.visit(show_photos=False)
        self.assertFalse(self.shows(hold, place.photos[0]))


if __name__ == '__main__':
    unittest.main()
