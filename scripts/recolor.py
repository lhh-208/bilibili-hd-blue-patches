#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Recolor Bilibili pink theme -> Bilibili blue (#00AEEC hue family).

Rules:
  * Parse every hex color literal in decoded res/**/*.xml and pink 0xff****** constants in
    selected smali files (Compose theme palettes + 3 business files).
  * A color is "pink family" when HSL: S>=12, 3<=L<=99 and
      327 <= H <= 352                       (rose/pink band, excludes coral/reds >= 352 and magentas < 327)
      or resource name matches pink/Pi<number> and (H>=320 or H<=10).
  * Excluded explicitly: Material error reds b00020 / cf6679.
  * Converted color keeps alpha, saturation and lightness, hue moves to 198 deg (Bilibili blue ~199).
"""
import os, re, sys, glob, json, colorsys

ROOT = sys.argv[1]
DRY = "--dry" in sys.argv
TARGET_HUE = 198.0
EXCLUDE_HEX = {"b00020", "cf6679"}
PINK_NAME_RE = re.compile(r'(?i)pink|^pi\d')

HEX_RE = re.compile(r'#([0-9a-fA-F]{8}|[0-9a-fA-F]{6})(?![0-9a-fA-F])')
COLOR_ENTRY_RE = re.compile(r'(<color name="([^"]+)">)(#[0-9a-fA-F]{6,8})(</color>)')
SMALI_HEX_RE = re.compile(r'0xff([0-9a-fA-F]{6})')

def parse_hex(hx):
    if len(hx) == 8:
        return int(hx[0:2],16), int(hx[2:4],16), int(hx[4:6],16), int(hx[6:8],16)
    return 255, int(hx[0:2],16), int(hx[2:4],16), int(hx[4:6],16)

def is_pink(hx, name=None):
    hx = hx.lower()
    if hx in EXCLUDE_HEX: return False
    a,r,g,b = parse_hex(hx)
    h,l,s = colorsys.rgb_to_hls(r/255, g/255, b/255)
    H,S,L = h*360, s*100, l*100
    if S < 12 or L < 3 or L > 99: return False
    if 327.0 <= H <= 352.0: return True
    if name and PINK_NAME_RE.search(name) and (H >= 320.0 or H <= 10.0): return True
    return False

def convert(hx):
    hx = hx.lower()
    a,r,g,b = parse_hex(hx)
    h,l,s = colorsys.rgb_to_hls(r/255, g/255, b/255)
    nr,ng,nb = colorsys.hls_to_rgb(TARGET_HUE/360.0, l, s)
    a2,r2,g2,b2 = a, round(nr*255), round(ng*255), round(nb*255)
    if len(hx) == 6:
        return f"{r2:02x}{g2:02x}{b2:02x}"
    return f"{a2:02x}{r2:02x}{g2:02x}{b2:02x}"

report = {"mapping": {}, "files": [], "smali_files": []}
def map_color(hx, name=None):
    hx = hx.lstrip("#")
    if not is_pink(hx, name): return None
    new = convert(hx)
    key = hx.lower()
    report["mapping"].setdefault(key, {"new": new, "names": []})
    if name and name not in report["mapping"][key]["names"]:
        report["mapping"][key]["names"].append(name)
    return new

# ---------- XML resources ----------
res_root = os.path.join(ROOT, "res")
xml_files = []
for dirpath, _, files in os.walk(res_root):
    for f in files:
        if f.endswith(".xml"):
            xml_files.append(os.path.join(dirpath, f))
xml_files.sort()

for p in xml_files:
    rel = os.path.relpath(p, ROOT)
    if rel.endswith("public.xml") or rel.endswith("ids.xml") or rel.endswith("attrs.xml"):
        continue
    txt = open(p, encoding="utf-8").read()
    orig = txt
    is_colors = os.path.basename(p) == "colors.xml" and "/values" in p
    cnt = [0]

    if is_colors:
        def repl_entry(m):
            name, hx = m.group(2), m.group(3)
            new = map_color(hx, name)
            if new is None: return m.group(0)
            cnt[0] += 1
            return f"{m.group(1)}#{new}{m.group(4)}"
        txt = COLOR_ENTRY_RE.sub(repl_entry, txt)
    else:
        def repl_hex(m):
            hx = m.group(1)
            new = map_color(hx)
            if new is None: return m.group(0)
            cnt[0] += 1
            return "#" + new
        txt = HEX_RE.sub(repl_hex, txt)

    if txt != orig and not DRY:
        open(p, "w", encoding="utf-8").write(txt)
    if txt != orig:
        report["files"].append({"file": rel, "changes": cnt[0]})

# ---------- smali ----------
smali_targets = []
for sd in sorted(glob.glob(os.path.join(ROOT, "smali*"))):
    theme_dir = os.path.join(sd, "com/bilibili/compose/theme")
    if os.path.isdir(theme_dir):
        smali_targets += glob.glob(os.path.join(theme_dir, "*.smali"))
extra_smali = [
    "smali_classes24/com/bilibili/bililive/compose/danmakuvote/DanmakuVoteCardViewKt.smali",
    "smali_classes24/com/bilibili/bililive/compose/danmakuvote/DanmakuVoteComposeViewKt$LiveDanmakuVoteRightView$1$1$1.smali",
    "smali_classes24/com/bilibili/bililive/compose/wishlist/BlinkWishlistCardViewKt$BlinkWishlistCard$$inlined$ConstraintLayout$2.smali",
]
for rel in extra_smali:
    p = os.path.join(ROOT, rel)
    if os.path.exists(p): smali_targets.append(p)

for p in smali_targets:
    rel = os.path.relpath(p, ROOT)
    txt = open(p, encoding="utf-8").read()
    orig = txt
    scnt = [0]
    def repl_smali(m):
        hx6 = m.group(1).lower()
        full8 = "ff" + hx6
        if not is_pink(full8): return m.group(0)
        new8 = convert(full8)
        scnt[0] += 1
        report["mapping"].setdefault(full8, {"new": new8, "names": []})
        return "0x" + (new8 if len(new8) == 8 else "ff" + new8)
    txt = SMALI_HEX_RE.sub(repl_smali, txt)
    if txt != orig and not DRY:
        open(p, "w", encoding="utf-8").write(txt)
    if txt != orig:
        report["smali_files"].append({"file": rel, "changes": scnt[0]})

out_json = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "work", "recolor-report.json")
json.dump(report, open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
total_xml = sum(x["changes"] for x in report["files"])
total_smali = sum(x["changes"] for x in report["smali_files"])
print(f"pink->blue: xml files={len(report['files'])} changes={total_xml}; smali files={len(report['smali_files'])} changes={total_smali}; distinct colors={len(report['mapping'])}")
for r in report["smali_files"]: print("  smali:", r)
print("sample mapping:")
for k in ["ffff6699", "fffb7299", "ffd44e7d", "ffffecf1", "ff26161c", "fffae9ef", "ff3f0723"]:
    if k in report["mapping"]: print(f"  #{k} -> #{report['mapping'][k]['new']}")
