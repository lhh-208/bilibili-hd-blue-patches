#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui34: 竖屏播放页左右两栏（简介/评论）改用固定像素宽度，修「追番/影视页竖屏点视频闪退」。

现象：追番页竖屏点番剧卡片 → 打开 HDUnitedBizDetailsActivity（OGV 详情页）→
  java.lang.IllegalArgumentException: Can't represent a size of 2147483578 in Constraints
  at androidx.compose.ui.unit.Constraints$Companion.fixedWidth → OGVHeadlineTitleKt.k

根因：HDPlayerPortraitHelper.buildSlots 把简介/评论页放进 LinearLayout.HORIZONTAL 的两栏，
  两栏用 width=0 + weight=0.5 布局。LinearLayout 对带 weight 的子 View 第一遍测量会传
  UNSPECIFIED 宽度 → 栏内 RecyclerView 以无界宽度测量子项 → OGV/番剧简介页里的 Compose
  标题（OGVHeadlineTitleKt）拿到 maxWidth=Constraints.Infinity(2147483647) 再减 69 →
  fixedWidth(2147483578) 直接抛异常闪退。UGC 简介/评论页没有这种 Compose 固定宽度计算所以没事。

修复：两栏不用 weight，直接给定像素宽度（按 content 宽度或屏幕宽度算一半），并加
  OnLayoutChangeListener 在容器宽度变化时重算两栏宽度；不再有 UNSPECIFIED 首轮测量。

幂等：按标记 hdUi34NoWeightMeasure 检测；首次修改前备份到 work/orig_ui34_backup/。
"""
import io
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HELPER_REL = 'scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java'
HELPER = os.path.join(ROOT, HELPER_REL)
BACKUP = os.path.join(ROOT, 'work', 'orig_ui34_backup')
MARK = 'hdUi34NoWeightMeasure'
PREFIX = '[ui34] '

OLD = '''        ll.addView(top, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 0.5f));
        ll.addView(divider, new LinearLayout.LayoutParams(2, ViewGroup.LayoutParams.MATCH_PARENT));
        ll.addView(bottom, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 0.5f));'''

NEW = '''        // hdUi34NoWeightMeasure: do NOT use width=0 + weight for the two columns. LinearLayout's
        // first measure pass hands weighted children an UNSPECIFIED width; RecyclerView then measures
        // its items unbounded and Compose layouts inside (OGV intro headline: OGVHeadlineTitleKt,
        // fixedWidth(maxWidth - 69)) crash with "Can't represent a size of 2147483578 in Constraints"
        // when an OGV/bangumi detail page is opened in portrait. Use fixed pixel widths instead and
        // keep them in sync on layout changes.
        int slotTotal = content.getWidth();
        if (slotTotal <= 0) {
            slotTotal = ctx.getResources().getDisplayMetrics().widthPixels;
        }
        if (slotTotal <= 0) {
            slotTotal = 1080;
        }
        int slotHalf = Math.max(0, (slotTotal - 2) / 2);
        int slotRest = Math.max(0, slotTotal - 2 - slotHalf);
        ll.addView(top, new LinearLayout.LayoutParams(slotHalf, ViewGroup.LayoutParams.MATCH_PARENT));
        ll.addView(divider, new LinearLayout.LayoutParams(2, ViewGroup.LayoutParams.MATCH_PARENT));
        ll.addView(bottom, new LinearLayout.LayoutParams(slotRest, ViewGroup.LayoutParams.MATCH_PARENT));
        final FrameLayout fTopSlot = top;
        final FrameLayout fBottomSlot = bottom;
        ll.addOnLayoutChangeListener(new View.OnLayoutChangeListener() {
            @Override
            public void onLayoutChange(View v, int l, int t, int r, int b, int ol, int ot, int or, int ob) {
                int w = r - l;
                if (w <= 0) {
                    return;
                }
                int half = Math.max(0, (w - 2) / 2);
                int rest = Math.max(0, w - 2 - half);
                ViewGroup.LayoutParams lpTop = fTopSlot.getLayoutParams();
                if (lpTop != null && lpTop.width != half) {
                    lpTop.width = half;
                    lpTop.height = ViewGroup.LayoutParams.MATCH_PARENT;
                    fTopSlot.setLayoutParams(lpTop);
                }
                ViewGroup.LayoutParams lpBottom = fBottomSlot.getLayoutParams();
                if (lpBottom != null && lpBottom.width != rest) {
                    lpBottom.width = rest;
                    lpBottom.height = ViewGroup.LayoutParams.MATCH_PARENT;
                    fBottomSlot.setLayoutParams(lpBottom);
                }
            }
        });'''


def main():
    if not os.path.exists(HELPER):
        raise SystemExit(PREFIX + 'FAIL missing ' + HELPER_REL)
    txt = io.open(HELPER, encoding='utf-8').read()
    if MARK in txt:
        print(PREFIX + 'SKIP portrait slots already fixed-width (no weight measure)')
        return
    n = txt.count(OLD)
    if n != 1:
        raise SystemExit('%sFAIL slot anchor count=%d (expected 1)' % (PREFIX, n))
    if not os.path.exists(os.path.join(BACKUP, 'HDPlayerPortraitHelper.java')):
        os.makedirs(BACKUP, exist_ok=True)
        shutil.copy2(HELPER, os.path.join(BACKUP, 'HDPlayerPortraitHelper.java'))
    txt = txt.replace(OLD, NEW, 1)
    assert MARK in txt
    io.open(HELPER, 'w', encoding='utf-8', newline='\n').write(txt)
    print(PREFIX + 'APPLIED portrait slots fixed pixel width (no weighted UNSPECIFIED measure)')


if __name__ == '__main__':
    main()
