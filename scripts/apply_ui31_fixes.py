#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui31: 「我的」页侧栏收起按钮贴回卡片右缘（不再单独占一列）。

问题：竖屏夜间模式下，侧栏卡片右缘（12dp+220dp=232dp）与内容区左起（mineContentPadDp=280dp）
之间存在 48dp 的 bili_mine_page_bg(#0A0B0C) 竖列，收起按钮（toRightOf 卡片 + marginLeft 4dp）
悬在这条竖列里，看起来像按钮单独占了一列，且与内容区(#17181A)背景色不一致、割裂。

修法：
  1) res/layout/bili_app_fragment_hd_mine.xml：按钮由 layout_toRightOf + marginLeft=4dp 改为
     layout_alignRight="@id/hd_home_user_center"（右缘与卡片右边框齐平、贴边叠在卡片内），
     elevation 8dp -> 12dp（高于卡片 10dp，避免被卡片盖住）；
  2) HDUiOrientationHelper.mineContentPadDp 竖屏 280.0f -> 244.0f（12 + 220 + 12，与横屏
     324.0f = 12 + 300 + 12 一致）：内容区只保留 12dp 间隙（与卡片左 12dp 边距一致），
     不再为按钮留出 48dp 竖列；
  3) 收起动画沿用 HdMineSidebarController 原逻辑：收起时按钮 translationX = -(getLeft()-8px)
     落到屏幕左缘 8px 处显示「展开」，展开复位 0；贴卡片后 getLeft 变小但公式仍成立。

幂等：按标记 hdUi31ChipOnCardEdge / hdUi31CompactMinePad 判断；首次运行备份到 work/orig_ui31_backup/。
"""
import io
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'work', 'apktool-out')
BACKUP = os.path.join(ROOT, 'work', 'orig_ui31_backup')
PREFIX = '[ui31] '

REL_LAYOUT = 'res/layout/bili_app_fragment_hd_mine.xml'
REL_HELPER = 'smali_classes16/tv/danmaku/bilibilihd/ui/HDUiOrientationHelper.smali'

LAYOUT_MARK = 'hdUi31ChipOnCardEdge'
HELPER_MARK = 'hdUi31CompactMinePad'

LAYOUT_LINE_OLD = '<TextView android:textSize="12.0sp" android:textColor="#FFFFFFFF" android:gravity="center" android:elevation="8.0dp" android:layout_width="wrap_content" android:layout_height="40.0dp" android:layout_toRightOf="@id/hd_home_user_center" android:layout_centerVertical="true" android:layout_marginLeft="4.0dp" android:background="@drawable/bili_mine_sidebar_toggle_bg" android:paddingLeft="6.0dp" android:paddingRight="6.0dp" android:singleLine="true" android:includeFontPadding="false" android:text="&#x6536;&#x8d77;" />'
LAYOUT_LINE_NEW = '<!-- hdUi31ChipOnCardEdge: 收起按钮贴卡片右边框，不再占独立竖列 -->\n    <TextView android:textSize="12.0sp" android:textColor="#FFFFFFFF" android:gravity="center" android:elevation="12.0dp" android:layout_width="wrap_content" android:layout_height="40.0dp" android:layout_alignRight="@id/hd_home_user_center" android:layout_centerVertical="true" android:background="@drawable/bili_mine_sidebar_toggle_bg" android:paddingLeft="6.0dp" android:paddingRight="6.0dp" android:singleLine="true" android:includeFontPadding="false" android:text="&#x6536;&#x8d77;" />'

HELPER_OLD = """    if-eqz v0, :cond_ui3_pad_land

    const v0, 0x438c0000    # 280.0f

    return v0"""
HELPER_NEW = """    if-eqz v0, :cond_ui3_pad_land

    # hdUi31CompactMinePad: 竖屏让位 12+220+12=244dp（按钮贴卡片右缘，不再为按钮留竖列）

    const v0, 0x43740000    # 244.0f

    return v0"""


def patch(rel, marker, old, new, label):
    p = os.path.join(OUT, rel)
    if not os.path.exists(p):
        raise SystemExit(PREFIX + 'FAIL missing ' + rel)
    txt = io.open(p, encoding='utf-8').read()
    if marker in txt:
        print(PREFIX + 'SKIP ' + label + ' already applied')
        return
    n = txt.count(old)
    if n != 1:
        raise SystemExit('%sFAIL %s anchor count=%d (expected 1)' % (PREFIX, label, n))
    dst = os.path.join(BACKUP, rel)
    if not os.path.exists(dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(p, dst)
    txt = txt.replace(old, new, 1)
    if marker not in txt:
        raise SystemExit(PREFIX + 'FAIL marker missing after ' + label)
    io.open(p, 'w', encoding='utf-8', newline='\n').write(txt)
    print(PREFIX + 'APPLIED ' + label)


if __name__ == '__main__':
    patch(REL_LAYOUT, LAYOUT_MARK, LAYOUT_LINE_OLD, LAYOUT_LINE_NEW, 'mine toggle hugs sidebar card right edge')
    patch(REL_HELPER, HELPER_MARK, HELPER_OLD, HELPER_NEW, 'portrait content pad 280dp -> 244dp')
