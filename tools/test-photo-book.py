#!/usr/bin/env python3
"""The photo manager's side of the Globe photo book. All data is made up."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402
from PIL.PngImagePlugin import PngInfo  # noqa: E402

import photo_book  # noqa: E402
import places  # noqa: E402

LISBON = (38.7200, -9.1400)


def photo(folder, name, position=None, date='', color=(10, 20, 30)):
    exif = Image.Exif()
    if date:
        exif[306] = date.replace('-', ':') + ' 12:00:00'
    if position:
        def dms(value):
            value = abs(value)
            degrees = int(value)
            minutes = int((value - degrees) * 60)
            return (float(degrees), float(minutes), round((value - degrees - minutes / 60) * 3600, 3))
        exif.get_ifd(0x8825).update({1: 'N' if position[0] >= 0 else 'S', 2: dms(position[0]),
                                     3: 'E' if position[1] >= 0 else 'W', 4: dms(position[1])})
    path = os.path.join(folder, name)
    Image.new('RGB', (300, 200), color).save(path, exif=exif)
    return path


class Book(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = temp.name
        self.data = os.path.join(temp.name, 'book')

    def entries(self):
        with open(os.path.join(self.data, 'places.json'), encoding='utf-8') as stream:
            return json.load(stream)['places']

    def add(self, name, position=LISBON, date='2024-06-15', color=(10, 20, 30), **kwargs):
        return photo_book.add(self.data, photo(self.folder, name, position, date, color), name, **kwargs)


class AddTests(Book):
    def test_date_and_location_name_the_place(self):
        reply = self.add('a.jpg')
        self.assertTrue(reply['location_in_photo'])
        self.assertEqual((reply['place']['city'], reply['place']['country'], reply['place']['date']),
                         ('Lisbon', 'Portugal', '2024-06-15'))
        (place,) = places.load_places(self.data)
        self.assertEqual([t for t, _ in places.describe(place)], ['Lisbon, Portugal', '', 'Jun 2024'])
        self.assertEqual(places.load_photo(os.path.join(self.data, 'photos', place.photos[0]), 64, 64).size, (64, 64))

    def test_south_west_and_us_state(self):
        town = photo_book.nearest((39.74, -104.99))
        self.assertEqual((town['city'], town['state']), ('Denver', 'CO'))
        self.assertEqual(photo_book.nearest((-33.87, 151.21))['country'], 'Australia')
        self.assertEqual(photo_book.nearest((-48.9, -123.4)), {'city': '', 'state': '', 'country': ''})  # mid-ocean

    def test_same_spot_joins_one_entry_newest_first(self):
        self.add('a.jpg')
        self.add('b.jpg', (38.7201, -9.1401), '2021-05-05', (200, 0, 0))
        self.add('c.jpg', (38.7500, -9.1400), color=(0, 200, 0))
        first, second = self.entries()
        self.assertEqual((len(first['photos']), first['date'], first['dates']),
                         (2, '2021-05-05', ['2021-05-05', '2024-06-15']))
        self.assertEqual(len(second['photos']), 1)

    def test_a_saved_photo_carries_no_metadata(self):
        path = os.path.join(self.folder, 'tagged.png')
        tagged = Image.new('RGB', (300, 200), (10, 20, 30))
        info = PngInfo()
        info.add_text('Comment', 'secret')
        tagged.save(path, icc_profile=b'not-a-real-profile' * 20, pnginfo=info)
        # (a real colour profile is checked by the player's Pillow; any chunk beyond the pixels fails)
        photo_book.add(self.data, path, 'tagged.png', chosen=photo_book.search_towns('lisbon')[0])
        (entry,) = self.entries()
        data = pathlib.Path(self.data, 'photos', entry['photos'][0]).read_bytes()
        chunks, at = [], 8
        while at < len(data):
            size = int.from_bytes(data[at:at + 4], 'big')
            chunks.append(data[at + 4:at + 8])
            at += size + 12
        self.assertEqual(set(chunks), {b'IHDR', b'IDAT', b'IEND'})

    def test_adding_again_repairs_a_missing_photo(self):
        self.add('a.jpg')
        (entry,) = self.entries()
        stored = pathlib.Path(self.data, 'photos', entry['photos'][0])
        stored.unlink()
        self.assertNotIn('duplicate', self.add('a.jpg'))
        self.assertTrue(stored.is_file())

    def test_a_failed_write_leaves_the_old_photo_whole_and_no_litter(self):
        self.add('a.jpg')
        (entry,) = self.entries()
        stored = pathlib.Path(self.data, 'photos', entry['photos'][0])
        before = stored.read_bytes()
        with mock.patch.object(photo_book.os, 'replace', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.add('a.jpg', album='Another')
        self.assertEqual(stored.read_bytes(), before)
        self.assertEqual(sorted(os.listdir(stored.parent)), [stored.name])

    def test_a_link_where_a_photo_belongs_is_replaced_not_followed(self):
        self.add('a.jpg')
        (entry,) = self.entries()
        stored = pathlib.Path(self.data, 'photos', entry['photos'][0])
        outside = pathlib.Path(self.folder, 'outside.txt')
        outside.write_text('keep me')
        stored.unlink()
        stored.symlink_to(outside)
        self.assertNotIn('duplicate', self.add('a.jpg'))
        self.assertEqual(outside.read_text(), 'keep me')
        self.assertTrue(stored.is_file() and not stored.is_symlink())

    def test_an_album_is_one_album_however_it_is_spaced(self):
        self.add('a.jpg', album='Summer  Trips')
        self.add('b.jpg', (35.0, 139.0), color=(200, 0, 0), album=' Summer Trips ')
        self.assertEqual({e['album'] for e in self.entries()}, {'Summer Trips'})
        self.assertEqual(photo_book.list_entries(self.data, album='Summer Trips')['total'], 2)

    def test_the_same_photo_is_not_added_twice(self):
        self.add('a.jpg')
        self.assertTrue(self.add('a.jpg')['duplicate'])
        self.assertEqual(len(self.entries()), 1)

    def test_without_location_nothing_is_stored_until_a_town_is_chosen(self):
        reply = self.add('a.jpg', position=None)
        self.assertTrue(reply['needs_location'])
        self.assertFalse(os.path.exists(os.path.join(self.data, 'places.json')))
        kyoto = photo_book.search_towns('kyot')[0]
        reply = self.add('a.jpg', position=None, chosen=kyoto)
        self.assertEqual((reply['location_in_photo'], reply['place']['city']), (False, 'Kyoto'))
        self.add('b.jpg', position=None, color=(200, 0, 0), chosen=kyoto)
        self.assertEqual(len(self.entries()), 1)

    def test_town_search_ignores_accents_and_takes_a_region(self):
        self.assertIn('São Paulo', [t['city'] for t in photo_book.search_towns('sao pau')])
        self.assertEqual({t['state'] for t in photo_book.search_towns('portland, or')}, {'OR'})
        self.assertEqual(photo_book.search_towns('p'), [])

    def test_a_broken_hand_written_file_is_never_overwritten(self):
        os.makedirs(self.data)
        path = pathlib.Path(self.data, 'places.json')
        path.write_text('{"places": [')
        with self.assertRaises(photo_book.BookError):
            self.add('a.jpg')
        self.assertEqual(path.read_text(), '{"places": [')


class EditTests(Book):
    def test_list_rename_move_and_delete(self):
        self.add('a.jpg')
        (place,) = photo_book.list_entries(self.data)['places']
        edited = photo_book.update(self.data, place['id'], {'name': '  Our  café ', 'date': '2020-02',
                                                            'lat': 38.8, 'lng': -9.2})['place']
        self.assertEqual((edited['name'], edited['date']), ('Our café', '2020-02'))
        with self.assertRaises(photo_book.BookError):
            photo_book.delete(self.data, place['id'])  # the id from before the edit
        with self.assertRaises(photo_book.BookError):
            photo_book.update(self.data, edited['id'], {'date': 'last June'})
        self.assertEqual(photo_book.list_entries(self.data, 'cafe')['total'], 1)
        self.assertEqual(photo_book.list_entries(self.data, 'berlin')['total'], 0)
        photo_book.delete(self.data, edited['id'])
        self.assertEqual(self.entries(), [])
        self.assertEqual(os.listdir(os.path.join(self.data, 'photos')), [])

    def test_editing_an_entry_a_tool_made_marks_it_edited(self):
        os.makedirs(self.data)
        rows = [{'name': 'Imaginary Bar', 'lat': 39.8, 'lng': -89.6, 'source': 'import'},
                {'name': 'Pretend Pub', 'lat': 39.9, 'lng': -89.6, 'source': 'some-old-tool'},
                {'name': 'Mine', 'lat': 40.0, 'lng': -89.6, 'source': 'upload'}]
        pathlib.Path(self.data, 'places.json').write_text(json.dumps({'places': rows}))
        for place in photo_book.list_entries(self.data)['places']:
            photo_book.update(self.data, place['id'], {'name': place['name'] + '!'})
        self.assertEqual([e['source'] for e in self.entries()], ['edited', 'edited', 'upload'])


class AlbumTests(Book):
    def test_albums_stay_apart_and_one_can_be_shown(self):
        self.add('a.jpg', album='Pubs')
        reply = self.add('b.jpg', color=(200, 0, 0))  # the same spot, another album
        self.assertEqual(reply['place']['album'], 'My Photos')
        self.assertEqual([e['album'] for e in self.entries()], ['Pubs', 'My Photos'])
        self.assertEqual(len(places.load_places(self.data)), 2)

        photo_book.show(self.data, 'My Photos')
        self.assertEqual([p.album for p in places.load_places(self.data)], ['My Photos'])
        listing = photo_book.list_entries(self.data, album='Pubs')
        self.assertEqual((listing['total'], listing['show']), (1, 'My Photos'))
        self.assertEqual(listing['albums'], [{'name': 'My Photos', 'count': 1}, {'name': 'Pubs', 'count': 1}])
        with self.assertRaises(photo_book.BookError):
            photo_book.show(self.data, 'Nowhere')

        # Moving the last place out of the shown album must not leave the globe empty.
        (mine,) = photo_book.list_entries(self.data, album='My Photos')['places']
        photo_book.update(self.data, mine['id'], {'album': 'Trips'})
        self.assertEqual(len(places.load_places(self.data)), 2)
        self.assertEqual(photo_book.list_entries(self.data)['show'], '')


if __name__ == '__main__':
    unittest.main()
