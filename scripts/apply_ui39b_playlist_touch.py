#!/usr/bin/env python3
"""hdUi39bTouch: add the touch-gesture hook to HDUnitedPlaylistActivity.

Online videos play inside HDUnitedBizDetailsActivity, which already has the
HDIntroSwipeHelper dispatchTouchEvent chain (ui3/ui11/ui19/ui38). Offline/
downloaded videos play inside HDUnitedPlaylistActivity, which previously only
got the keyboard hook (apply_ui39_keyboard_shortcuts.py) - touch gestures
(mid-split rewind / panel reveal) did not respond there.

This injects the same dispatchTouchEvent structure (helper -> replay loop ->
super) into HDUnitedPlaylistActivity. Its superclass is
com.bilibili.ship.theseus.playlist.e, discovered at patch time from .super.

Idempotent: skips if HDIntroSwipeHelper is already referenced.
"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = os.path.join(ROOT, "work", "apktool-out")
ACTIVITY = "smali_classes9/com/bilibili/ship/theseus/playlist/HDUnitedPlaylistActivity.smali"
HELPER = "Ltv/danmaku/bilibilihd/ui/HDIntroSwipeHelper;"

METHOD = """
# hdUi39bTouch: playback gestures (mid-split rewind / intro panel) on the unified
# playlist page, mirroring HDUnitedBizDetailsActivity's ui3/ui11 chain.
.method public dispatchTouchEvent(Landroid/view/MotionEvent;)Z
    .locals 3

    invoke-static {p0, p1}, %s->onTouch(Landroid/app/Activity;Landroid/view/MotionEvent;)Z

    move-result v0

    if-eqz v0, :cond_hdUi39b_super

    invoke-static {}, %s->nextReplay()Landroid/view/MotionEvent;

    move-result-object v1

    :cond_hdUi39b_replay_loop
    if-nez v1, :cond_hdUi39b_replay_body

    goto :cond_hdUi39b_consumed

    :cond_hdUi39b_replay_body
    invoke-super {p0, v1}, %s->dispatchTouchEvent(Landroid/view/MotionEvent;)Z

    invoke-virtual {v1}, Landroid/view/MotionEvent;->recycle()V

    invoke-static {}, %s->nextReplay()Landroid/view/MotionEvent;

    move-result-object v1

    goto :cond_hdUi39b_replay_loop

    :cond_hdUi39b_consumed
    const/4 v0, 0x1

    return v0

    :cond_hdUi39b_super
    invoke-super {p0, p1}, %s->dispatchTouchEvent(Landroid/view/MotionEvent;)Z

    move-result v0

    return v0
.end method
"""


def main():
    path = os.path.join(T, ACTIVITY)
    if not os.path.isfile(path):
        raise SystemExit("[ui39b] FAIL missing " + ACTIVITY)
    text = open(path, encoding="utf-8").read()
    if "HDIntroSwipeHelper" in text:
        print("[ui39b] already patched:", os.path.basename(path))
        return
    m = re.search(r"^\.super\s+(L[^;]+;)", text, re.M)
    if not m:
        raise SystemExit("[ui39b] FAIL no .super")
    sup = m.group(1)
    code = METHOD % ((HELPER, HELPER, sup, HELPER, sup))
    if not text.endswith("\n"):
        text += "\n"
    open(path, "w", encoding="utf-8", newline="\n").write(text + code)
    print("[ui39b] PATCH dispatchTouchEvent ->", os.path.basename(path), "super=", sup)


if __name__ == "__main__":
    main()
