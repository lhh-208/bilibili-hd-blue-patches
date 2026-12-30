#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Recolor pink palette entries in indexed-color PNG resources."""
import sys, os, struct, zlib, colorsys, glob
TARGET_HUE = 198.0
def is_pink(r,g,b):
    h,l,s = colorsys.rgb_to_hls(r/255,g/255,b/255)
    H,S,L = h*360, s*100, l*100
    return S>=12 and 3<=L<=99 and 327<=H<=352
def conv(r,g,b):
    h,l,s = colorsys.rgb_to_hls(r/255,g/255,b/255)
    nr,ng,nb = colorsys.hls_to_rgb(TARGET_HUE/360.0, l, s)
    return round(nr*255), round(ng*255), round(nb*255)
def chunks(d):
    pos=8
    while pos < len(d):
        ln = struct.unpack('>I', d[pos:pos+4])[0]
        typ = d[pos+4:pos+8]; data = d[pos+8:pos+8+ln]; crc = d[pos+8+ln:pos+12+ln]
        yield typ, data, crc
        pos += 12+ln
def scan(path):
    d=open(path,'rb').read()
    if d[:8] != b'\x89PNG\r\n\x1a\n': return None
    ihdr=None; plte=None
    for typ,data,crc in chunks(d):
        if typ==b'IHDR': ihdr=struct.unpack('>IIBBBBB', data)
        if typ==b'PLTE': plte=data
    if ihdr is None: return None
    w,h,bd,ct,_,_,_ = ihdr
    return w,h,bd,ct,plte
mode = sys.argv[1]
paths = []
for p in sys.argv[2:]:
    if os.path.isdir(p):
        paths += glob.glob(os.path.join(p,'**','*.png'), recursive=True)
    else: paths.append(p)
for path in paths:
    info = scan(path)
    if not info: continue
    w,h,bd,ct,plte = info
    if ct != 3 or not plte: continue
    n = len(plte)//3
    hits=[]
    for i in range(n):
        r,g,b = plte[i*3], plte[i*3+1], plte[i*3+2]
        if is_pink(r,g,b):
            nr,ng,nb = conv(r,g,b)
            hits.append((i,(r,g,b),(nr,ng,nb)))
    if not hits: continue
    print(('APPLY ' if mode=='apply' else 'SCAN ') + path, '%dx%d pal=%d hits=%d' % (w,h,n,len(hits)))
    if mode == 'apply':
        d = bytearray(open(path,'rb').read())
        # locate PLTE chunk in raw bytes
        pos=8
        while pos < len(d):
            ln = struct.unpack('>I', bytes(d[pos:pos+4]))[0]
            typ = bytes(d[pos+4:pos+8])
            if typ == b'PLTE':
                pdata = bytearray(d[pos+8:pos+8+ln])
                for i,oldc,newc in hits:
                    pdata[i*3:i*3+3] = bytes(newc)
                # recompute crc
                crc = zlib.crc32(b'PLTE' + bytes(pdata)) & 0xffffffff
                d[pos:pos+8+ln+4] = struct.pack('>I', ln) + b'PLTE' + bytes(pdata) + struct.pack('>I', crc)
                break
            pos += 12+ln
        open(path,'wb').write(bytes(d))
        for i,o,nn in hits[:5]:
            print('   idx',i,'%02x%02x%02x'%o,'->','%02x%02x%02x'%nn)
