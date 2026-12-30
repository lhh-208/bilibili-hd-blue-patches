#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""UI pass 9 - dynamic page responsive fix.

The dynamic page layout parameters are computed once inside DynamicHomeTabFragment.bp(...).
When the fragment view is created while the resources still describe the other orientation
(landscape parameters from the 2560 px width), the list keeps those stale proportions:
dy_list gets 855 px start / 435 px end padding and the UP column is 420 px wide, so in portrait
the card column is squeezed into ~310 px and the text overlaps.

HDResponsiveUi.bindDynamic(root, ctx) registers a layout listener that re-applies the dynamic
page proportions from the view's real width/height after every layout, and the orientation helper
now derives the orientation and screen width from the activity context instead of
Resources.getSystem().
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "work", "apktool-out")
PREFIX = "[ui9] "
FRAG = "smali_classes5/com/bilibili/bplus/followinglist/home/DynamicHomeTabFragment.smali"
MARK = "HDResponsiveUi;->bindDynamic"


def read(rel):
    with open(os.path.join(OUT, rel), "r", encoding="utf-8") as f:
        return f.read()


def write(rel, text):
    with open(os.path.join(OUT, rel), "w", encoding="utf-8") as f:
        f.write(text)


def bind_dynamic():
    t = read(FRAG)
    if MARK in t:
        print(PREFIX + "already bindDynamic " + FRAG)
        return
    anchor = (
        ".method private final bp(Landroid/view/View;Landroid/content/Context;)V\n"
        "    .locals 6\n\n"
        "    invoke-static {p2}, Ltv/danmaku/bilibilihd/ui/HDResponsiveUi;->dynamicPad(Landroid/content/Context;)I"
    )
    inject = (
        ".method private final bp(Landroid/view/View;Landroid/content/Context;)V\n"
        "    .locals 6\n\n"
        "    invoke-static {p1, p2}, Ltv/danmaku/bilibilihd/ui/HDResponsiveUi;->bindDynamic(Landroid/view/View;Landroid/content/Context;)V\n\n"
        "    invoke-static {p2}, Ltv/danmaku/bilibilihd/ui/HDResponsiveUi;->dynamicPad(Landroid/content/Context;)I"
    )
    if anchor not in t:
        raise SystemExit(PREFIX + "FAIL: bp anchor not found in " + FRAG)
    t = t.replace(anchor, inject, 1)
    write(FRAG, t)
    print(PREFIX + "injected bindDynamic into DynamicHomeTabFragment.bp")


def main():
    bind_dynamic()


if __name__ == "__main__":
    main()
