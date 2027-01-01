#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui25: Landscape right-swipe collapse of the intro panel now follows the finger.

Background (measured on device):
  Collapse previously called the native screen-state repo synchronously at 18dp of movement;
  the native switch blocks the main thread ~320ms (rebuilds control containers / viewports),
  so the card never moved with the finger and the UI froze mid-gesture ("不跟手").

Fix (HDIntroSwipeHelper only):
  - In landscape expanded state, during a horizontal right swipe the intro card is translated
    with the finger 1:1 via View.setTranslationX (no layout, 60fps).
  - On release: if dragged past 22% of the card width, reset translation and commit the native
    collapse (repo.e(), the ~320ms work now happens after the finger lifts);
    otherwise animate the card back to its original position (140ms).
  - Cancel / orientation change also springs the card back and resets state.
Idempotent via marker hdUi25FollowDrag.
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# hdUi30Gate: committed scripts/java/*.java are already the post-ui26-revert state. These historical
# panel-animation experiments assume pre-revert Java sources and would overwrite / re-slice them
# (e.g. ui22 drops ~33KB of HDPlayerPortraitHelper, ui16 looks for a removed defer block), breaking
# fresh rebuilds. Skip when ui26 revert is present; final Java sources are shipped as-is.
_ANIM_JAVA_GATE = os.path.join(ROOT, 'scripts/java/com/bilibili/ship/theseus/hd/detail/HDPanelAnimator.java')
try:
    if 'hdUi26RevertAnim' in open(_ANIM_JAVA_GATE, encoding='utf-8').read():
        print('SKIP [ui25] obsolete panel-animation experiment (ui26 revert already present in Java sources)')
        sys.exit(0)
except OSError:
    pass

SP = os.path.join(ROOT, 'scripts/java/tv/danmaku/bilibilihd/ui/HDIntroSwipeHelper.java')
MARK = 'hdUi25FollowDrag'

s = open(SP, encoding='utf-8').read()
if MARK in s:
    print('SKIP [ui25] follow-finger panel collapse already applied')
    sys.exit(0)

# 1) fields
anchor_field = "    private static boolean directReplay; // hdUi24OrientSync\n"
assert anchor_field in s, 'directReplay anchor missing'
s = s.replace(anchor_field, anchor_field + """    // hdUi25FollowDrag: follow-finger collapse for the expanded landscape intro panel
    private static View dragContentView;
    private static boolean following;
    private static float followDx;
""", 1)

# 2) resetFollow helper before onTouch
anchor_ontouch = "    public static boolean onTouch(Activity activity, MotionEvent ev) {"
assert anchor_ontouch in s
helper = """    private static void resetFollow(boolean animateBack) {
        View cv = dragContentView;
        boolean was = following;
        following = false;
        followDx = 0f;
        dragContentView = null;
        if (cv != null) {
            if (animateBack && was) {
                try { cv.animate().translationX(0f).setDuration(140L).start(); } catch (Throwable ignored) {}
            } else {
                try { cv.setTranslationX(0f); } catch (Throwable ignored) {}
            }
        }
    }

""" + anchor_ontouch
s = s.replace(anchor_ontouch, helper, 1)

# 3) DOWN reset follow
old_down_reset = """        if (action == MotionEvent.ACTION_DOWN) {
            cancelFlush();
            discardHeld();
            triggered = false;
            tracking = false;
            panelDir = false;"""
new_down_reset = """        if (action == MotionEvent.ACTION_DOWN) {
            cancelFlush();
            discardHeld();
            resetFollow(false);
            triggered = false;
            tracking = false;
            panelDir = false;"""
assert old_down_reset in s
s = s.replace(old_down_reset, new_down_reset, 1)

# 4) orientation transition reset
old_orient = """        if (HDResponsiveUi.isInOrientationTransition()) {
            if (tracking) {
                tracking = false;
                triggered = false;
                panelDir = false;
                try { cancelFlush(); } catch (Throwable ignored) {}
                discardHeld();
            }
            return false;
        }"""
