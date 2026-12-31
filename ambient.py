"""Ambient info: a clock and temperature that belong to the picture instead of covering it.

Ambient.draw() takes any finished 64x64 frame and returns it with large, quiet numerals in
it. The numerals are never a flat color: each style only bends the light of the picture
underneath, so what is behind them can still be seen.

    glass     the picture shines, frosted, through the strokes and dims just around them
    etched    the strokes are cut into the picture, with a lit edge
    outline   only the edge of each numeral is lit; the inside is the picture

Small numerals are one LED thick, so they have a look of their own instead of a style.

AmbientInfo reads the [ambient] settings and decides what to show when; the display and the
simulator both use it. Pillow only, no hardware.
"""
import math
import time
from functools import lru_cache
from typing import Callable, NamedTuple, Optional

from PIL import Image, ImageChops, ImageDraw, ImageFilter

STYLES = ('glass', 'etched', 'outline')
PLACES = ('top_left', 'top_right', 'bottom_left', 'bottom_right')
SCALE = 8  # numerals are drawn this much larger, then averaged down for smooth edges
MARGIN = 3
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


SIZES = {'small': None, 'medium': Size(13.7, 16.0, 2.5, 3.3, 4.0), 'large': Size(20.0, 24.5, 3.2, 4.0, 4.0)}

# Small numerals are placed LED by LED, because curves blur at this size: seven rows of four
# LEDs, one hex digit a row. The colon uses only the last LED of each row, the degree sign three.
_DOTS = {'0': '6999996', '1': '2622227', '2': '691248F', '3': '6916196', '4': '999F111', '5': 'F8E1196',
         '6': '698E996', '7': 'F122444', '8': '6996996', '9': '6997196', '-': '000E000',
         ':': '0010100', '\u00b0': '7570000'}
_DOTS_WIDE = {':': 1, '\u00b0': 3}


def _advance(char, size):
    return {':': size.pen, '\u00b0': size.width * 0.42}.get(char, size.width)


def _line_width(text, size):
    return sum(_advance(c, size) for c in text) + size.gap * (len(text) - 1)


@lru_cache(maxsize=4)
def _small_numerals(line):
    """(large mask, width, height), like _numerals."""
    height = 7
    width = sum(_DOTS_WIDE.get(char, 4) + 1 for char in line) - 1
    mask = Image.new('L', (width, height))
    x = 0
    for char in line:
        wide = _DOTS_WIDE.get(char, 4)
        for y, row in enumerate(_DOTS[char]):
            for column in range(wide):
                if int(row, 16) >> (wide - 1 - column) & 1:
                    mask.putpixel((x + column, y), 255)
        x += wide + 1
    return mask.resize((width * SCALE, height * SCALE), Image.NEAREST), width, height


