"""Ambient info: a clock and temperature that belong to the picture instead of covering it.

Ambient.draw() takes any finished 64x64 frame and returns it with large, quiet numerals in
it. The numerals are never a flat color: each style only bends the light of the picture
underneath, so what is behind them can still be seen.

    glass     the picture shines, frosted, through the strokes and dims just around them
    etched    the strokes are cut into the picture, with a lit edge
    outline   only the edge of each numeral is lit; the inside is the picture

Pillow only, no hardware.
"""
import math
from functools import lru_cache
from typing import NamedTuple

from PIL import Image, ImageChops, ImageDraw, ImageFilter

STYLES = ('glass', 'etched', 'outline')
WEATHER = ('none', 'sun', 'moon', 'rain', 'snow')
LAYOUTS = ('quarter', 'half', 'corner')
PLACES = ('top_left', 'top_right', 'bottom_left', 'bottom_right', 'drift')
SCALE = 8  # numerals are drawn this much larger, then averaged down for smooth edges
DRIFT_SECONDS = (311.0, 199.0)  # one sweep across and one down; they rarely line up

# Numerals as pen strokes in a box 10 wide and 16 high: M point, then L points or C curves.
_STROKES = {
    '0': ('M5 0 C9 0 10 3.5 10 8 C10 12.5 9 16 5 16 C1 16 0 12.5 0 8 C0 3.5 1 0 5 0',),
    '1': ('M2 3 L6 0 L6 16',),
    '2': ('M0 4 C0 1.5 2 0 5 0 C8 0 10 1.6 10 4.4 C10 8.5 3 11.5 0 16 L10 16',),
    '3': ('M.4 2 C1.5 .6 3 0 5 0 C8 0 9.5 1.6 9.5 3.9 C9.5 6.4 8 7.6 4.5 7.6 '
          'C8.4 7.6 10 9.3 10 11.8 C10 14.5 8 16 5 16 C2.8 16 1.1 15.3 0 13.8',),
    '4': ('M7.6 16 L7.6 0 L0 11.4 L10 11.4',),
    '5': ('M9.2 0 L1.6 0 L.8 7.2 C2 6.3 3.4 5.9 5 5.9 C8 5.9 10 7.8 10 10.9 C10 14.1 8 16 5 16 '
          'C2.8 16 1.1 15.3 0 13.8',),
    '6': ('M8.8 .6 C4 .6 0 4.6 0 10.8 C0 14 2 16 5 16 C8 16 10 14 10 11 C10 8 8 6.2 5 6.2 '
          'C2.2 6.2 0 8 0 10.8',),
    '7': ('M0 0 L10 0 L3.6 16',),
    '8': ('M5 7.5 C2.2 7.5 .7 6 .7 3.8 C.7 1.5 2.3 0 5 0 C7.7 0 9.3 1.5 9.3 3.8 C9.3 6 7.8 7.5 5 7.5 '
          'C2 7.5 0 9.2 0 11.8 C0 14.4 2 16 5 16 C8 16 10 14.4 10 11.8 C10 9.2 8 7.5 5 7.5',),
    '9': ('M1.2 15.4 C6 15.4 10 11.4 10 5.2 C10 2 8 0 5 0 C2 0 0 2 0 5 C0 8 2 9.8 5 9.8 '
          'C7.8 9.8 10 8 10 5.2',),
    '-': ('M2 8.5 L8 8.5',),
}


def _points(stroke):
    """A stroke as closely spaced points."""
    tokens, at, points = stroke.replace('M', 'M ').replace('L', 'L ').replace('C', 'C ').split(), 0, []
    while at < len(tokens):
        kind, count = tokens[at], {'M': 2, 'L': 2, 'C': 6}[tokens[at]]
        v = [float(t) for t in tokens[at + 1:at + 1 + count]]
        at += 1 + count
        if kind == 'M':
            points.append((v[0], v[1]))
            continue
        x0, y0 = points[-1]
        for i in range(1, 25):
            t = i / 24.0
            u = 1 - t
            if kind == 'L':
                points.append((u * x0 + t * v[0], u * y0 + t * v[1]))
            else:
                points.append(tuple(u ** 3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t ** 3 * d
                                    for a, b, c, d in ((x0, v[0], v[2], v[4]), (y0, v[1], v[3], v[5]))))
    return points


class Size(NamedTuple):
    width: float   # of one numeral, to the outside of the stroke
    height: float
    pen: float
    gap: float     # between numerals
    lead: float    # between lines


SIZES = {'quarter': Size(12.5, 14.5, 2.3, 3.0, 3.6), 'half': Size(11.4, 20.0, 2.4, 2.3, 4.0),
         'corner': Size(5.4, 8.4, 1.35, 1.5, 2.0)}


def _advance(char, size):
    return {':': size.pen, '\u00b0': size.width * 0.42}.get(char, size.width)


def _line_width(text, size):
    return sum(_advance(c, size) for c in text) + size.gap * (len(text) - 1)


