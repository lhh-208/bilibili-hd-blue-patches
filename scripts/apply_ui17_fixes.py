#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ui17: 横屏下屏幕下方 1/5 区域（y >= 屏高*0.8）手势只交给播放器进度条，不被简介侧滑拦截。"""
import os, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARK = 'hdUi17BottomQuarterSeek'
REL = 'scripts/java/tv/danmaku/bilibilihd/ui/HDIntroSwipeHelper.java'
BACKUP = os.path.join(ROOT, 'work', 'orig_ui17_backup')

p = os.path.join(ROOT, REL)
with open(p, encoding='utf-8') as f:
    s = f.read()

if 'hdWinH * 0.8f' in s and MARK in s:
    print('SKIP [ui17] bottom 1/5 swipe-to-seek bypass already applied (0.8f)')
    sys.exit(0)

if MARK in s and 'hdWinH * 0.75f' in s:
    s_new = s.replace('// hdUi17BottomQuarterSeek: bottom 1/4 of screen belongs exclusively to player progress/seek.',
                      '// hdUi17BottomQuarterSeek: bottom 1/5 of screen belongs exclusively to player progress/seek.')
    s_new = s_new.replace('ev.getY() >= hdWinH * 0.75f', 'ev.getY() >= hdWinH * 0.8f')
    s_new = s_new.replace('swipe skip bottom quarter y=', 'swipe skip bottom 1/5 y=')
    assert 'hdWinH * 0.8f' in s_new
    with open(p, 'w', encoding='utf-8') as f:
        f.write(s_new)
    print('UPGRADED [ui17] bottom threshold from 1/4 to 1/5 (0.8f)')
    sys.exit(0)

ANCHOR = '''        if (action == MotionEvent.ACTION_DOWN) {
            cancelFlush();
            discardHeld();
            triggered = false;
            tracking = false;
            panelDir = false;
'''
INSERT = ANCHOR + '''
            // hdUi17BottomQuarterSeek: bottom 1/5 of screen belongs exclusively to player progress/seek.
            float hdWinH = activity.getWindow().getDecorView().getHeight();
            if (hdWinH <= 0) {
                hdWinH = activity.getResources().getDisplayMetrics().heightPixels;
            }
            if (hdWinH > 0 && ev.getY() >= hdWinH * 0.8f) {
                HDResponsiveUi.dbg("swipe skip bottom 1/5 y=" + ev.getY() + " h=" + hdWinH);
                return false;
            }
'''
if s.count(ANCHOR) != 1:
    raise SystemExit('FAIL [ui17] ACTION_DOWN anchor matched ' + str(s.count(ANCHOR)) + ' times')

os.makedirs(BACKUP, exist_ok=True)
bak = os.path.join(BACKUP, 'HDIntroSwipeHelper.java')
if not os.path.exists(bak):
    shutil.copy2(p, bak)

with open(p, 'w', encoding='utf-8') as f:
    f.write(s.replace(ANCHOR, INSERT, 1))
print('APPLIED [ui17] bottom 1/5 touch bypass added to HDIntroSwipeHelper')
