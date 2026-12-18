"""Hardware-free globe checks: projection, limb clipping, culling, file format."""
import math
import pathlib
import random
import sys
import unittest
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import ImageChops  # noqa: E402

import globe  # noqa: E402
import screensavers  # noqa: E402
from screensavers import Globe  # noqa: E402

IDENTITY = (1, 0, 0, 0, 1, 0, 0, 0, 1)


def project(camera, lat, lon):
    """(x, y, depth) of a place on the unit disc."""
    m = camera.matrix()
    v = globe.unit_vector(lat, lon)
    return tuple(sum(m[row * 3 + i] * v[i] for i in range(3)) for row in range(3))


class ProjectionTests(unittest.TestCase):
    def assertVector(self, actual, expected, places=6):
        for a, e in zip(actual, expected):
            self.assertAlmostEqual(a, e, places=places)

    def test_axes(self):
        camera = globe.Camera(tilt_degrees=0)
        self.assertVector(project(camera, 0, 0), (0, 0, 1))
        self.assertVector(project(camera, 0, 90), (1, 0, 0))
        self.assertVector(project(camera, 90, 0), (0, 1, 0))

    def test_camera_longitude_is_centred(self):
        self.assertVector(project(globe.Camera(tilt_degrees=0, lon_degrees=-122), 0, -122), (0, 0, 1))

    def test_tilt_shows_north_pole(self):
        t = math.radians(23.4)
        self.assertVector(project(globe.Camera(tilt_degrees=23.4), 90, 0), (0, math.cos(t), math.sin(t)))

    def test_spin_is_eastward_about_the_tilted_axis(self):
        camera = globe.Camera(tilt_degrees=23.4)
        pole = project(camera, 90, 0)
        for _ in range(900):
            camera.spin(0.1)
        self.assertVector(project(camera, 90, 0), pole)
        self.assertGreater(project(camera, 0, 0)[0], 0.99)  # moved to the right-hand limb


class ClippingTests(unittest.TestCase):
    def runs(self, latlons, back=False):
        points = [globe.unit_vector(*p) for p in latlons]
        return globe.clip_runs(points, IDENTITY, 30.0, 32.0, 32.0, back)

    def assertOnLimb(self, point):
        self.assertAlmostEqual(math.hypot(point[0] - 32, point[1] - 32), 30.0, places=6)

    def test_crossing_ends_on_the_limb(self):
        (run,) = self.runs([(0, 60), (0, 80), (0, 100), (0, 120)])
        self.assertEqual(len(run), 3)
        self.assertOnLimb(run[-1])

    def test_entering_starts_on_the_limb(self):
        (run,) = self.runs([(10, -120), (10, -60)])
        self.assertOnLimb(run[0])

    def test_leaving_and_returning_makes_two_runs(self):
        runs = self.runs([(0, 70), (0, 80), (0, 110), (0, 80), (0, 70)])
        self.assertEqual(len(runs), 2)

    def test_hidden_line_has_no_runs_and_shows_on_the_back(self):
        line = [(0, 170), (0, -170)]
        self.assertEqual(self.runs(line), [])
        self.assertEqual(len(self.runs(line, back=True)), 1)

    def test_antimeridian_segment_stays_short(self):
        points = [globe.unit_vector(0, 179), globe.unit_vector(0, -179)]
        turned = globe.quat_matrix(globe.Camera(tilt_degrees=0, lon_degrees=180).orientation)
        (run,) = globe.clip_runs(points, turned, 30.0, 32.0, 32.0)
        self.assertLess(abs(run[0][0] - run[1][0]), 2.0)


class CullingTests(unittest.TestCase):
    def test_cap_contains_every_point(self):
        latlons = [(10, 20), (30, 25), (-5, 40), (12, 12)]
        xyz, cx, cy, cz, sin_cap, cos_cap = globe.make_polyline(latlons)
        self.assertAlmostEqual(sin_cap ** 2 + cos_cap ** 2, 1, places=3)
        for x, y, z in zip(*[iter(xyz)] * 3):
            self.assertGreaterEqual(x * cx + y * cy + z * cz, cos_cap - 1e-4)

    def test_huge_polyline_is_never_culled(self):
        line = globe.make_polyline([(0, lon) for lon in range(-180, 181, 30)])
        self.assertGreater(line[4], 1.0)

    def test_culled_rendering_matches_unculled(self):
        data = globe.GlobeData.load({'coast': ROOT / 'assets/globe/coast_110.bin'})
        coast = data.layers['coast']
        uncullable = [line[:4] + (2.0, -1.0) for line in coast]
        renderer = globe.Renderer(64, 64)
        for lon in range(0, 360, 45):
            matrix = globe.Camera(lon_degrees=lon).matrix()
            a = renderer.render(matrix, 30, [(coast, 1.0)], back=0.0)
            b = renderer.render(matrix, 30, [(uncullable, 1.0)], back=0.0)
            self.assertIsNone(ImageChops.difference(a, b).getbbox(), lon)


