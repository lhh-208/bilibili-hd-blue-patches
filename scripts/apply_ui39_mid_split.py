#!/usr/bin/env python3
"""hdUi39MidSplit: split playback-page left swipe at the horizontal screen midpoint.

  left half + left swipe  -> video rewind (-5s, shared HDKeyboardShortcutHelper.seekBy)
  right half + left swipe -> reveal detail/intro panel (unchanged existing behaviour)
  bottom 1/5              -> player progress/seek (unchanged ui17 rule)
  keyboard DPAD_LEFT/RIGHT-> global -5s/+5s (unchanged ui34 rule)

Runs after apply_ui26_fixes.py, which rewrites HDIntroSwipeHelper.java from its own
template, so this patch must be re-applied on every reproduce_all.sh invocation.
Runs after apply_ui39_keyboard_shortcuts.py so HDKeyboardShortcutHelper.seekBy exists.
"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SWIPE = os.path.join(ROOT, "scripts", "java", "tv", "danmaku", "bilibilihd", "ui", "HDIntroSwipeHelper.java")
KEYS = os.path.join(ROOT, "scripts", "java", "tv", "danmaku", "bilibilihd", "ui", "HDKeyboardShortcutHelper.java")
MARK = "hdUi39MidSplit"


def sub_once(text, old, new):
    if old not in text:
        raise RuntimeError("anchor missing: " + old[:120].replace("\n", "\\n"))
    if text.count(old) != 1:
        raise RuntimeError("anchor not unique (%d): %s" % (text.count(old), old[:120].replace("\n", "\\n")))
    return text.replace(old, new, 1)


def main():
    src = open(SWIPE, encoding="utf-8").read()
    if MARK in src:
        print("[ui39] swipe helper already patched")
    else:
        s = src
        s = sub_once(
            s,
            "public final class HDIntroSwipeHelper {\n",
            "public final class HDIntroSwipeHelper {\n    // hdUi39MidSplit: left half -> -5s rewind; right half -> intro/detail panel\n",
        )
        s = sub_once(s, "    private static boolean panelDir;\n",
                     "    private static boolean panelDir;\n    private static boolean rewindDir;\n")
        s = sub_once(s, "        if (!tracking || triggered || panelDir) {\n",
                     "        if (!tracking || triggered || panelDir || rewindDir) {\n")
        s = re.sub(r"^(\s*)panelDir = false;$", r"\1panelDir = false;\n\1rewindDir = false;", s, flags=re.M)

        old_dir = """                if (expanded) {
                    if (dx <= 0f) {
                        startReplay(ev);
                        return true;
                    }
                } else {
                    if (dx >= 0f) {
                        startReplay(ev);
                        return true;
                    }
                }
                panelDir = true;
"""
        new_dir = """                float hdMidX = midX(activity);
                boolean hdLeftHalf = downX < hdMidX;
                boolean hdLeftSwipe = dx < 0f;
                if (hdLeftSwipe) {
                    if (hdLeftHalf) {
                        rewindDir = true;
                    } else if (expanded) {
                        startReplay(ev);
                        return true;
                    } else {
                        panelDir = true;
                    }
                } else {
                    if (expanded) {
                        panelDir = true;
                    } else {
                        startReplay(ev);
                        return true;
                    }
                }
"""
        s = sub_once(s, old_dir, new_dir)

        old_trig = """            if (ax >= slop) {
                cancelFlush();
                try {
                    HDPlayerPortraitHelper.onPanelSwipe(activity, expanded);
                } catch (Throwable ignored) {
                }
                triggered = true;
                discardHeld();
                return true;
            }
"""
        new_trig = """            if (ax >= slop) {
                cancelFlush();
                boolean hdConsumed;
                if (rewindDir) {
                    hdConsumed = HDKeyboardShortcutHelper.seekBy(activity, -5000);
                } else {
                    try {
                        HDPlayerPortraitHelper.onPanelSwipe(activity, expanded);
                    } catch (Throwable ignored) {
                    }
                    hdConsumed = true;
                }
                if (!hdConsumed) {
                    startReplay(ev);
                    return true;
                }
                triggered = true;
                discardHeld();
                return true;
            }
"""
        s = sub_once(s, old_trig, new_trig)
        assert s.count("            if (!panelDir) {\n") == 2
        s = s.replace("            if (!panelDir) {\n", "            if (!panelDir && !rewindDir) {\n")

        tail = """    private static float midX(Activity activity) {
        float w = 0f;
        try {
            View decor = activity.getWindow().getDecorView();
            if (decor != null) w = decor.getWidth();
        } catch (Throwable ignored) {
        }
        if (w <= 0f) {
            try {
                w = activity.getResources().getDisplayMetrics().widthPixels;
            } catch (Throwable ignored) {
            }
        }
        return w * 0.5f;
    }
}
"""
        if not s.endswith("}\n"):
            raise RuntimeError("unexpected swipe helper tail")
        s = s[:-2] + "\n" + tail
        open(SWIPE, "w", encoding="utf-8", newline="\n").write(s)
        print("[ui39] patched swipe helper")

    k = open(KEYS, encoding="utf-8").read()
    if "public static boolean seekBy(" in k:
        print("[ui39] keys helper seekBy already public")
    else:
        k = sub_once(k, "    private static boolean seekBy(Activity act, int deltaMs) {",
                     "    public static boolean seekBy(Activity act, int deltaMs) {")
        open(KEYS, "w", encoding="utf-8", newline="\n").write(k)
        print("[ui39] exposed seekBy in keys helper")


if __name__ == "__main__":
    main()