@lru_cache(maxsize=4)
def _numerals(lines, size_name, room):
    """(large mask, width, height): the lines as white pen strokes on black, SCALE times size.

    They shrink when they would not fit in `room`, such as three digits in the large size.
    """
    if size_name == 'small':
        return _small_numerals(lines[0])
    size = SIZES[size_name]
    width = max(_line_width(line, size) for line in lines)
    height = len(lines) * size.height + (len(lines) - 1) * size.lead
    fit = min(1.0, room[0] / width, room[1] / height)
    size, width, height = Size(*(value * fit for value in size)), width * fit, height * fit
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
    """Draws lines of numerals, and weather, into pictures."""

    def __init__(self, style='glass', size='medium', presence=0.7):
        self.style = style
        self.size = size
        self.presence = presence
        self._masks = None
        self._tint = None

    def draw(self, image, lines, place='bottom_right', now=0.0, fade=1.0, weather='none', reserve=0):
        """The picture with `lines` in it.

        `place` is a corner or 'drift'. `fade` from 0 to 1 brings everything in and out.
        `reserve` rows at the bottom are kept clear for the progress bar and scrolling text.
        """
        if fade <= 0 or not lines:
            return image
        image = image.convert('RGB')
        amount = self.presence * min(1.0, fade)
        self._follow_color(image)
        stroke, near, edge = self._placed(tuple(lines), image.size, place, now, reserve)
        if weather in ('sun', 'moon'):
            image = self._glow(image, weather, 'left' in place, now, amount)
        image = self._light(image, stroke, near, edge, amount, min(1.0, fade))
        if weather in ('rain', 'snow'):
            image = self._falling(image, weather == 'snow', stroke, now, amount)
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

    def _glow(self, image, weather, from_right, now, amount):
        """Sun or moonlight from the corner across from the numerals, breathing slowly."""
        size = image.size
        x = size[0] if from_right else 0
        reach = (0.95 if weather == 'sun' else 0.7) * size[0] * (1 + 0.06 * math.sin(now * 0.5))
        color = (255, 176, 64) if weather == 'sun' else (150, 180, 255)
        light = _corner_light(size, x).point([int(max(0.0, 1 - i / 255.0 * 1.5 * size[0] / reach) ** 1.6 * 255)
                                              for i in range(256)])
        glow = Image.merge('RGB', [light.point(_scaled(c / 255.0 * 0.75 * amount)) for c in color])
        return ImageChops.screen(image, glow)

    def _falling(self, image, snow, stroke, now, amount):
        """Rain or snow over the picture. Snow settles on larger numerals."""
        width, height = image.size
        air = Image.new('L', image.size)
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
        if snow and self.size != 'small':  # it would fill in small numerals
            bare = ImageChops.subtract(stroke, ImageChops.offset(stroke, 0, 1))  # tops of the strokes
            air = ImageChops.lighter(air, bare.point(_scaled(1.3)))
            air = ImageChops.lighter(air, ImageChops.offset(bare, 0, -1).point(_scaled(0.75)))
        cover = Image.new('RGB', image.size, (235, 242, 255) if snow else (150, 190, 235))
        return Image.composite(cover, image, air.point(_scaled(0.95 * amount)))

    def _placed(self, lines, size, place, now, reserve):
        room = (size[0] - 2 * MARGIN, size[1] - 2 * MARGIN - max(0, reserve))
        mask, width, height = _numerals(lines, self.size, room)
        right = size[0] - width - MARGIN
        bottom = max(MARGIN, size[1] - height - MARGIN - max(0, reserve))
        if place == 'drift':
            x, y = (0.5 - 0.5 * math.cos(2 * math.pi * now / s) for s in DRIFT_SECONDS)
            x, y = MARGIN + x * (right - MARGIN), MARGIN + y * (bottom - MARGIN)
        else:
            x, y = (MARGIN if 'left' in place else right), (MARGIN if 'top' in place else bottom)
        # Drifting by an eighth of an LED looks smooth; small numerals stay sharp only on whole LEDs.
        step = SCALE if self.size == 'small' else 1
        at = tuple(int(round(v * SCALE / step)) * step for v in (x, y))
        key = (lines, size, at, room)
        if self._masks is None or self._masks[0] != key:
            large = Image.new('L', (size[0] * SCALE, size[1] * SCALE))
            large.paste(mask, at)
            stroke = large.resize(size, Image.BOX)
            if self.size == 'small':
                near = stroke.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
            else:
                near = stroke.filter(ImageFilter.GaussianBlur(1.7)).point(_scaled(2.4))
            if self.style == 'outline':
                edge = ImageChops.subtract(stroke.filter(ImageFilter.MaxFilter(3)), stroke)
            else:  # lit from the top left
                edge = ImageChops.subtract(ImageChops.offset(stroke, 1, 1), stroke)
            self._masks = (key, stroke, near, edge)
        return self._masks[1:]

    def _light(self, image, stroke, near, edge, amount, fade):
        def lay(base, top, mask, strength):
            return Image.composite(top, base, mask.point(_scaled(strength)))

        dim = image.point(_scaled(0.30) * 3)
        # The picture seen through frosted glass, lit with its own color.
        frosted = image.filter(ImageFilter.GaussianBlur(1.3))
        lifted = ImageChops.screen(frosted, Image.new('RGB', image.size, tuple(int(t * 0.5) for t in self._tint)))
        if self.size == 'small':  # too fine for glass: brighter, on a dark edge
            bright = ImageChops.screen(frosted, Image.new('RGB', image.size, tuple(int(t * 0.8) for t in self._tint)))
            return lay(lay(image, dim, near, 0.4 * fade + 0.6 * amount), bright, stroke, 0.6 * fade + 0.4 * amount)
        if self.style == 'glass':
            return lay(lay(image, dim, near, 0.85 * amount), lifted, stroke, 0.35 * fade + 0.65 * amount)
        if self.style == 'etched':
            dark = image.point(_scaled(0.16) * 3)
            return lay(lay(image, dark, stroke, 0.3 * fade + 0.7 * amount), lifted, edge, 0.2 * fade + 0.7 * amount)
        return lay(lay(image, dim, near, 0.55 * amount), lifted, edge, 0.3 * fade + 0.7 * amount)


class Forecast(NamedTuple):
    degrees: int
    condition: str = ''
    is_day: bool = True


class Settings(NamedTuple):
    """The [ambient] section of config.toml, brought into range."""
    enabled: bool = False
    when: str = 'always'
    style: str = 'glass'
    size: str = 'medium'
    place: str = 'bottom_right'
    drift_when_idle: bool = True
    presence: float = 0.7
    weather_effects: bool = True
    clock_hours: int = 12
    every_seconds: float = 0.0
    clock_seconds: float = 20.0
    temperature_seconds: float = 8.0
    fade_seconds: float = 1.2


_CHOICES = {'when': ('always', 'idle'), 'style': STYLES,
            'size': tuple(SIZES), 'place': PLACES, 'clock_hours': (12, 24)}
_RANGES = {'presence': (0.1, 1.0), 'every_seconds': (0.0, 86400.0), 'clock_seconds': (5.0, 3600.0), 'temperature_seconds': (4.0, 3600.0),
           'fade_seconds': (0.0, 10.0)}
_MAY_BE_ZERO = ('clock_seconds', 'temperature_seconds')  # 0: not shown at all


