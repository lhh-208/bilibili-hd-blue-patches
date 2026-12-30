#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Recolor pink ARGB constants inside smali color-table classes (e.g. o81/c.smali)."""
import re, colorsys, sys
TARGET_HUE = 198.0
pat = re.compile(r'(const(?:/16)?\s+(?:v\d+|p\d+),\s*)(-?0x[0-9a-fA-F]+)')
def is_pink(v):
    a=(v>>24)&0xff; r=(v>>16)&0xff; g=(v>>8)&0xff; b=v&0xff
    h,l,s = colorsys.rgb_to_hls(r/255, g/255, b/255)
    H,S,L = h*360, s*100, l*100
    return S>=12 and 3<=L<=99 and 327<=H<=352
def conv(v):
    a=(v>>24)&0xff; r=(v>>16)&0xff; g=(v>>8)&0xff; b=v&0xff
    h,l,s = colorsys.rgb_to_hls(r/255, g/255, b/255)
    nr,ng,nb = colorsys.hls_to_rgb(TARGET_HUE/360.0, l, s)
    return (a<<24)|(round(nr*255)<<16)|(round(ng*255)<<8)|round(nb*255)
def signed_hex(v):
    if v >= 0x80000000:
        return '-0x%x' % (0x100000000 - v)
    return '0x%x' % v
total = 0
for path in sys.argv[1:]:
    txt = open(path, encoding='utf-8').read()
    def repl(m):
        global total
        lit = m.group(2)
        try: v = int(lit, 16) & 0xffffffff
        except ValueError: return m.group(0)
        if not is_pink(v): return m.group(0)
        nv = conv(v)
        if nv == v: return m.group(0)
        total += 1
        print('%s: %s (%08x) -> %s (%08x)' % (path.split('/')[-1], lit, v, signed_hex(nv), nv))
        return m.group(1) + signed_hex(nv)
    new = pat.sub(repl, txt)
    if new != txt:
        open(path, 'w', encoding='utf-8').write(new)
print('total replaced', total)
