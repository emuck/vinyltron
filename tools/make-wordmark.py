#!/usr/bin/env python3
"""Draw text as LED dots from the panel's own bitmap font (assets/fonts/spleen-5x8.bdf).

Rewrites the marked blocks of index.html in place:  <!--wm:NAME:begin--> ... <!--wm:NAME:end-->
where NAME is hero or nav. Run it again after changing the text or colours below.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
BLOCKS = {
    'hero': dict(text='VINYLTRON', pad_x=3, pad_y=3, label='Vinyltron', css='wm wm-hero'),
    'nav': dict(text='VINYLTRON', pad_x=1, pad_y=1, label='Vinyltron', css='wm wm-nav'),
}


def load_font(path):
    glyphs, cur, rows = {}, None, None
    ascent = 7
    for line in path.read_text().splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == 'FONT_ASCENT':
            ascent = int(parts[1])
        elif parts[0] == 'STARTCHAR':
            cur = {}
        elif cur is not None and parts[0] in ('ENCODING', 'DWIDTH'):
            cur[parts[0]] = int(parts[1])
        elif cur is not None and parts[0] == 'BBX':
            cur['bbx'] = tuple(int(v) for v in parts[1:5])
        elif parts[0] == 'BITMAP':
            rows = []
        elif parts[0] == 'ENDCHAR':
            cur['rows'] = rows
            glyphs[cur['ENCODING']] = cur
            cur, rows = None, None
        elif rows is not None:
            rows.append(parts[0])
    return glyphs, ascent


def lit_pixels(text, glyphs, ascent):
    pixels, x = set(), 0
    for ch in text:
        g = glyphs[ord(ch)]
        w, h, xoff, yoff = g['bbx']
        for r, hexrow in enumerate(g['rows']):
            bits = bin(int(hexrow, 16))[2:].zfill(len(hexrow) * 4)
            for c, bit in enumerate(bits[:w]):
                if bit == '1':
                    pixels.add((x + xoff + c, ascent - yoff - h + r))
        x += g['DWIDTH']
    return pixels, x - 1  # the last letter's trailing gap is not part of the word


def svg(text, pad_x, pad_y, label, css):
    glyphs, ascent = load_font(ROOT / 'assets/fonts/spleen-5x8.bdf')
    lit, width = lit_pixels(text, glyphs, ascent)
    top = min(y for _, y in lit)
    bottom = max(y for _, y in lit)
    lit = {(x, y - top) for x, y in lit}
    height = bottom - top + 1
    cols, rows = width + 2 * pad_x, height + 2 * pad_y
    out = ['<svg class="%s" viewBox="0 0 %d %d" role="img" aria-label="%s" focusable="false">'
           % (css, cols, rows, label), '<g class="off">']
    for y in range(rows):
        for x in range(cols):
            if (x - pad_x, y - pad_y) not in lit:
                out.append('<circle cx="%.1f" cy="%.1f" r=".36"/>' % (x + .5, y + .5))
    out.append('</g><g class="on">')
    for x, y in sorted(lit, key=lambda p: (p[1], p[0])):
        out.append('<circle cx="%.1f" cy="%.1f" r=".44"/>' % (x + pad_x + .5, y + pad_y + .5))
    out.append('</g></svg>')
    return ''.join(out)


def main():
    page = ROOT / 'index.html'
    html = page.read_text()
    for name, spec in BLOCKS.items():
        pattern = re.compile(r'(<!--wm:%s:begin-->).*?(<!--wm:%s:end-->)' % (name, name), re.S)
        if not pattern.search(html):
            raise SystemExit('marker for %s not found in index.html' % name)
        html = pattern.sub(lambda m: m.group(1) + svg(**spec) + m.group(2), html)
    page.write_text(html)


if __name__ == '__main__':
    main()
