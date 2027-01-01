#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui27: 竖屏播放页点击 UP 主头像，内嵌“博主主页”面板与底部简介/评论内容重叠。

根因：播放页点击 UP 主头像不会启动 AuthorSpaceActivity，而是在同一 Activity 的
content_container 里显示内嵌页容器 fl_tab_pager_container（id 0x7f09117c，布局中位于
UnitedViewPager 之后）。横屏时它盖在 pager 上（pager_layout 白底）正常遮挡；竖屏时我们的
HDPlayerPortraitHelper 把简介/评论页搬进自己新建的 sSlots，而 sSlots 是 addView 追加在
content_container 末尾（排在 fl_tab_pager_container 之后），子视图后绘制在上层，导致 sSlots
盖住内嵌主页，两层内容叠在一起。

修复：buildSlots 创建 sSlots 时插入到 fl_tab_pager_container 之前（同横屏层级），内嵌主页
展开时白底完整覆盖简介/评论，关闭后恢复竖屏两栏。标记 hdUi27NestedPageOnTop，幂等；首次
运行备份原文件到 work/orig_ui27_backup/。
"""
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HELPER_REL = 'scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java'
HELPER = os.path.join(ROOT, HELPER_REL)
BACKUP = os.path.join(ROOT, 'work', 'orig_ui27_backup', os.path.basename(HELPER_REL))
MARK = 'hdUi27NestedPageOnTop'
PREFIX = '[ui27] '

ID_OLD = '''    private static final int ID_INTRO_RECYCLER = 0x7f092d2a;
    private static final int ID_COMMENT_CONTAINER = 0x7f09088f;'''
ID_NEW = '''    private static final int ID_INTRO_RECYCLER = 0x7f092d2a;
    private static final int ID_COMMENT_CONTAINER = 0x7f09088f;
    /** In-player nested page container (UP author space etc.) inside content_container. */
    private static final int ID_NESTED_PAGER = 0x7f09117c;'''

SLOTS_OLD = '''        ViewGroup.LayoutParams fillLp = createFillConstraintLp();
        if (fillLp != null) {
            ((ViewGroup) content).addView(ll, fillLp);
        } else {
            ((ViewGroup) content).addView(ll, new ViewGroup.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        }
        sSlots = ll;'''
SLOTS_NEW = '''        ViewGroup.LayoutParams fillLp = createFillConstraintLp();
        if (fillLp == null) {
            fillLp = new ViewGroup.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
        }
        addSlotsBelowNestedPage(content, ll, fillLp);
        sSlots = ll;'''

HELPER_OLD = '''    /**
     * Moves every page view currently inside the pager into the portrait slots, and hides the pager
     * once at least one page has been taken over.'''
HELPER_NEW = '''    /**
     * hdUi27NestedPageOnTop: the app opens in-player nested pages (UP author space, nested video
     * detail, ...) inside fl_tab_pager_container, a direct child of content_container. In landscape
     * that container sits above the pager and covers the panel, but in portrait the intro/comment
     * pages live in sSlots which used to be appended AFTER it, so the slots drew on top of the
     * nested page and both layers appeared overlapped. Insert sSlots right before the nested
     * container so the nested page covers it exactly like in landscape.
     */
    private static void addSlotsBelowNestedPage(View content, View slots, ViewGroup.LayoutParams lp) {
        if (!(content instanceof ViewGroup)) {
            return;
        }
        ViewGroup group = (ViewGroup) content;
        try {
            View nested = content.findViewById(ID_NESTED_PAGER);
            if (nested != null && nested != slots && nested.getParent() == group) {
                int idx = group.indexOfChild(nested);
                if (idx >= 0) {
                    group.addView(slots, idx, lp);
                    return;
                }
            }
        } catch (Throwable ignored) {
        }
        group.addView(slots, lp);
    }

    /**
     * Moves every page view currently inside the pager into the portrait slots, and hides the pager
     * once at least one page has been taken over.'''

def main():
    if not os.path.exists(HELPER):
        raise SystemExit(PREFIX + 'FAIL missing ' + HELPER_REL)
    txt = open(HELPER, encoding='utf-8').read()
    if MARK in txt:
        print(PREFIX + 'SKIP portrait nested page z-order already applied')
        return
    for name, old in (('ID constant', ID_OLD), ('buildSlots fillLp block', SLOTS_OLD), ('syncPages comment anchor', HELPER_OLD)):
        n = txt.count(old)
        if n != 1:
            raise SystemExit('%sFAIL %s anchor count=%d (expected 1)' % (PREFIX, name, n))
    if not os.path.exists(BACKUP):
        os.makedirs(os.path.dirname(BACKUP), exist_ok=True)
        shutil.copy2(HELPER, BACKUP)
    txt = txt.replace(ID_OLD, ID_NEW, 1)
    txt = txt.replace(SLOTS_OLD, SLOTS_NEW, 1)
    txt = txt.replace(HELPER_OLD, HELPER_NEW, 1)
    assert txt.count(MARK) == 1
    open(HELPER, 'w', encoding='utf-8', newline='\n').write(txt)
    print(PREFIX + 'APPLIED portrait nested page container stays above intro/comment slots')

if __name__ == '__main__':
    main()
