#!/usr/bin/env python3
"""Build assets/globe/ from Natural Earth GeoJSON. Run on a dev machine.

Downloads are cached in tools/.cache/. The Natural Earth release is pinned, so
the same inputs always produce byte-identical outputs.
"""
import argparse
import json
import math
import os
import sys
import urllib.request

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

from places import US_STATES  # noqa: E402
from globe import KIND_LINE, KIND_POLYGON, encode_countries, encode_layer, unit_vector  # noqa: E402

RELEASE = 'v5.1.2'
BASE_URL = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/%s/geojson/' % RELEASE
CACHE_DIR = os.path.join(ROOT_DIR, 'tools', '.cache')
OUTPUT_DIR = os.path.join(ROOT_DIR, 'assets', 'globe')

# output name -> (Natural Earth layer, largest globe radius in px it is drawn at,
#                 geometry kind, split into 10 degree tiles)
LAYERS = {
    'coast_110': ('ne_110m_coastline', 30.0, KIND_LINE, False),
    'borders_110': ('ne_110m_admin_0_boundary_lines_land', 30.0, KIND_LINE, False),
    'coast_50': ('ne_50m_coastline', 600.0, KIND_LINE, True),
    'borders_50': ('ne_50m_admin_0_boundary_lines_land', 600.0, KIND_LINE, True),
    'states_50': ('ne_50m_admin_1_states_provinces_lines', 600.0, KIND_LINE, True),
    'lakes_50': ('ne_50m_lakes', 600.0, KIND_LINE, True),
    'coast_10': ('ne_10m_coastline', 3000.0, KIND_LINE, True),
    'borders_10': ('ne_10m_admin_0_boundary_lines_land', 3000.0, KIND_LINE, True),
    'urban_10': ('ne_10m_urban_areas', 3000.0, KIND_POLYGON, True),
    'lakes_10': ('ne_10m_lakes', 3000.0, KIND_LINE, True),
    'rivers_10': ('ne_10m_rivers_lake_centerlines', 3000.0, KIND_LINE, True),
}
COUNTRIES = 'ne_50m_admin_0_countries'
CITIES = 'ne_50m_populated_places_simple'
CITY_SCALERANK = 2  # larger numbers are smaller towns
GAZETTEER = 'ne_10m_populated_places_simple'  # for naming where a photo was taken
TOLERANCE_PX = 0.5
MAX_POINTS = 64
DENSIFY_DEGREES = 3.0


def fetch(layer):
    path = os.path.join(CACHE_DIR, RELEASE, layer + '.geojson')
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        url = BASE_URL + layer + '.geojson'
        print('downloading %s' % url)
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read()
        with open(path + '.part', 'wb') as stream:
            stream.write(data)
        os.replace(path + '.part', path)
    with open(path, 'rb') as stream:
        return json.load(stream)


def polylines(geojson, exteriors_only=False):
    """Yield [(lat, lon), ...] for every line and polygon ring."""
    for feature in geojson['features']:
        geometry = feature.get('geometry')
        if not geometry:
            continue
        kind, coords = geometry['type'], geometry['coordinates']
        if kind == 'LineString':
            parts = [coords]
        elif kind == 'MultiLineString':
            parts = coords
        elif kind == 'Polygon':
            parts = coords[:1] if exteriors_only else coords
        elif kind == 'MultiPolygon':
            parts = [ring for polygon in coords
                     for ring in (polygon[:1] if exteriors_only else polygon)]
        else:
            raise ValueError('unsupported geometry %s' % kind)
        for part in parts:
            yield [(float(p[1]), float(p[0])) for p in part]


def densify(line):
    """Split long edges, which are straight in lat/lon but not on the sphere."""
    out = [line[0]]
    for (lat0, lon0), (lat1, lon1) in zip(line, line[1:]):
        steps = max(1, int(math.ceil(max(abs(lat1 - lat0), abs(lon1 - lon0)) / DENSIFY_DEGREES)))
        for i in range(1, steps + 1):
            t = i / steps
            out.append((lat0 + (lat1 - lat0) * t, lon0 + (lon1 - lon0) * t))
    return out


