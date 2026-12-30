#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ui8 fixes (idempotent).

1. Intro panel swipe helper: the "expanded" state is now decided by
   HDPlayerPortraitHelper.isPanelExpandedForSwipe(), which also checks that the panel is actually
   on screen. In landscape fullscreen the app keeps content_container VISIBLE but pushes it off the
   right edge, so the helper used to think the panel was expanded and ignored a left swipe from the
   right edge. It now treats that state as collapsed and routes the trigger through
   HDPlayerPortraitHelper.onPanelSwipe(), which exits fullscreen (keeping landscape) and brings the
   intro panel back beside the video.

2. Live home grid decoration: the "card with feedback" top offset special case (1dp for the item
   the app computes as the last one of a 4-column group) lands on the first column of every row
   once the grid is adapted to 3 columns, making the first card of each row 15px taller / higher.
   All cards in that branch now use the same 8dp top offset so rows line up.
"""
import io
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "work", "apktool-out")

SWIPE = os.path.join(OUT, "smali_classes9", "com", "bilibili", "ship", "theseus", "hd", "detail",
                     "HDIntroPanelSwipeHelper.smali")
DECOR = os.path.join(OUT, "smali_classes4", "com", "bilibili", "bililive", "videoliveplayer",
                     "ui", "live", "home", "LiveHomeFragment$b.smali")

EXP_OLD = """    invoke-virtual {v3}, Landroid/view/View;->getVisibility()I

    move-result v5

    const/4 v6, 0x0

    if-nez v5, :cond_ui3_exp_ok

    const/4 v6, 0x1

    :cond_ui3_exp_ok
    sput-boolean v6, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->expanded:Z"""

EXP_NEW = """    invoke-static {p0}, Ltv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper;->isPanelExpandedForSwipe(Landroid/app/Activity;)Z

    move-result v6

    :cond_ui3_exp_ok
    sput-boolean v6, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->expanded:Z"""

SWIPE_OLD = "    invoke-static {p0, p1}, Lcom/bilibili/ship/theseus/hd/detail/HDPanelAnimator;->setCollapsed(Landroid/app/Activity;Z)V"
SWIPE_NEW = "    invoke-static {p0, p1}, Ltv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper;->onPanelSwipe(Landroid/app/Activity;Z)V"

DECOR_OLD = """    :cond_10
    iget p3, p0, Lcom/bilibili/bililive/videoliveplayer/ui/live/home/LiveHomeFragment$b;->a:I"""
DECOR_NEW = """    :cond_10
    iget p3, p0, Lcom/bilibili/bililive/videoliveplayer/ui/live/home/LiveHomeFragment$b;->d:I"""


def read(path):
    with io.open(path, "r", encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def patch_text(path, name, old, new, already_marker):
    text = read(path)
    if already_marker in text:
        print("[ui8] %s: already patched" % name)
        return
    count = text.count(old)
    if count != 1:
        sys.stderr.write("[ui8] %s: expected 1 match, found %d\n" % (name, count))
        sys.exit(1)
    write(path, text.replace(old, new, 1))
    print("[ui8] %s: patched" % name)


def main():
    patch_text(SWIPE, "swipe expanded", EXP_OLD, EXP_NEW,
               "HDPlayerPortraitHelper;->isPanelExpandedForSwipe")
    patch_text(SWIPE, "swipe setCollapsed", SWIPE_OLD, SWIPE_NEW,
               "HDPlayerPortraitHelper;->onPanelSwipe")
    text = read(DECOR)
    if DECOR_NEW in text:
        print("[ui8] decor top offset: already patched")
    else:
        patch_text(DECOR, "decor top offset", DECOR_OLD, DECOR_NEW, "\x00never\x00")


if __name__ == "__main__":
    main()