def read_settings(section) -> Settings:
    """Anything missing or not understood takes its default."""
    section = section if isinstance(section, dict) else {}
    values = {}
    for key, default in Settings()._asdict().items():
        value = section.get(key, default)
        if key in _CHOICES:
            value = value.strip().lower() if isinstance(value, str) else value
            value = value if value in _CHOICES[key] else default
        elif key in _RANGES:
            low, high = _RANGES[key]
            number = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
            if not number:
                value = default
            elif value > 0 or key not in _MAY_BE_ZERO:
                value = max(low, min(high, float(value)))
            else:
                value = 0.0
        elif not isinstance(value, bool):
            value = default
        values[key] = value
    return Settings(**values)


def weather_effect(forecast: Forecast) -> str:
    return {'clear': 'sun' if forecast.is_day else 'moon', 'partly_cloudy': 'sun' if forecast.is_day else 'moon',
            'rain': 'rain', 'storm': 'rain', 'snow': 'snow'}.get(forecast.condition, 'none')


class _Turn(NamedTuple):
    what: str  # clock, temperature or away
    fade: float
    left: float  # seconds until this changes


class _Moment(NamedTuple):
    lines: tuple
    fade: float
    weather: str
    place: str
    moving: float  # redraws a second that a still picture needs
    steady: float  # seconds until the next fade begins


class AmbientInfo:
    def __init__(self, section=None, forecast: Callable[[], Optional[Forecast]] = lambda: None):
        """`forecast` returns the weather now, or None while it is not known."""
        self.settings = read_settings(section)
        self._forecast = forecast
        self._started = None  # when the first visit began
        self._drawing = Ambient(self.settings.style, self.settings.size, self.settings.presence)

    def shown(self, idle: bool) -> bool:
        return self.settings.enabled and (idle or self.settings.when == 'always')

    def draw(self, image, idle: bool, reserve: int = 0, now: Optional[float] = None):
        now = time.time() if now is None else now
        moment = self._moment(idle, now)
        if moment is None:
            return image
        return self._drawing.draw(image, moment.lines, moment.place, now, moment.fade, moment.weather, reserve)

    def still_until(self, idle: bool, now: Optional[float] = None) -> float:
        """Seconds until a picture that does not move by itself has to be drawn again."""
        now = time.time() if now is None else now
        moment = self._moment(idle, now)
        next_minute = 60.0 - now % 60.0
        if moment is None:
            turn = self._turn(now, self._forecast_if_needed()) if self.shown(idle) else None
            return max(0.05, min(5.0, turn.left)) if turn else 5.0
        if moment.moving:
            return 1.0 / moment.moving
        return max(0.05, min(next_minute, moment.steady))

    def _forecast_if_needed(self) -> Optional[Forecast]:
        return self._forecast() if self.settings.temperature_seconds else None

    def _turn(self, now, forecast) -> Optional[_Turn]:
        """What has its turn now, or None when there is nothing to show at all."""
        s = self.settings
        turns = []
        if s.clock_seconds:
            turns.append(('clock', s.clock_seconds))
        if s.temperature_seconds and forecast:
            turns.append(('temperature', s.temperature_seconds))
        if not turns:
            return None
        length = sum(seconds for _, seconds in turns)
        if s.every_seconds > length:
            # Counted from the first picture, so that a change of settings shows at once.
            if self._started is None:
                self._started = now
            at = (now - self._started) % s.every_seconds
            if at >= length:
                return _Turn('away', 0.0, s.every_seconds - at)
        elif len(turns) == 1:
            return _Turn(turns[0][0], 1.0, 5.0)  # always there; a forecast may still arrive
        else:
            at = now % length
        for what, seconds in turns:
            if at < seconds:
                break
            at -= seconds
        left = max(0.0, seconds - at)
        fading = min(s.fade_seconds, 0.4 * seconds)  # a short turn is still fully visible for a while
        fade = min(1.0, at / fading, left / fading) if fading else 1.0
        return _Turn(what, fade * fade * (3 - 2 * fade), left if fade < 1 else left - fading)

    def _moment(self, idle, now) -> Optional[_Moment]:
        s = self.settings
        if not self.shown(idle):
            return None
        forecast = self._forecast_if_needed()
        turn = self._turn(now, forecast)
        if turn is None or turn.what == 'away':
            return None
        weather = 'none'
        if turn.what == 'temperature':
            lines = ('%d\u00b0' % forecast.degrees,)
            weather = weather_effect(forecast) if s.weather_effects else 'none'
        else:
            lines = self._clock(now)
        place = 'drift' if idle and s.drift_when_idle else s.place
        moving = 15.0 if turn.fade < 1 or weather in ('rain', 'snow') else 4.0 if place == 'drift' or weather != 'none' else 0.0
        return _Moment(lines, turn.fade, weather, place, moving, turn.left)

    def _clock(self, now):
        when = time.localtime(now)
        hour = '%02d' % when.tm_hour if self.settings.clock_hours == 24 else str(when.tm_hour % 12 or 12)
        minute = '%02d' % when.tm_min
        return ('%s:%s' % (hour, minute),) if self.settings.size == 'small' else (hour, minute)