new_orient = """        if (HDResponsiveUi.isInOrientationTransition()) {
            if (tracking) {
                tracking = false;
                triggered = false;
                panelDir = false;
                try { cancelFlush(); } catch (Throwable ignored) {}
                discardHeld();
            }
            resetFollow(true);
            return false;
        }"""
assert old_orient in s
s = s.replace(old_orient, new_orient, 1)

# 5) MOVE: follow drag for expanded; original trigger only for collapsed(expand) path
old_trigger = """            if (ax >= slop) {
                cancelFlush();
                try {
                    HDPlayerPortraitHelper.onPanelSwipe(activity, expanded);
                } catch (Throwable ignored) {
                }
                triggered = true;
                discardHeld();
                return true;
            }
            addHeld(ev);
            return true;"""
new_trigger = """            if (expanded) {
                // hdUi25FollowDrag: intro card follows the finger 1:1 via translationX; the heavy
                // native state switch (~300ms) is deferred until release so tracking never stalls.
                if (!following) {
                    cancelFlush();
                    discardHeld();
                    following = true;
                    dragContentView = activity.findViewById(ID_CONTENT);
                }
                followDx = dx < 0f ? 0f : dx;
                if (dragContentView != null) {
                    dragContentView.setTranslationX(followDx);
                }
                return true;
            }

            if (ax >= slop) {
                cancelFlush();
                try {
                    HDPlayerPortraitHelper.onPanelSwipe(activity, expanded);
                } catch (Throwable ignored) {
                }
                triggered = true;
                discardHeld();
                return true;
            }
            addHeld(ev);
            return true;"""
assert old_trigger in s, 'MOVE trigger block missing'
s = s.replace(old_trigger, new_trigger, 1)

# 6) UP: commit or spring back
old_up = """        if (action == MotionEvent.ACTION_UP) {
            cancelFlush();
            if (!panelDir) {
                startReplay(ev);
                return true;
            }
            discardHeld();
            tracking = false;
            panelDir = false;
            return true;
        }"""
new_up = """        if (action == MotionEvent.ACTION_UP) {
            cancelFlush();
            if (!panelDir) {
                startReplay(ev);
                return true;
            }
            discardHeld();
            tracking = false;
            panelDir = false;
            if (following) {
                View cv = dragContentView;
                float dxFinal = followDx;
                boolean collapse = cv != null && dxFinal >= cv.getWidth() * 0.22f;
                following = false;
                followDx = 0f;
                dragContentView = null;
                if (collapse) {
                    if (cv != null) {
                        try { cv.setTranslationX(0f); } catch (Throwable ignored) {}
                    }
                    try {
                        HDResponsiveUi.dbg("follow drag collapse dx=" + dxFinal);
                        HDPlayerPortraitHelper.onPanelSwipe(activity, true);
                    } catch (Throwable ignored) {
                    }
                } else if (cv != null) {
                    try { cv.animate().translationX(0f).setDuration(140L).start(); } catch (Throwable ignored) {}
                }
            }
            return true;
        }"""
assert old_up in s, 'UP block missing'
s = s.replace(old_up, new_up, 1)

# 7) CANCEL
old_cancel = """        if (action == MotionEvent.ACTION_CANCEL) {
            cancelFlush();
            discardHeld();
            tracking = false;
            panelDir = false;
            return true;
        }"""
new_cancel = """        if (action == MotionEvent.ACTION_CANCEL) {
            cancelFlush();
            discardHeld();
            tracking = false;
            panelDir = false;
            resetFollow(true);
            return true;
        }"""
assert old_cancel in s, 'CANCEL block missing'
s = s.replace(old_cancel, new_cancel, 1)

open(SP, 'w', encoding='utf-8').write(s)
print('APPLIED [ui25] follow-finger landscape intro panel collapse')
