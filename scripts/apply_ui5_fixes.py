#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Third-round (v3) UI fixes for the Bilibili HD mod. Must run AFTER apply_ui4_fixes.py.

Changes (smali hooks; the Java helpers are compiled into the extra classesN.dex by build_apk.sh):
  1. LiveRoomActivityV3: add onResume + onConfigurationChanged hooks calling
     HDLiveRecommendSwipeHelper.onHostState(activity) so the "more live" panel is hidden by default
     in portrait (and rotation switches the panel state), while dispatchTouchEvent (ui4) drives the
     animated slide in/out in both orientations.
  2. MainActivityV2: add dispatchTouchEvent hook calling HDMineSidebarSwipeHelper.onTouch so the
     "Mine" page sidebar card can be collapsed/expanded with horizontal swipes.
"""

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "work", "apktool-out")
PREFIX = "[ui5] "

LIVE_ACT = "smali_classes4/com/bilibili/bililive/room/ui/roomv3/LiveRoomActivityV3.smali"
MAIN_ACT = "smali_classes16/tv/danmaku/bili/MainActivityV2.smali"

LIVE_ONRESUME = """.method public onResume()V
    .locals 0

    invoke-super {p0}, Lcom/bilibili/bililive/room/ui/roomv3/a;->onResume()V

    invoke-static {p0}, Ltv/danmaku/bilibilihd/ui/HDLiveRecommendSwipeHelper;->onHostState(Landroid/app/Activity;)V

    return-void
.end method"""

LIVE_ONCONFIG = """.method public onConfigurationChanged(Landroid/content/res/Configuration;)V
    .locals 0

    invoke-super {p0, p1}, Lcom/bilibili/bililive/room/ui/roomv3/a;->onConfigurationChanged(Landroid/content/res/Configuration;)V

    invoke-static {p0}, Ltv/danmaku/bilibilihd/ui/HDLiveRecommendSwipeHelper;->onHostState(Landroid/app/Activity;)V

    return-void
.end method"""

MAIN_DISPATCH = """.method public dispatchTouchEvent(Landroid/view/MotionEvent;)Z
    .locals 3

    invoke-static {p0, p1}, Ltv/danmaku/bilibilihd/ui/HDMineSidebarSwipeHelper;->onTouch(Landroid/app/Activity;Landroid/view/MotionEvent;)Z

    move-result v0

    if-eqz v0, :cond_ui5_main_super

    invoke-static {}, Ltv/danmaku/bilibilihd/ui/HDMineSidebarSwipeHelper;->nextReplay()Landroid/view/MotionEvent;

    move-result-object v1

    :cond_ui5_main_loop

    if-nez v1, :cond_ui5_main_body

    goto :cond_ui5_main_consumed

    :cond_ui5_main_body

    invoke-super {p0, v1}, Ltv/danmaku/bili/m;->dispatchTouchEvent(Landroid/view/MotionEvent;)Z

    invoke-virtual {v1}, Landroid/view/MotionEvent;->recycle()V

    invoke-static {}, Ltv/danmaku/bilibilihd/ui/HDMineSidebarSwipeHelper;->nextReplay()Landroid/view/MotionEvent;

    move-result-object v1

    goto :cond_ui5_main_loop

    :cond_ui5_main_consumed

    const/4 v0, 0x1

    return v0

    :cond_ui5_main_super

    invoke-super {p0, p1}, Ltv/danmaku/bili/m;->dispatchTouchEvent(Landroid/view/MotionEvent;)Z

    move-result v0

    return v0
.end method"""


def read(rel):
    with open(os.path.join(OUT, rel), "r", encoding="utf-8") as f:
        return f.read()


def write(rel, text):
    with open(os.path.join(OUT, rel), "w", encoding="utf-8") as f:
        f.write(text)


def live_activity():
    rel = LIVE_ACT
    text = read(rel)
    if "HDLiveRecommendSwipeHelper;->onTouch" not in text:
        raise SystemExit("%sFAIL %s: ui4 dispatchTouchEvent hook missing (run apply_ui4_fixes.py first)" % (PREFIX, rel))
    changed = False
    if ".method public onResume()V" in text:
        print(PREFIX + "already onResume " + rel)
    else:
        text = text.rstrip("\n") + "\n\n" + LIVE_ONRESUME + "\n"
        changed = True
        print(PREFIX + "appended onResume " + rel)
    if ".method public onConfigurationChanged(Landroid/content/res/Configuration;)V" in text:
        print(PREFIX + "already onConfigurationChanged " + rel)
    else:
        text = text.rstrip("\n") + "\n\n" + LIVE_ONCONFIG + "\n"
        changed = True
        print(PREFIX + "appended onConfigurationChanged " + rel)
    if changed:
        write(rel, text)


def main_activity():
    rel = MAIN_ACT
    text = read(rel)
    if ".method public dispatchTouchEvent(Landroid/view/MotionEvent;)Z" in text:
        if "HDMineSidebarSwipeHelper" in text:
            print(PREFIX + "already dispatchTouchEvent " + rel)
            return
        raise SystemExit("%sFAIL %s: dispatchTouchEvent already exists without our hook" % (PREFIX, rel))
    text = text.rstrip("\n") + "\n\n" + MAIN_DISPATCH + "\n"
    write(rel, text)
    print(PREFIX + "appended dispatchTouchEvent " + rel)


def main():
    live_activity()
    main_activity()
    print(PREFIX + "done")


if __name__ == "__main__":
    main()