@lru_cache(maxsize=32)
def _numerals(lines, layout):
    """(large mask, width, height): the lines as white pen strokes on black, SCALE times size."""
    size = SIZES[layout]
    width = max(_line_width(line, size) for line in lines)
    height = len(lines) * size.height + (len(lines) - 1) * size.lead
    mask = Image.new('L', (int(math.ceil(width)) * SCALE + 2 * SCALE, int(math.ceil(height)) * SCALE + 2 * SCALE))
    draw = ImageDraw.Draw(mask)
    radius = size.pen / 2

    def dot(x, y, r=radius):
        draw.ellipse([(x - r) * SCALE, (y - r) * SCALE, (x + r) * SCALE, (y + r) * SCALE], fill=255)

    for row, line in enumerate(lines):
        x = (width - _line_width(line, size)) / 2
        y = row * (size.height + size.lead)
        for char in line:
            if char == ':':
                dot(x + radius, y + size.height * 0.32)
                dot(x + radius, y + size.height * 0.70)
            elif char == '\u00b0':
                r = _advance(char, size) / 2
                box = [x * SCALE, y * SCALE, (x + 2 * r) * SCALE, (y + 2 * r) * SCALE]
                draw.ellipse(box, outline=255, width=max(1, int(min(size.pen, r) * 0.62 * SCALE)))
            for stroke in _STROKES.get(char, ()):
                for px, py in _points(stroke):
                    dot(x + radius + px / 10 * (size.width - size.pen), y + radius + py / 16 * (size.height - size.pen))
            x += _advance(char, size) + size.gap
    return mask, width, height


def _scaled(factor, add=0.0):
    return [max(0, min(255, int(i * factor + add + 0.5))) for i in range(256)]


@lru_cache(maxsize=4)
def _corner_light(size, x):
    """Distance from a top corner, 255 at 1.5 widths away."""
    light = Image.new('L', size)
    light.putdata([int(min(255, math.hypot(px - x, py) / (1.5 * size[0]) * 255))
                   for py in range(size[1]) for px in range(size[0])])
    return light


