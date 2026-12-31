#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""UI pass 11 - portrait privacy dialog sizing + player intro swipe range + long-press speed.

1. First-launch user agreement dialog (res/layout/bili_app_dialog_user_protocol.xml) had fixed
   150dp start/end margins. In portrait (pad 753dp wide; dialog window is ~383dp) the inner
   text column collapsed to ~90px. The margins now reference @dimen/bili_user_protocol_dialog_margin_h:
   default 150dp (landscape unchanged) and values-port 24dp.

2. Player intro panel swipe (HDUnitedBizDetailsActivity.dispatchTouchEvent hook) now routes to the
   new Java helper tv.danmaku.bilibilihd.ui.HDIntroSwipeHelper instead of the old smali helper:
   - collapsed/fullscreen: left-swipe anywhere over the video playback area reveals the panel
     (previously only the right-most 20% of the screen worked);
   - expanded: right-swipe on the video area (intro card excluded) collapses the panel as before;
   - first ~150ms of a still finger are held for swipe detection, then flushed back to the normal
     touch pipeline so the player long-press 2x speed works in non-fullscreen playback too.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "work", "apktool-out")
PREFIX = "[ui11] "

DIALOG_LAYOUT = "res/layout/bili_app_dialog_user_protocol.xml"
VALUES_DIMENS = "res/values/dimens.xml"
VALUES_PORT_DIMENS = "res/values-port/dimens.xml"
DIMEN_NAME = "bili_user_protocol_dialog_margin_h"
ACTIVITY = "smali_classes9/com/bilibili/ship/theseus/hd/detail/HDUnitedBizDetailsActivity.smali"
OLD_HELPER = "Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;"
NEW_HELPER = "Ltv/danmaku/bilibilihd/ui/HDIntroSwipeHelper;"


def p(rel):
    return os.path.join(OUT, rel)


def read(rel):
    with open(p(rel), "r", encoding="utf-8") as f:
        return f.read()


def write(rel, text):
    with open(p(rel), "w", encoding="utf-8") as f:
        f.write(text)


def add_dimen(rel, value, create=False):
    if not os.path.exists(p(rel)):
        if not create:
            raise SystemExit("%sFAIL missing %s" % (PREFIX, rel))
        os.makedirs(os.path.dirname(p(rel)), exist_ok=True)
        write(rel, '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n</resources>\n')
    text = read(rel)
    if 'name="%s"' % DIMEN_NAME in text:
        print(PREFIX + "already dimen " + rel)
        return
    if text.count("</resources>") != 1:
        raise SystemExit("%sFAIL %s: </resources> not unique" % (PREFIX, rel))
    add = '    <dimen name="%s">%s</dimen>\n' % (DIMEN_NAME, value)
    write(rel, text.replace("</resources>", add + "</resources>"))
    print(PREFIX + "added dimen %s=%s -> %s" % (DIMEN_NAME, value, rel))


def privacy_dialog_portrait():
    rel = DIALOG_LAYOUT
    text = read(rel)
    if "@dimen/" + DIMEN_NAME in text:
        print(PREFIX + "already dialog margins " + rel)
    else:
        old_start = 'android:layout_marginStart="150.0dp"'
        old_end = 'android:layout_marginEnd="150.0dp"'
        if old_start not in text or old_end not in text:
            raise SystemExit("%sFAIL %s: 150dp margins not found" % (PREFIX, rel))
        text = text.replace(old_start, 'android:layout_marginStart="@dimen/%s"' % DIMEN_NAME, 1)
        text = text.replace(old_end, 'android:layout_marginEnd="@dimen/%s"' % DIMEN_NAME, 1)
        write(rel, text)
        print(PREFIX + "patched dialog margins -> dimen " + rel)
    add_dimen(VALUES_DIMENS, "150.0dp")
    add_dimen(VALUES_PORT_DIMENS, "24.0dp", create=True)


def player_swipe_helper():
    rel = ACTIVITY
    text = read(rel)
    if "HDIntroSwipeHelper" in text:
        print(PREFIX + "already routed to HDIntroSwipeHelper " + rel)
        return
    n = text.count(OLD_HELPER)
    if n != 3:
        raise SystemExit("%sFAIL %s: expected 3 refs to HDIntroPanelSwipeHelper, got %d" % (PREFIX, rel, n))
    write(rel, text.replace(OLD_HELPER, NEW_HELPER))
    print(PREFIX + "routed dispatchTouchEvent to HDIntroSwipeHelper " + rel)


def main():
    privacy_dialog_portrait()
    player_swipe_helper()
    print(PREFIX + "done")


if __name__ == "__main__":
    main()
