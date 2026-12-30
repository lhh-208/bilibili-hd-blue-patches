#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fourth-round (v4) UI fix: portrait player fullscreen button must enter landscape fullscreen.

Changes (smali hooks; Java helper lives in HDPlayerPortraitHelper, built into classesN.dex):
  1. HDTheseusScreenStateRepositoryImpl (nq1/a).v(ScreenState): notify HDPlayerPortraitHelper
     before publishing each new screen state so it can restore "follow user rotation" when the
     player leaves fullscreen.
  2. GeminiPlayerFullscreenWidget.onClick: notify HDPlayerPortraitHelper before the click logic so a
     landscape video tapped in the portrait page forces SCREEN_ORIENTATION_LANDSCAPE, while a
     vertical video keeps its existing vertical fullscreen path.
"""

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "work", "apktool-out")
PREFIX = "[ui6] "

REPO = "smali_classes9/nq1/a.smali"
FS_WIDGET = "smali_classes23/com/bilibili/app/gemini/player/widget/story/GeminiPlayerFullscreenWidget.smali"

REPO_OLD = r""".method private v(Lcom/bilibili/ship/theseus/united/page/screenstate/d$a;)V
    .locals 1

    .line 1
    iget-object v0, p0, Lnq1/a;->a:Lkotlinx/coroutines/flow/MutableStateFlow;
"""

REPO_NEW = r""".method private v(Lcom/bilibili/ship/theseus/united/page/screenstate/d$a;)V
    .locals 1

    .line 1
    invoke-virtual {p1}, Lcom/bilibili/ship/theseus/united/page/screenstate/d$a;->b()Z

    move-result v0

    invoke-static {v0}, Ltv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper;->onScreenStateFullscreen(Z)V

    iget-object v0, p0, Lnq1/a;->a:Lkotlinx/coroutines/flow/MutableStateFlow;
"""

FS_OLD = r"""    .line 25
    :cond_0
    const-string p1, "GeminiPlayerFullscreenWidget"
"""

FS_NEW = r"""    .line 25
    :cond_0
    invoke-static {p0}, Ltv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper;->onPlayerFullscreenClick(Landroid/view/View;)V

    const-string p1, "GeminiPlayerFullscreenWidget"
"""


def read(rel):
    with open(os.path.join(OUT, rel), "r", encoding="utf-8") as f:
        return f.read()


def write(rel, text):
    with open(os.path.join(OUT, rel), "w", encoding="utf-8") as f:
        f.write(text)


def patch(rel, marker, old, new, what):
    text = read(rel)
    if marker in text:
        print(PREFIX + "already applied: " + what + " (" + rel + ")")
        return
    if old not in text:
        raise SystemExit("%sFAIL %s: anchor not found for %s" % (PREFIX, rel, what))
    write(rel, text.replace(old, new, 1))
    print(PREFIX + "patched " + what + " (" + rel + ")")


def main():
    patch(REPO, "onScreenStateFullscreen", REPO_OLD, REPO_NEW, "screen state repository hook")
    patch(FS_WIDGET, "onPlayerFullscreenClick", FS_OLD, FS_NEW, "fullscreen click hook")


if __name__ == "__main__":
    main()
