#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""UI pass 12 - player fullscreen button: smooth panel slide-out + fix broken half-screen after swipe collapse.

- GeminiPlayerFullscreenWidget.onClick is renamed to hdClickImpl and wrapped by a new onClick
  that calls HDPlayerPortraitHelper.interceptFullscreenClick(widget) first.
    * landscape + intro panel expanded: the wrapper animates the panel collapse (HDPanelAnimator,
      280ms slide out) and replays hdClickImpl after 300ms so entering fullscreen is smooth.
    * landscape + panel collapsed by our swipe gesture: restores the standard expanded layout
      (HDPanelAnimator.expandInstant) and runs the original click immediately, so the app enters
      fullscreen from its own standard half-screen state; exiting fullscreen then restores the
      normal expanded panel instead of the broken half-visible panel.
    * portrait / vertical video: unchanged (original click runs immediately).
- HDPlayerPortraitHelper.onScreenStateFullscreen(false) now also restores the standard expanded
  panel when the layout is still in the swipe-collapsed state (safety net for exiting fullscreen).
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "work", "apktool-out")
PREFIX = "[ui12] "
WIDGET = "smali_classes23/com/bilibili/app/gemini/player/widget/story/GeminiPlayerFullscreenWidget.smali"
MARK = "hdClickImpl"
OLD_SIG = ".method public onClick(Landroid/view/View;)V"
NEW_SIG = ".method public hdClickImpl(Landroid/view/View;)V"
WRAPPER = """
.method public onClick(Landroid/view/View;)V
    .locals 2

    invoke-static {p0}, Ltv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper;->interceptFullscreenClick(Landroid/view/View;)Z

    move-result v0

    if-eqz v0, :cond_ui12_orig

    return-void

    :cond_ui12_orig
    invoke-virtual {p0, p1}, Lcom/bilibili/app/gemini/player/widget/story/GeminiPlayerFullscreenWidget;->hdClickImpl(Landroid/view/View;)V

    return-void
.end method
"""


def main():
    path = os.path.join(OUT, WIDGET)
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if MARK in text:
        print(PREFIX + "already applied " + WIDGET)
        return
    n = text.count(OLD_SIG)
    if n != 1:
        raise SystemExit("%sFAIL %s: expected 1 onClick method, got %d" % (PREFIX, WIDGET, n))
    text = text.replace(OLD_SIG, NEW_SIG, 1)
    if not text.endswith("\n"):
        text += "\n"
    text = text + WRAPPER
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(PREFIX + "wrapped GeminiPlayerFullscreenWidget.onClick (hdClickImpl + intercept)")


if __name__ == "__main__":
    main()