class FileTests(unittest.TestCase):
    def test_round_trip(self):
        lines = [[(0.0, 0.0), (45.5, -122.6), (-90.0, 180.0)], [(51.5, -0.1), (48.9, 2.35)]]
        kind, decoded = globe.decode_layer(globe.encode_layer(lines))
        self.assertEqual(kind, globe.KIND_LINE)
        self.assertEqual([len(line) for line in decoded], [3, 2])
        for line, expected in zip(decoded, lines):
            for (lat, lon), (e_lat, e_lon) in zip(line, expected):
                self.assertAlmostEqual(lat, e_lat, delta=0.003)
                self.assertAlmostEqual(lon, e_lon, delta=0.006)

    def test_rejects_bad_data(self):
        good = globe.encode_layer([[(0, 0), (1, 1)]])
        for bad in (b'', b'XXXX' + good[4:], good[:-2]):
            with self.assertRaises((ValueError, globe.struct.error)):
                globe.decode_layer(bad)

    def test_committed_layers_load(self):
        for name in ('coast_110', 'borders_110'):
            _, lines = globe.decode_layer((ROOT / 'assets/globe' / (name + '.bin')).read_bytes())
            self.assertGreater(len(lines), 50)
            self.assertTrue(all(2 <= len(line) <= 64 for line in lines))


class TileTests(unittest.TestCase):
    def test_polyline_is_listed_in_every_tile_it_touches(self):
        self.assertEqual(globe.tiles_for([(5, 5), (15, 25)]),
                         [(0, 0), (0, 10), (0, 20), (10, 0), (10, 10), (10, 20)])
        self.assertEqual(globe.tiles_for([(90, 180), (89, 179)]), [(80, 170)])

    def test_tiled_round_trip_and_query(self):
        lines = [[(5.0, 5.0), (5.0, 15.0)], [(-18.0, 179.0), (-18.5, 179.9)], [(50.0, 4.0), (51.0, 5.0)]]
        layer = globe.TiledLayer(*globe.split_layer(globe.encode_layer(lines, tiled=True)))
        near = layer.tiles_near(globe.unit_vector(5, 10), math.radians(2))
        self.assertEqual(len(layer.polylines(near)), 1)  # shared by two tiles, drawn once
        across = layer.tiles_near(globe.unit_vector(-18, -179.9), math.radians(2))
        self.assertEqual(len(layer.polylines(across)), 1)  # found over the antimeridian

    def test_countries_round_trip_and_fit(self):
        countries = globe.decode_countries((ROOT / 'assets/globe/countries.bin').read_bytes())
        self.assertEqual(globe.country_radius(countries['USA'][1]), 250.0)
        self.assertEqual(globe.country_radius(countries['BEL'][1]), 600.0)
        for _, lat, lon, iso in globe.DEMO_TARGETS:
            self.assertIn(iso, countries)


