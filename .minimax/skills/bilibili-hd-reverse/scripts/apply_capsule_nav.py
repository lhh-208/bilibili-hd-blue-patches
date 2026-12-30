#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apply the floating frosted-glass capsule bottom navigation patch to apktool-out XML.

Usage: python3 scripts/apply_capsule_nav.py [apktool_out_dir]
Idempotent: every replacement checks whether already applied.
"""
import os, sys
ROOT = sys.argv[1] if len(sys.argv) > 1 else 'work/apktool-out'
RES = os.path.join(ROOT, 'res')

def patch(rel, old, new):
    p = os.path.join(RES, rel)
    s = open(p, encoding='utf-8').read()
    if new in s:
        print('SKIP (already applied)', rel)
        return
    c = s.count(old)
    assert c == 1, (rel, c, old[:80])
    open(p, 'w', encoding='utf-8').write(s.replace(old, new))
    print('PATCHED', rel)

# 1) main HD fragment: content fills to bottom, capsule floats centered above bottom edge
patch('layout/bili_app_fragment_main_hd.xml',
      'android:layout_marginTop="@dimen/dimen_24dp" android:layout_marginBottom="@dimen/hd_dimens_dp_46"',
      'android:layout_marginTop="@dimen/dimen_24dp" android:layout_marginBottom="0.0dp"')
patch('layout/bili_app_fragment_main_hd.xml',
      'android:id="@id/bottom_fl" android:background="@color/Wh0" android:layout_width="match_parent" android:layout_height="wrap_content"',
      'android:id="@id/bottom_fl" android:background="@android:color/transparent" android:clipChildren="false" android:clipToPadding="false" android:layout_width="wrap_content" android:layout_height="wrap_content" android:layout_marginBottom="12.0dp"')
patch('layout/bili_app_fragment_main_hd.xml',
      'android:layout_gravity="center_horizontal" android:id="@id/bottom_navigation" android:layout_width="480.0dp" android:layout_height="50.0dp"',
      'android:layout_gravity="center" android:id="@id/bottom_navigation" android:background="@drawable/bili_nav_capsule_bg" android:clipToOutline="true" android:elevation="10.0dp" android:layout_width="300.0dp" android:layout_height="52.0dp"')
patch('layout/bili_app_fragment_main_hd.xml',
      '<com.bilibili.magicasakura.widgets.TintView android:background="@color/Ga2" android:layout_width="match_parent" android:layout_height="1.0px" />',
      '<com.bilibili.magicasakura.widgets.TintView android:background="@color/Ga2" android:visibility="gone" android:layout_width="match_parent" android:layout_height="1.0px" />')
# 1b) frosted-glass backdrop: real blur of @id/content drawn underneath the translucent capsule
patch('layout/bili_app_fragment_main_hd.xml',
      '<com.bilibili.lib.homepage.widget.TabHost android:layout_gravity="center" android:id="@id/bottom_navigation"',
      '<tv.danmaku.bilibilihd.ui.widget.NavCapsuleBlurView android:id="@+id/bili_nav_blur" android:layout_gravity="center" android:clickable="false" android:focusable="false" android:importantForAccessibility="no" android:elevation="0.0dp" android:layout_width="300.0dp" android:layout_height="52.0dp" />\n        <com.bilibili.lib.homepage.widget.TabHost android:layout_gravity="center" android:id="@id/bottom_navigation"')

# 2) TabHost internal layout: hide top divider + garb background image, container fills 52dp pill
patch('layout/bili_app_layout_tab_host.xml',
      '<ImageView android:layout_gravity="bottom" android:id="@id/tab_background" android:layout_width="match_parent"',
      '<ImageView android:layout_gravity="bottom" android:id="@id/tab_background" android:visibility="gone" android:layout_width="match_parent"')
patch('layout/bili_app_layout_tab_host.xml',
      '<com.bilibili.magicasakura.widgets.TintView android:id="@id/bottom_tab_divider" android:background="@color/Ga2" android:layout_width="match_parent" android:layout_height="0.5dp" />',
      '<com.bilibili.magicasakura.widgets.TintView android:id="@id/bottom_tab_divider" android:background="@color/Ga2" android:visibility="gone" android:layout_width="match_parent" android:layout_height="0.5dp" />')
patch('layout/bili_app_layout_tab_host.xml',
      'android:minHeight="@dimen/bottom_navigation_height"',
      'android:minHeight="52.0dp"')

# 3) bottom padding so list endings can scroll above the floating capsule (and content slides behind it)
patch('layout/bili_app_fragment_hd_main_pager_refresh_recycler.xml',
      'android:paddingLeft="12.0dp" android:paddingRight="12.0dp" android:scrollbars="vertical"',
      'android:paddingLeft="12.0dp" android:paddingRight="12.0dp" android:paddingBottom="80.0dp" android:clipToPadding="false" android:scrollbars="vertical"')
patch('layout/bili_app_layout_recyclerview.xml',
      'android:id="@id/recycler" android:scrollbars="vertical"',
      'android:id="@id/recycler" android:paddingBottom="80.0dp" android:clipToPadding="false" android:scrollbars="vertical"')
# 4) capsule background drawable + day/night colours (idempotent)
DRAWABLE = '''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android"
    android:shape="rectangle">
    <corners android:radius="26dp" />
    <gradient
        android:angle="270"
        android:endColor="@color/bili_nav_capsule_bg_bottom"
        android:startColor="@color/bili_nav_capsule_bg_top"
        android:type="linear" />
    <stroke
        android:width="1dp"
        android:color="@color/bili_nav_capsule_stroke" />
</shape>
'''
dp = os.path.join(RES, 'drawable', 'bili_nav_capsule_bg.xml')
if os.path.exists(dp) and open(dp, encoding='utf-8').read() == DRAWABLE:
    print('SKIP drawable (already exists)', dp)
else:
    os.makedirs(os.path.dirname(dp), exist_ok=True)
    open(dp, 'w', encoding='utf-8').write(DRAWABLE)
    print('WROTE drawable', dp)

COLORS = {
    # 第十一轮：降低胶囊渐变底色 alpha，让底层 NavCapsuleBlurView 的实时模糊透出（毛玻璃）
    'values/colors.xml': {
        'bili_nav_capsule_bg_top': '#A6FFFFFF',
        'bili_nav_capsule_bg_bottom': '#73FFFFFF',
        'bili_nav_capsule_stroke': '#24000000',
    },
    'values-night/colors.xml': {
        'bili_nav_capsule_bg_top': '#B3262830',
        'bili_nav_capsule_bg_bottom': '#80191B21',
        'bili_nav_capsule_stroke': '#33FFFFFF',
    },
}

import re

def ensure_colors(rel, colors):
    p = os.path.join(RES, rel)
    s = open(p, encoding='utf-8').read()
    changed = False
    for name, value in colors.items():
        if ('<color name="%s">' % name) in s:
            s2 = re.sub(r'(<color name="%s">)[^<]*(</color>)' % name, r'\g<1>%s\g<2>' % value, s)
        else:
            assert s.count('</resources>') == 1, rel
            s2 = s.replace('</resources>', '    <color name="%s">%s</color>\n</resources>' % (name, value))
        if s2 != s:
            s = s2
            changed = True
    if changed:
        open(p, 'w', encoding='utf-8').write(s)
        print('COLORS UPDATED', rel)
    else:
        print('SKIP colors (already set)', rel)

for _rel, _colors in COLORS.items():
    ensure_colors(_rel, _colors)
print('done')
