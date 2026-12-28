#!/usr/bin/env python3
"""Build assets/globe/towns.tsv, the towns that photos with a location are named after.

It is also the Photo Manager's place search when Open-Meteo cannot be reached.
Towns come from GeoNames' cities5000. GeoNames changes daily and keeps no old
releases, so a rebuild differs a little each time. Run on a dev machine.

One line per town, grouped by country because that packs smallest:
search key <tab> name <tab> US state code <tab> country <tab> lat <tab> lng <tab> population
"""
import importlib.util
import io
import os
import sys
import urllib.request
import zipfile

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

from globe import decode_countries  # noqa: E402
from photo_book import _plain  # noqa: E402
from places import country_codes  # noqa: E402

BASE_URL = 'https://download.geonames.org/export/dump/'
CACHE_DIR = os.path.join(ROOT_DIR, 'tools', '.cache', 'geonames')
GLOBE_DIR = os.path.join(ROOT_DIR, 'assets', 'globe')
NOT_TOWNS = {'PPLX', 'PPLH', 'PPLQ', 'PPLW', 'PPLCH'}  # districts of a city; places that are gone


def fetch(name):
    path = os.path.join(CACHE_DIR, name)
    if not os.path.exists(path):
        os.makedirs(CACHE_DIR, exist_ok=True)
        print('downloading %s' % name)
        urllib.request.urlretrieve(BASE_URL + name, path + '.part')
        os.replace(path + '.part', path)
    return path


def rows(name):
    with zipfile.ZipFile(fetch(name + '.zip')) as archive, archive.open(name + '.txt') as stream:
        for line in io.TextIOWrapper(stream, 'utf-8'):
            yield line.rstrip('\n').split('\t')


def country_names():
    """{ISO-A2: name}, spelled so that the globe knows the country."""
    spec = importlib.util.spec_from_file_location('globe_data', os.path.join(ROOT_DIR, 'tools', 'build-globe-data.py'))
    globe_data = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(globe_data)
    natural_earth = {f['properties']['adm0_a3']: f['properties']['adm0name']
                     for f in globe_data.fetch('ne_10m_populated_places_simple')['features']}
    with open(os.path.join(GLOBE_DIR, 'countries.bin'), 'rb') as stream:
        drawn = decode_countries(stream.read())
    codes = country_codes(drawn)
    other_codes = {'SSD': 'SDS', 'PSE': 'PSX', 'XKX': 'KOS', 'ESH': 'SAH', 'ALA': 'ALD'}
    names = {}
    with open(fetch('countryInfo.txt'), encoding='utf-8') as stream:
        for line in stream:
            if line.startswith('#'):
                continue
            fields = line.split('\t')
            iso = other_codes.get(fields[1], fields[1])
            choices = [natural_earth.get(iso), fields[4], drawn[iso][0] if iso in drawn else None]
            names[fields[0]] = next((n for n in choices if n and n.lower() in codes),
                                    choices[0] or choices[1]).strip()
    names['US'] = 'United States'
    return names


def main():
    names = country_names()
    lines = set()
    for r in rows('cities5000'):
        if r[7] in NOT_TOWNS or r[8] not in names:
            continue
        state = r[10] if r[8] == 'US' and r[10].isalpha() else ''
        lines.add((names[r[8]], state, _plain(r[1]), r[1], '%.3f' % float(r[4]), '%.3f' % float(r[5]), int(r[14] or 0)))
    path = os.path.join(GLOBE_DIR, 'towns.tsv')
    with open(path, 'w', encoding='utf-8', newline='\n') as stream:
        for country, state, key, name, lat, lng, population in sorted(lines):
            stream.write('%s\t%s\t%s\t%s\t%s\t%s\t%d\n' % (key, name, state, country, lat, lng, population))
    print('%d towns, %d bytes' % (len(lines), os.path.getsize(path)))


if __name__ == '__main__':
    main()
