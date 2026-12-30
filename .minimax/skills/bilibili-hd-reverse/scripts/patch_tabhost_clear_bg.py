#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Let the capsule background (TabHost android:background) show through the tab container.

com.bilibili.lib.homepage.widget.TabHost$M() (normal mode without Garb) paints its inner
container (R.id.container) opaque white (R.color.Wh0), which covers the frosted capsule
background + hairline stroke set on TabHost (HD layout) and makes the capsule invisible on
white pages. Clear it to transparent (0) ONLY when the TabHost itself has a background
drawable (true for res/layout/bili_app_fragment_main_hd.xml capsule; false for the phone
layout bili_app_fragment_main.xml which relies on the white container), so the phone layout
keeps its original look.

Usage: python3 scripts/patch_tabhost_clear_bg.py [apktool_out_dir]
Idempotent.
"""
import os, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else 'work/apktool-out'
P = os.path.join(ROOT, 'smali_classes7/com/bilibili/lib/homepage/widget/TabHost.smali')
MARK = 'bili-capsule-clear-unit-bg'

s = open(P, encoding='utf-8').read()
if MARK in s:
    print('SKIP (already applied)')
    sys.exit(0)

start = s.find('.method public M()V')
assert start != -1
end = s.find('.end method', start)
assert end != -1
body = s[start:end]
assert '.locals 3' in body, body[:120]

old = '''    move-result v1

    .line 36
    invoke-virtual {v0, v1}, Landroid/view/View;->setBackgroundColor(I)V'''
assert body.count(old) == 1, body.count(old)
new = '''    move-result v1

    # ''' + MARK + ''': clear opaque Wh0 only when TabHost has its own background (HD capsule)
    invoke-virtual {p0}, Landroid/view/View;->getBackground()Landroid/graphics/drawable/Drawable;

    move-result-object v1

    if-eqz v1, :cond_capsule_keep_wh0

    const/4 v1, 0x0

    goto :goto_capsule_set_bg

    :cond_capsule_keep_wh0
    invoke-virtual {p0}, Landroid/view/View;->getContext()Landroid/content/Context;

    move-result-object v1

    sget v2, Lcom/bilibili/lib/theme/R$color;->Wh0:I

    invoke-static {v1, v2}, Landroidx/core/content/ContextCompat;->getColor(Landroid/content/Context;I)I

    move-result v1

    :goto_capsule_set_bg
    .line 36
    invoke-virtual {v0, v1}, Landroid/view/View;->setBackgroundColor(I)V'''
body2 = body.replace(old, new)
s = s[:start] + body2 + s[end:]
open(P, 'w', encoding='utf-8').write(s)
print('PATCHED', P)
