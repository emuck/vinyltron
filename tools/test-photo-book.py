#!/usr/bin/env python3
"""The photo manager's side of the Globe photo book. All data is made up."""
import json
import os
import pathlib
import stat
import struct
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
import photo_upload_convert  # noqa: E402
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
        # assigned as a whole: Pillow 9.5 (the Pi's) drops a GPS block edited in place
        exif[0x8825] = {1: 'N' if position[0] >= 0 else 'S', 2: dms(position[0]),
                        3: 'E' if position[1] >= 0 else 'W', 4: dms(position[1])}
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
        self.assertTrue(self.add('a.jpg')['restored'])
        self.assertTrue(stored.is_file())
        (entry,) = self.entries()
        self.assertEqual(entry['photos'], [stored.name])  # named once, not twice

    def test_the_globe_notices_a_photo_that_was_put_back(self):
        import screensavers
        self.add('a.jpg')
        (entry,) = self.entries()
        stored = pathlib.Path(self.data, 'photos', entry['photos'][0])
        kept = stored.read_bytes()
        stored.unlink()
        os.utime(stored.parent, (1, 1))
        shown = lambda: screensavers._load_photo_book(str(self.data))[0][0].photos
        self.assertEqual(len(shown()), 0)
        stored.write_bytes(kept)
        self.assertEqual(len(shown()), 1)

    def test_files_reach_the_disk_before_the_book_points_at_them(self):
        with mock.patch.object(photo_book.os, 'fsync', wraps=os.fsync) as synced:
            self.add('a.jpg')
        # photo, backup-less first save: each file once, and its folder once
        self.assertGreaterEqual(synced.call_count, 4)

    def test_restoring_a_picture_keeps_the_edits_made_to_its_place(self):
        self.add('a.jpg')
        (place,) = photo_book.list_entries(self.data)['places']
        photo_book.update(self.data, place['id'], {'name': 'Renamed', 'lat': 10.0, 'lng': 10.0})
        (entry,) = self.entries()
        pathlib.Path(self.data, 'photos', entry['photos'][0]).unlink()
        self.assertTrue(self.add('a.jpg')['restored'])
        (after,) = self.entries()  # still one place, as edited
        self.assertEqual((after['name'], after['lat']), ('Renamed', 10.0))

    def test_a_folder_that_cannot_be_flushed_never_loses_the_photo(self):
        real = os.fsync

        def fail_on_folders(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError('flush failed')
            real(fd)

        with mock.patch.object(photo_book.os, 'fsync', side_effect=fail_on_folders):
            self.add('a.jpg')
        (entry,) = self.entries()
        self.assertTrue(pathlib.Path(self.data, 'photos', entry['photos'][0]).is_file())

    def test_a_book_that_cannot_be_saved_leaves_no_orphan_picture(self):
        real = photo_book._write_file

        def fail_for_the_book(path, data):
            if path.endswith('places.json'):
                raise OSError('disk full')
            return real(path, data)

        with mock.patch.object(photo_book, '_write_file', side_effect=fail_for_the_book):
            with self.assertRaises(OSError):
                self.add('a.jpg')
        self.assertEqual(os.listdir(os.path.join(self.data, 'photos')), [])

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
        self.assertTrue(self.add('a.jpg')['restored'])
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

    def test_town_search_takes_other_spellings_and_countries(self):
        def first(query):
            town = photo_book.search_towns(query)[0]
            return town['city'], town['state'] or town['country']
        self.assertEqual(first('ibiza'), ('Ibiza', 'Spain'))
        self.assertEqual(first('lagos'), ('Lagos', 'Nigeria'))  # the largest
        self.assertEqual(first('Lagos, Portugal'), ('Lagos', 'Portugal'))
        self.assertEqual(first('Portland, Oregon'), first('portland, or'))
        self.assertEqual(first('saint louis, missouri'), first('St. Louis, MO'))
        self.assertEqual(first('london, uk'), ('London', 'United Kingdom'))

    def test_a_state_chosen_by_its_full_name_is_stored_as_its_code(self):
        self.add('a.png', None, chosen={'city': 'Moab', 'state': 'Utah', 'country': 'United States',
                                        'lat': 38.573, 'lng': -109.55})
        self.assertEqual(self.entries()[0]['state'], 'UT')

    def test_every_line_of_the_town_list_reads(self):
        with open(photo_book.TOWNS, 'rb') as stream:
            for line in stream:
                key, town, _ = photo_book._town(line)
                self.assertTrue(key and town['city'] and town['country'], line)
                self.assertTrue(abs(town['lat']) <= 90 and abs(town['lng']) <= 180, line)

    def test_a_photo_is_named_after_the_city_not_its_suburb_or_a_neighbour(self):
        self.assertEqual(photo_book.nearest((39.733, -104.95))['city'], 'Denver')
        self.assertEqual(photo_book.nearest((37.8044, -122.27))['city'], 'Oakland')
        self.assertEqual(photo_book.nearest((0.3, 32.58))['country'], 'Uganda')  # by the equator
        self.assertEqual(photo_book.nearest((-0.2, -78.5))['city'], 'Quito')

    def test_pasted_coordinates_are_an_exact_spot(self):
        spot = photo_book.search_towns(' 11.985, 121.906')[0]
        self.assertEqual((spot['lat'], spot['lng'], spot['country']), (11.985, 121.906, 'Philippines'))
        self.assertEqual(photo_book.search_towns('95.1, 10.2'), [])
        self.add('a.png', None, chosen=spot)
        other = photo_book.search_towns('11.950, 121.930')[0]
        self.add('b.png', None, chosen=other, color=(9, 9, 9))
        self.add('c.png', None, chosen=spot, color=(8, 8, 8))
        self.assertEqual([len(e['photos']) for e in self.entries()], [2, 1])

    def test_a_broken_hand_written_file_is_never_overwritten(self):
        os.makedirs(self.data)
        path = pathlib.Path(self.data, 'places.json')
        path.write_text('{"places": [')
        with self.assertRaises(photo_book.BookError):
            self.add('a.jpg')
        self.assertEqual(path.read_text(), '{"places": [')


class EditTests(Book):
    def test_editing_the_first_date_keeps_the_other_visits(self):
        self.add('a.jpg', date='2024-06-15')
        self.add('b.jpg', date='2025-07-01', color=(90, 20, 30))  # same spot: a second visit
        (place,) = photo_book.list_entries(self.data)['places']
        photo_book.update(self.data, place['id'], {'date': '2023-05-02'})
        (entry,) = self.entries()
        self.assertEqual((entry['date'], entry['dates']), ('2023-05-02', ['2023-05-02', '2025-07-01']))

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


class SizeLimitTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = temp.name
        patcher = mock.patch.dict(os.environ, {'VINYLTRON_MAX_MEGAPIXELS': '1'})
        patcher.start()
        self.addCleanup(patcher.stop)

    def save(self, name, size, **kwargs):
        path = pathlib.Path(self.folder, name)
        Image.new('RGB', size, (200, 30, 30)).save(path, **kwargs)
        return path

    def test_a_photo_with_too_many_pixels_is_refused_before_it_is_decoded(self):
        big = self.save('big.png', (1200, 1000))  # 1.2 MP against a limit of 1
        with self.assertRaises(photo_upload_convert.ImageTooLarge):
            photo_upload_convert.open_source_image(big, 'big.png')
        with self.assertRaises(photo_book.BookError) as caught:
            photo_book.add(os.path.join(self.folder, 'book'), big, 'big.png', chosen={'lat': 1, 'lng': 1})
        self.assertIn('megapixels', str(caught.exception))
        self.assertFalse(os.path.exists(os.path.join(self.folder, 'book', 'places.json')))

    def test_a_jpeg_may_be_larger_because_it_is_decoded_small(self):
        path = self.save('big.jpg', (2400, 1600))  # 3.8 MP: over the limit for a PNG, within 4x for a JPEG
        image = photo_upload_convert.open_source_image(path, 'big.jpg')
        self.assertLess(image.size[0], 2400)  # decoded at a fraction of its size
        self.assertGreaterEqual(min(image.size), 512)

    def test_the_limit_still_applies_to_jpegs_that_cannot_be_decoded_small(self):
        thin = self.save('thin.jpg', (8000, 400))  # 3.2 MP, too narrow to be reduced
        with self.assertRaises(photo_upload_convert.ImageTooLarge):
            photo_upload_convert.open_source_image(thin, 'thin.jpg')
        progressive = self.save('p.jpg', (1500, 1000), progressive=True)  # 1.5 MP, needs it all
        with self.assertRaises(photo_upload_convert.ImageTooLarge):
            photo_upload_convert.open_source_image(progressive, 'p.jpg')

    def test_a_heic_is_measured_from_its_headers_before_it_is_decoded(self):
        box = lambda w, h: struct.pack('>I4sIII', 20, b'ispe', 0, w, h)
        heic = pathlib.Path(self.folder, 'big.heic')
        chance = b'\x91ispe' + b'\xff' * 16  # the same four letters inside the picture data
        heic.write_bytes(b'\0\0\0\x18ftypheic' + box(512, 512) + box(8064, 6048) + chance)
        self.assertEqual(photo_upload_convert.heif_pixels(heic), 8064 * 6048)
        padded = struct.pack('>I4sIII', 24, b'ispe', 0, 9000, 7000) + b'\0' * 4
        heic.write_bytes(b'\0\0\0\x18ftypheic' + box(512, 512) + padded)
        self.assertEqual(photo_upload_convert.heif_pixels(heic), 9000 * 7000)
        with mock.patch.object(photo_upload_convert.shutil, 'which', return_value='heif-convert'), \
                mock.patch.object(photo_upload_convert.subprocess, 'run') as run:
            with self.assertRaises(photo_upload_convert.ImageTooLarge):
                photo_upload_convert.open_heic_with_heif_convert(heic)
            run.assert_not_called()

    def test_the_reported_source_size_is_the_photos_own(self):
        path = self.save('big.jpg', (2400, 1600))
        result = photo_upload_convert.convert_image(path, pathlib.Path(self.folder, 'out'), 'big.jpg', 64)
        self.assertEqual(result['source_size'], [2400, 1600])

    def test_upright_square_matches_pillows_own_turning(self):
        from PIL import ImageOps
        for orientation in range(1, 9):
            image = Image.new('RGB', (300, 200), (0, 0, 255))
            image.paste((255, 0, 0), (0, 0, 100, 100))  # a marker in one corner
            exif = Image.Exif()
            exif[0x0112] = orientation
            path = pathlib.Path(self.folder, 'o%d.jpg' % orientation)
            image.save(path, quality=100, subsampling=0, exif=exif)
            opened = Image.open(path)
            opened.load()
            turned = ImageOps.exif_transpose(opened).convert('RGB')
            side = min(turned.size)
            expected = ImageOps.fit(turned, (side, side))
            got = photo_upload_convert.upright_square(opened)
            self.assertEqual(got.size, expected.size)
            self.assertEqual(got.getpixel((5, 5)), expected.getpixel((5, 5)), orientation)
            self.assertEqual(got.getpixel((got.size[0] - 5, got.size[1] - 5)),
                             expected.getpixel((got.size[0] - 5, got.size[1] - 5)), orientation)


if __name__ == '__main__':
    unittest.main()