class Ambient:
    def __init__(self, style='glass', layout='quarter', place='bottom_right', presence=0.6, weather='none'):
        self.style = style if style in STYLES else 'glass'
        self.layout = layout if layout in LAYOUTS else 'quarter'
        self.place = place if place in PLACES else 'bottom_right'
        self.presence = max(0.1, min(1.0, float(presence)))
        self.weather = weather if weather in WEATHER else 'none'
        self._masks = None
        self._tint = None

    def draw(self, image, lines, now=0.0, fade=1.0):
        """The frame with `lines` in it. `fade` from 0 to 1 brings them in and out."""
        if fade <= 0 or not lines:
            return image
        image = image.convert('RGB')
        amount = self.presence * min(1.0, fade)
        self._follow_color(image)
        stroke, near, edge = self._placed(tuple(lines), image.size, now)
        if self.weather in ('sun', 'moon'):
            image = self._glow(image, now, amount)
        image = self._light(image, stroke, near, edge, amount)
        if self.weather in ('rain', 'snow'):
            image = self._falling(image, stroke, now, amount)
        return image

    def _follow_color(self, image):
        """The numerals take a pale version of the picture's own color, and change with it slowly."""
        # Weighted by brightness, so the bright parts of a dark picture decide.
        small = image.resize((16, 16), Image.BOX)
        total = [0.0, 0.0, 0.0]
        data = small.tobytes()
        for pixel in zip(data[0::3], data[1::3], data[2::3]):
            weight = max(pixel) + 1.0
            for i in range(3):
                total[i] += pixel[i] * weight
        top = max(total) or 1.0
        goal = [255 * (0.45 + 0.55 * t / top) if sum(total) > 0 else 255 for t in total]
        old = self._tint or goal
        self._tint = [o + (g - o) * 0.06 for o, g in zip(old, goal)]

    def _glow(self, image, now, amount):
        """Sun or moonlight from the corner across from the numerals, breathing slowly."""
        size = image.size
        x = size[0] if 'left' in self.place else 0
        reach = (0.95 if self.weather == 'sun' else 0.7) * size[0] * (1 + 0.06 * math.sin(now * 0.5))
        color = (255, 176, 64) if self.weather == 'sun' else (150, 180, 255)
        light = _corner_light(size, x).point([int(max(0.0, 1 - i / 255.0 * 1.5 * size[0] / reach) ** 1.6 * 255)
                                              for i in range(256)])
        glow = Image.merge('RGB', [light.point(_scaled(c / 255.0 * 0.75 * amount)) for c in color])
        return ImageChops.screen(image, glow)

    def _falling(self, image, stroke, now, amount):
        """Rain or snow over the picture. Snow settles on the numerals."""
        width, height = image.size
        air = Image.new('L', image.size)
        snow = self.weather == 'snow'
        draw = ImageDraw.Draw(air)
        for i in range(26 if snow else 22):
            a, b, c = ((i * k) % 1.0 for k in (0.6180, 0.7549, 0.5698))
            speed = 5 + 5 * b if snow else 46 + 30 * b
            turn = now * speed / (height + 8) + c
            y = (turn % 1.0) * (height + 8) - 6
            x = (a + int(turn) * 0.3819) % 1.0 * width
            if snow:
                x += 1.8 * math.sin(now * (0.5 + b) + i)
                draw.point((x % width, y), fill=int(150 + 105 * b))
            else:
                draw.line((x, y, x - 0.8, y + 3 + 2 * b), fill=int(80 + 90 * b))
        if snow:
            bare = ImageChops.subtract(stroke, ImageChops.offset(stroke, 0, 1))  # tops of the strokes
            air = ImageChops.lighter(air, bare.point(_scaled(1.3)))
            air = ImageChops.lighter(air, ImageChops.offset(bare, 0, -1).point(_scaled(0.75)))
        cover = Image.new('RGB', image.size, (235, 242, 255) if snow else (150, 190, 235))
        return Image.composite(cover, image, air.point(_scaled(0.35 + 0.6 * amount)))

    def _position(self, width, height, size, now):
        right, bottom = size[0] - width - 3, size[1] - height - 3
        if self.place == 'drift':
            x, y = (0.5 - 0.5 * math.cos(2 * math.pi * now / s) for s in DRIFT_SECONDS)
            return 3 + x * (right - 3), 3 + y * (bottom - 3)
        return (3 if 'left' in self.place else right), (3 if 'top' in self.place else bottom)

    def _placed(self, lines, size, now):
        mask, width, height = _numerals(lines, self.layout)
        x, y = self._position(width, height, size, now)
        at = (int(round(x * SCALE)), int(round(y * SCALE)))  # an eighth of an LED: drifting looks smooth
        key = (lines, size, at)
        if self._masks is None or self._masks[0] != key:
            large = Image.new('L', (size[0] * SCALE, size[1] * SCALE))
            large.paste(mask, at)
            stroke = large.resize(size, Image.BOX)
            near = stroke.filter(ImageFilter.GaussianBlur(1.7)).point(_scaled(2.4))
            if self.style == 'outline':
                edge = ImageChops.subtract(stroke.filter(ImageFilter.MaxFilter(3)), stroke)
            else:  # lit from the top left
                edge = ImageChops.subtract(ImageChops.offset(stroke, 1, 1), stroke)
            self._masks = (key, stroke, near, edge)
        return self._masks[1:]

    def _light(self, image, stroke, near, edge, amount):
        def lay(base, top, mask, strength):
            return Image.composite(top, base, mask.point(_scaled(strength)))

        dim = image.point(_scaled(0.30) * 3)
        # The picture seen through frosted glass, lit with its own color.
        frosted = image.filter(ImageFilter.GaussianBlur(1.3))
        lifted = ImageChops.screen(frosted, Image.new('RGB', image.size, tuple(int(t * 0.5) for t in self._tint)))
        if self.style == 'glass':
            return lay(lay(image, dim, near, 0.85 * amount), lifted, stroke, 0.35 + 0.65 * amount)
        if self.style == 'etched':
            dark = image.point(_scaled(0.16) * 3)
            return lay(lay(image, dark, stroke, 0.3 + 0.7 * amount), lifted, edge, 0.2 + 0.7 * amount)
        return lay(lay(image, dim, near, 0.55 * amount), lifted, edge, 0.3 + 0.7 * amount)


class Turns:
    """Which lines to show when: the clock, now and then the temperature, fading between them."""

    CLOCK_SECONDS = 20.0
    TEMPERATURE_SECONDS = 8.0
    FADE_SECONDS = 1.2

    def __init__(self, clock=True, temperature=True):
        self.clock = clock
        self.temperature = temperature

    def at(self, now, clock_lines, temperature_lines):
        """(lines, fade, is the temperature showing)"""
        both = self.clock and self.temperature and clock_lines and temperature_lines
        if not both:
            weather = bool(self.temperature and temperature_lines)
            return (temperature_lines if weather else clock_lines if self.clock else ()), 1.0, weather
        at = now % (self.CLOCK_SECONDS + self.TEMPERATURE_SECONDS)
        weather = at >= self.CLOCK_SECONDS
        since = at - self.CLOCK_SECONDS if weather else at
        length = self.TEMPERATURE_SECONDS if weather else self.CLOCK_SECONDS
        fade = max(0.0, min(1.0, since / self.FADE_SECONDS, (length - since) / self.FADE_SECONDS))
        return (temperature_lines if weather else clock_lines), fade * fade * (3 - 2 * fade), weather


def clock_lines(when, layout, twelve_hour=True):
    """The time from a struct_time, stacked for the quarter layout."""
    hour = (when.tm_hour % 12 or 12) if twelve_hour else when.tm_hour
    hour = str(hour) if twelve_hour else '%02d' % hour
    minute = '%02d' % when.tm_min
    return (hour, minute) if layout == 'quarter' else ('%s:%s' % (hour, minute),)
