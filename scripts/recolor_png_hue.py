#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hue-shift pink pixels to Bilibili blue (H=198) in truecolor/indexed PNG assets (icons, logos).

Usage (needs Pillow, e.g. Xcode's /usr/bin/python3):
    /usr/bin/python3 scripts/recolor_png_hue.py <png files...>
Idempotent: already-blue pixels (H=198) are not matched again.
"""
import sys, colorsys
from PIL import Image

TARGET_HUE = 198.0 / 360.0
def is_pink(r, g, b):
    h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
    H = h * 360.0
    return s >= 0.12 and 0.03 <= l <= 0.99 and 320.0 <= H <= 355.0
def conv(r, g, b):
    h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
    nr, ng, nb = colorsys.hls_to_rgb(TARGET_HUE, l, s)
    return round(nr * 255), round(ng * 255), round(nb * 255)

total = 0
for path in sys.argv[1:]:
    im = Image.open(path)
    rgba = im.convert('RGBA')
    px = rgba.load()
    w, h = rgba.size
    changed = 0
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            if is_pink(r, g, b):
                nr, ng, nb = conv(r, g, b)
                px[x, y] = (nr, ng, nb, a)
                changed += 1
    if changed:
        out_mode = 'RGBA' if im.mode in ('RGBA', 'LA') or (im.mode == 'P' and 'transparency' in im.info) else 'RGB'
        out = rgba if out_mode == 'RGBA' else rgba.convert('RGB')
        out.save(path, optimize=True)
        total += 1
    print(('APPLY ' if changed else 'SKIP  ') + path, 'changed=%d' % changed)
print('files changed:', total)