class DirectorTests(unittest.TestCase):
    def run_cycle(self, director, dt=1 / 15):
        history = []
        while len(history) < 5000:
            director.update(dt)
            history.append((director.state, director.lat, director.lon, director.radius))
            if director.state == globe.SPIN and any(h[0] == globe.ZOOM_OUT for h in history):
                return history
        self.fail('cycle did not finish')

    def test_every_target_cycles_without_snaps(self):
        for target in globe.DEMO_TARGETS:
            director = globe.Director(-100.0, spin_hold=1, targets=[target])
            history = self.run_cycle(director)
            self.assertEqual(list(dict.fromkeys(h[0] for h in history)),
                             ['spin', 'fly', 'zoom_in', 'hold', 'zoom_out'])
            history += [(director.state, director.lat, director.lon, director.radius)
                        for _ in range(90) if not director.update(1 / 15)]
            for (_, lat0, lon0, r0), (_, lat1, lon1, r1) in zip(history, history[1:]):
                self.assertLess(abs(lat1 - lat0), 6.0, target)
                self.assertLess(abs((lon1 - lon0 + 180) % 360 - 180), 12.0, target)
                self.assertLess(abs(math.log(r1 / r0)), 0.2, target)
            held = [h for h in history if h[0] == 'hold'][-1]
            self.assertAlmostEqual(held[1], target[1], places=6)
            self.assertAlmostEqual(held[2], target[2], places=6)
            self.assertEqual(held[3], 3000.0)

    def test_picks_do_not_repeat_recent_targets(self):
        director = globe.Director(0, rng=random.Random(1))
        names = [director.pick()[0] for _ in range(200)]
        for i in range(len(names) - 10):
            self.assertEqual(len(set(names[i:i + 11])), 11)

    def test_levels_have_hysteresis(self):
        for level, (up, down) in enumerate(zip(globe.LEVEL_UP, globe.LEVEL_DOWN)):
            self.assertLess(down, up)
            self.assertEqual(globe.next_level(level, up - 1), level)
            self.assertEqual(globe.next_level(level, up), level + 1)
            self.assertEqual(globe.next_level(level + 1, down), level + 1)
            self.assertEqual(globe.next_level(level + 1, down - 1), level)
        self.assertEqual(globe.next_level(0, 3000), 2)
        self.assertEqual(globe.next_level(2, 30), 0)


class EngineTests(unittest.TestCase):
    def test_sun_follows_utc(self):
        x, y, z = globe.sun_vector(datetime(2026, 3, 20, 12, 0, tzinfo=timezone.utc))
        self.assertGreater(z, 0.99)  # equinox noon: overhead near 0 N 0 E
        self.assertGreater(globe.sun_vector(datetime(2026, 6, 21, tzinfo=timezone.utc))[1], 0.39)

    def test_day_night_split_keeps_every_segment_once(self):
        xyz = globe.make_polyline([(0, lon) for lon in (60, 80, 100, 120)])[0]
        pieces = globe.split_day_night(xyz, (0, 0, 1))
        self.assertEqual([lit for _, lit in pieces], [True, False])
        self.assertEqual(sum(len(points) - 1 for points, _ in pieces), 3)

    def test_frames_rotate_with_the_clock(self):
        ticks = [0.0]
        engine = Globe(64, 64, seed='test', clock=lambda: ticks[0])
        first = engine.frame()
        self.assertEqual((first.mode, first.size), ('RGB', (64, 64)))
        self.assertIsNone(ImageChops.difference(first, engine.frame()).getbbox())
        ticks[0] = 0.5
        self.assertIsNotNone(ImageChops.difference(first, engine.frame()).getbbox())

    def test_full_cycle_draws_every_state_with_a_marker(self):
        ticks = [0.0]
        engine = Globe(64, 64, seed='t', target='Suva', spin_hold_seconds=1, clock=lambda: ticks[0])
        seen = {}
        for _ in range(400):
            ticks[0] += 1 / 15
            image = engine.frame()
            seen.setdefault(engine.director.state, image)
            self.assertIsNotNone(image.getbbox())
        self.assertEqual(set(seen), {'spin', 'fly', 'zoom_in', 'hold', 'zoom_out'})
        self.assertEqual(seen['hold'].getpixel((31, 31)), (245, 166, 35))

    def test_tour_survives_the_engine_being_recreated(self):
        screensavers._globe_state = None
        self.addCleanup(setattr, screensavers, '_globe_state', None)
        ticks = [0.0]
        first = Globe(64, 64, spin_hold_seconds=1, clock=lambda: ticks[0])
        for _ in range(120):
            ticks[0] += 1 / 15
            first.frame()
        second = Globe(64, 64, spin_hold_seconds=1, clock=lambda: ticks[0])
        self.assertEqual(second.director.snapshot(), first.director.snapshot())
        self.assertNotEqual(second.director.state, 'spin')
        self.assertEqual(Globe(64, 64, zoom=False).director.state, 'spin')

    def test_options_and_bad_values(self):
        for options in ({'show_back': True, 'terminator': True}, {'supersample': 1, 'borders': False},
                        {'graticule_degrees': 0, 'background': 'navy'},
                        {'fps': 'nope', 'spin_seconds': 0, 'supersample': 99}):
            engine = Globe(64, 64, palette='unknown', **options)
            self.assertEqual(engine.frame().size, (64, 64))
            self.assertTrue(2 <= engine.preferred_fps <= 24)


if __name__ == '__main__':
    unittest.main()
