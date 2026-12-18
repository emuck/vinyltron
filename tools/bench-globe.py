#!/usr/bin/env python3
"""Time Globe.frame(). Only numbers from the target Pi count.

    python3 tools/bench-globe.py                    # spinning globe
    python3 tools/bench-globe.py --zoom city        # every demo city, redrawn each frame
    python3 tools/bench-globe.py --zoom cycle       # full fly / zoom / hold tours, by state
    python3 tools/bench-globe.py --supersample 2 --show-back --terminator
    python3 tools/bench-globe.py --places 1000      # with a synthetic photo book
"""
import argparse
import json
import os
import platform
import random
import sys
import tempfile
import time

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

import PIL  # noqa: E402
from PIL import Image  # noqa: E402

from globe import DEMO_TARGETS, HOLD, SPIN, ZOOM_OUT  # noqa: E402
from places import Place  # noqa: E402
from screensavers import Globe  # noqa: E402


def summary(label, times):
    times = sorted(times)
    print('%-10s mean %5.1f ms, p95 %5.1f ms, max %5.1f ms (%d frames)'
          % (label, sum(times) / len(times), times[max(0, int(len(times) * 0.95) - 1)],
             times[-1], len(times)))


def timed(engine):
    started = time.perf_counter()
    engine.frame()
    return (time.perf_counter() - started) * 1000


def synthetic_places(folder, count):
    """Clustered like a real travel history: many around a few home cities."""
    rng = random.Random(1)
    places = []
    os.mkdir(os.path.join(folder, 'photos'))
    for n in range(3):
        Image.new('RGB', (64, 64), (60 * n, 90, 120)).save(os.path.join(folder, 'photos', '%d.png' % n))
    for i in range(count):
        _, lat, lon, _ = DEMO_TARGETS[min(int(rng.expovariate(0.35)), len(DEMO_TARGETS) - 1)]
        places.append({'name': 'Place %d' % i, 'city': 'City', 'country': 'Chile',
                       'lat': lat + rng.gauss(0, 0.2), 'lng': (lon + rng.gauss(0, 0.2) + 180) % 360 - 180,
                       'visits': 1 + int(rng.expovariate(0.2)), 'photos': ['0.png'] if rng.random() < 0.6 else []})
    with open(os.path.join(folder, 'places.json'), 'w') as stream:
        json.dump({'places': places}, stream)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--frames', type=int, default=300)
    parser.add_argument('--zoom', choices=('none', 'city', 'cycle'), default='none')
    parser.add_argument('--supersample', type=int, default=4)
    parser.add_argument('--show-back', action='store_true')
    parser.add_argument('--terminator', action='store_true')
    parser.add_argument('--places', type=int, default=0, help='use a synthetic photo book of this size')
    args = parser.parse_args()

    folder = tempfile.TemporaryDirectory()
    if args.places:
        synthetic_places(folder.name, args.places)

    ticks = [0.0]

    def make(**options):
        return Globe(64, 64, seed='bench', supersample=args.supersample, show_back=args.show_back,
                     terminator=args.terminator, clock=lambda: ticks[0],
                     data_dir=folder.name if args.places else '', **options)

    def step():
        ticks[0] += 1.0 / 15.0

    print('%s, Python %s, Pillow %s' % (platform.machine(), platform.python_version(), PIL.__version__))
    print('supersample=%d show_back=%s terminator=%s places=%d'
          % (args.supersample, args.show_back, args.terminator, args.places))

    if args.zoom == 'none':
        # One full turn over the run, so every longitude is measured.
        engine = make(zoom=False, spin_seconds=max(5.0, args.frames / 15.0))
        times = []
        for _ in range(args.frames):
            step()
            times.append(timed(engine))
        summary('spin', times)
        return

    states = {}
    worst = []
    per_city = max(1, args.frames // len(DEMO_TARGETS))
    for name, lat, lon, iso in DEMO_TARGETS:
        if args.places:
            engine = make(spin_hold_seconds=1)
            engine.places[name] = Place(name, 'A Reasonably Long Place Name', name, '', 'Chile', lat, lon,
                                        first='2015-01-01', photos=('0.png', '1.png', '2.png'))
            engine.director.picker = lambda recent, t=(name, lat, lon, iso): t
        else:
            engine = make(target=name, spin_hold_seconds=1)
        director = engine.director
        if args.zoom == 'city':
            director.state, director.radius = HOLD, director.city_radius
            director.target = (name, lat, lon, '')
            director.hold_seconds = 1e9
            director.lat, director.lon = lat, lon
            engine.level = 2
            timed(engine)  # first frame decodes the tiles
            for i in range(per_city):
                step()
                director.lon = lon + 0.002 * (i % 7)  # defeat the still-frame cache
                states.setdefault('city', []).append(timed(engine))
        else:
            left = False
            while not (left and director.state == SPIN):
                step()
                elapsed = timed(engine)
                left = left or director.state == ZOOM_OUT
                states.setdefault(director.state, []).append(elapsed)
                worst.append((elapsed, name, director.state, round(director.radius)))
    for state, times in states.items():
        summary(state, times)
    if args.zoom == 'cycle':
        summary('all', [t for times in states.values() for t in times])
        for elapsed, name, state, radius in sorted(worst, reverse=True)[:5]:
            print('slowest: %.0f ms %s %s R=%d' % (elapsed, name, state, radius))


if __name__ == '__main__':
    main()