def simplify(line, tolerance):
    """Douglas-Peucker on the unit sphere (tolerance in radians)."""
    vectors = [unit_vector(lat, lon) for lat, lon in line]
    keep = [False] * len(line)
    keep[0] = keep[-1] = True
    stack = [(0, len(line) - 1)]
    limit = tolerance * tolerance
    while stack:
        first, last = stack.pop()
        ax, ay, az = vectors[first]
        bx, by, bz = vectors[last]
        dx, dy, dz = bx - ax, by - ay, bz - az
        length2 = dx * dx + dy * dy + dz * dz
        worst, index = limit, None
        for i in range(first + 1, last):
            x, y, z = vectors[i]
            x, y, z = x - ax, y - ay, z - az
            if length2:
                t = (x * dx + y * dy + z * dz) / length2
                t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
                x, y, z = x - t * dx, y - t * dy, z - t * dz
            d = x * x + y * y + z * z
            if d > worst:
                worst, index = d, i
        if index is not None:
            keep[index] = True
            stack.append((first, index))
            stack.append((index, last))
    return [point for point, kept in zip(line, keep) if kept]


def extent(line):
    vectors = [unit_vector(lat, lon) for lat, lon in line]
    return max(math.dist(vectors[0], v) for v in vectors)


def chunks(line):
    for start in range(0, len(line) - 1, MAX_POINTS - 1):
        yield line[start:start + MAX_POINTS]


def build(geojson, radius, kind):
    tolerance = TOLERANCE_PX / radius
    polygon = kind == KIND_POLYGON
    result = []
    for line in polylines(geojson, exteriors_only=polygon):
        if len(line) < 2:
            continue
        line = densify(line)
        if extent(line) < tolerance:
            continue  # smaller than half a pixel
        line = simplify(line, tolerance)
        if polygon:
            if len(line) >= 4:
                result.append(line)  # rings stay whole so they can be filled
        else:
            result.extend(chunks(line))
    return result


def countries(geojson):
    """(iso, name, bbox) using each country's largest ring, so that outlying
    islands and the antimeridian do not stretch the box."""
    result = {}
    for feature in geojson['features']:
        properties = feature['properties']
        iso = properties.get('ADM0_A3') or ''
        if len(iso) != 3 or not iso.isascii():
            continue
        rings = list(polylines({'features': [feature]}, exteriors_only=True))

        def area(ring):
            lats, lons = [p[0] for p in ring], [p[1] for p in ring]
            return ((max(lats) - min(lats)) * (max(lons) - min(lons))
                    * math.cos(math.radians((max(lats) + min(lats)) / 2)))

        ring = max(rings, key=area)
        lats, lons = [p[0] for p in ring], [p[1] for p in ring]
        result[iso] = (iso, properties.get('NAME') or iso,
                       (min(lats), min(lons), max(lats), max(lons)))
    return [result[iso] for iso in sorted(result)]


def cities(geojson):
    """[name, region, lat, lon, ISO-A3] of the national capitals and major cities."""
    result = []
    for feature in geojson['features']:
        p = feature['properties']
        if p['scalerank'] > CITY_SCALERANK and not p['featurecla'].startswith('Admin-0 capital'):
            continue
        result.append([p['name'], region(p), round(p['latitude'], 4), round(p['longitude'], 4),
                       p['adm0_a3']])
    return sorted(result)


def region(properties):
    """The state code in the US and the country name elsewhere."""
    if properties['adm0_a3'] == 'USA':
        return US_STATES.get((properties['adm1name'] or '').lower(), 'US')
    return properties['adm0name']


def gazetteer(geojson):
    """[name, region, lat, lon, ISO-A3, plain name] of every town, plain name '' if the same."""
    result = []
    for feature in geojson['features']:
        p = feature['properties']
        if p['featurecla'] in ('Scientific station', 'Historic place') or not p['name']:
            continue
        plain = p.get('nameascii') or ''
        result.append([p['name'], region(p), round(p['latitude'], 4), round(p['longitude'], 4),
                       p['adm0_a3'], '' if plain == p['name'] else plain])
    return sorted(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--out', default=OUTPUT_DIR)
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)

    def write(name, data, detail):
        with open(os.path.join(args.out, name + '.bin'), 'wb') as stream:
            stream.write(data)
        print('%-12s %s %8d bytes' % (name, detail, len(data)))
        return len(data)

    total = 0
    for name, (layer, radius, kind, tiled) in LAYERS.items():
        lines = build(fetch(layer), radius, kind)
        total += write(name, encode_layer(lines, kind, tiled),
                       '%6d polylines %7d points' % (len(lines), sum(len(line) for line in lines)))
    entries = countries(fetch(COUNTRIES))
    total += write('countries', encode_countries(entries), '%6d countries              ' % len(entries))
    for name, rows in (('cities', cities(fetch(CITIES))), ('gazetteer', gazetteer(fetch(GAZETTEER)))):
        data = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        with open(os.path.join(args.out, name + '.json'), 'wb') as stream:
            stream.write(data)
        print('%-12s %6d places                  %8d bytes' % (name, len(rows), len(data)))
        total += len(data)
    print('total %d bytes' % total)


if __name__ == '__main__':
    main()
