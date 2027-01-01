#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui20: Fix fullscreen viewport stuck at half-screen/custom pixel height after portrait entry.

- In fullscreen (native ScreenState fullscreen or FLAG_FULLSCREEN), coordinator_layout is
  constrained to all four sides of its parent (width=0, height=0) and inner video_area,
  video_container, float layer are reset to MATCH_PARENT with NaN aspect ratio, so the video
  actually fills the fullscreen window instead of staying at sVideoH / sCustomVideoH.
- Guard applies fullscreen LP only when LP drifted (no layout loop).
- Outside fullscreen in portrait, restores portrait LP + inner video height, and resets any
  leftover custom drag height when the current video is not VERTICAL (throttled check).
- onScreenStateFullscreen schedules post-exit portrait restore.
Idempotent via marker hdUi20FullscreenLp.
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
        print('SKIP [ui20] obsolete panel-animation experiment (ui26 revert already present in Java sources)')
        sys.exit(0)
except OSError:
    pass

HELPER_REL = 'scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java'
MARKER = 'hdUi20FullscreenLp'

FULL_METHODS = '''    // --- hdUi20FullscreenLp ---
    private static long sLastFsLpApply;
    private static long sLastVertCheck;
    private static boolean sLastKnownVertical;

    private static boolean isActivityPortraitLocal(Activity activity) {
        try {
            Configuration cfg = activity.getResources().getConfiguration();
            return cfg != null && cfg.orientation == Configuration.ORIENTATION_PORTRAIT;
        } catch (Throwable ignored) {
            return true;
        }
    }

    private static void applyFullscreenLp(Activity activity, View coord, View content) {
        long now = SystemClock.uptimeMillis();
        if (now - sLastFsLpApply < 120L) {
            return;
        }
        sLastFsLpApply = now;
        try {
            Object clp = coord.getLayoutParams();
            if (isConstraintLp(clp)) {
                ViewGroup.LayoutParams vglp = (ViewGroup.LayoutParams) clp;
                boolean dirty = vglp.height != 0 || vglp.width != 0
                        || getIntField(clp, "bottomToBottom") != PARENT
                        || getIntField(clp, "topToTop") != PARENT
                        || getIntField(clp, "rightToRight") != PARENT
                        || getIntField(clp, "leftToLeft") != PARENT
                        || getIntField(clp, "rightToLeft") != UNSET
                        || getIntField(clp, "topToBottom") != UNSET;
                if (dirty) {
                    vglp.width = 0;
                    vglp.height = 0;
                    setIntField(clp, "leftToLeft", PARENT);
                    setIntField(clp, "leftToRight", UNSET);
                    setIntField(clp, "rightToRight", PARENT);
                    setIntField(clp, "rightToLeft", UNSET);
                    setIntField(clp, "topToTop", PARENT);
                    setIntField(clp, "topToBottom", UNSET);
                    setIntField(clp, "bottomToBottom", PARENT);
                    setIntField(clp, "bottomToTop", UNSET);
                    resolveLp(coord, clp);
                    coord.setLayoutParams(vglp);
                }
            }
            if (coord.getVisibility() != View.VISIBLE) {
                coord.setVisibility(View.VISIBLE);
            }
            int[] ids = new int[] { 0x7f093e42, 0x7f093e4b, 0x7f093e43 };
            for (int id : ids) {
                View v = coord.findViewById(id);
                if (v == null) continue;
                ViewGroup.LayoutParams lp = v.getLayoutParams();
                if (lp != null && (lp.height != ViewGroup.LayoutParams.MATCH_PARENT || lp.width != ViewGroup.LayoutParams.MATCH_PARENT)) {
                    lp.width = ViewGroup.LayoutParams.MATCH_PARENT;
                    lp.height = ViewGroup.LayoutParams.MATCH_PARENT;
                    v.setLayoutParams(lp);
                }
                resetAspectNaN(v);
            }
            sLastInnerH = -1;
        } catch (Throwable ignored) {
        }
    }

    private static void resetAspectNaN(View v) {
        try {
            Method m = v.getClass().getMethod("getAspectRatio");
            Object cur = m.invoke(v);
            if (cur instanceof Float && !Float.isNaN(((Float) cur).floatValue())) {
                Method s = v.getClass().getMethod("setAspectRatio", float.class);
                s.invoke(v, Float.valueOf(Float.NaN));
            }
        } catch (Throwable ignored) {
            try {
                Method s = v.getClass().getMethod("setAspectRatio", float.class);
                s.invoke(v, Float.valueOf(Float.NaN));
            } catch (Throwable ignored2) {
            }
        }
    }

    private static void maintainNonFullscreenHeight(Activity activity, View coord) {
        try {
            if (sCustomVideoH > 0) {
                long now = SystemClock.uptimeMillis();
                if (now - sLastVertCheck > 400L) {
                    sLastVertCheck = now;
                    sLastKnownVertical = isVerticalVideoInActivity(activity);
                }
                if (!sLastKnownVertical && sCustomVideoH != 0) {
                    sCustomVideoH = 0;
                    sVideoH = defaultPortraitVideoH(activity);
                    sLastInnerH = -1;
                }
            }
        } catch (Throwable ignored) {
        }
    }
'''

r_path = os.path.join(ROOT, HELPER_REL)
sh = open(r_path, encoding='utf-8').read()
if MARKER in sh:
    print('SKIP [ui20] already applied')
    sys.exit(0)

# 1. reset inner helper: set aspect ratio properly and also width MATCH_PARENT when resetting
old_inner = '''    private static void applyInnerVideoHeight(View coord, int newH) {
        int[] ids = new int[] { 0x7f093e42, 0x7f093e4b, 0x7f093e43 };
        for (int id : ids) {
            View v = coord.findViewById(id);
            if (v == null) continue;
            ViewGroup.LayoutParams lp = v.getLayoutParams();
            if (lp != null) {
                lp.height = newH;
                v.setLayoutParams(lp);
            }
            v.requestLayout();
        }'''
new_inner = '''    private static void applyInnerVideoHeight(View coord, int newH) {
        int[] ids = new int[] { 0x7f093e42, 0x7f093e4b, 0x7f093e43 };
        for (int id : ids) {
            View v = coord.findViewById(id);
            if (v == null) continue;
            ViewGroup.LayoutParams lp = v.getLayoutParams();
            if (lp != null) {
                lp.height = newH;
                if (id != 0x7f093e42) lp.width = ViewGroup.LayoutParams.MATCH_PARENT;
                v.setLayoutParams(lp);
            }
            v.requestLayout();
        }'''
assert old_inner in sh, 'applyInnerVideoHeight loop not found'
sh = sh.replace(old_inner, new_inner, 1)

# 2. Insert FULL_METHODS before applyPortraitLp
anchor_lp = '    private static void applyPortraitLp(View coord, View content) {'
assert anchor_lp in sh
sh = sh.replace(anchor_lp, FULL_METHODS + anchor_lp, 1)

# 3. apply() fullscreen branch: applyFullscreenLp instead of plain return; non-fullscreen maintain height
old_apply_fs = '''                if (isFullscreenMode(activity)) {
                    return;
                }'''
new_apply_fs = '''                if (isFullscreenMode(activity)) {
                    applyFullscreenLp(activity, coord, content);
                    return;
                }
                maintainNonFullscreenHeight(activity, coord);'''
assert old_apply_fs in sh, 'apply fs block not found'
sh = sh.replace(old_apply_fs, new_apply_fs, 1)

# 4. onGlobalLayout guard: apply fullscreen LP when in fullscreen, maintain height otherwise
old_guard_fs = '''                if (isFullscreenMode(a)) {
                    return;
                }
                syncPages();'''
new_guard_fs = '''                if (isFullscreenMode(a)) {
                    applyFullscreenLp(a, sCoordRef, sContentRef);
                    return;
                }
                maintainNonFullscreenHeight(a, sCoordRef);
                syncPages();'''
assert old_guard_fs in sh, 'guard fs block not found'
sh = sh.replace(old_guard_fs, new_guard_fs, 1)

# Also ensure when !sEntered yet in fullscreen (unlikely) apply handles gracefully
# 5. onScreenStateFullscreen: reset inner tracker and post portrait restore on exit
old_ss = '''        sFullscreenActive = fullscreen;'''
new_ss = '''        sFullscreenActive = fullscreen;
        sLastInnerH = -1;'''
assert old_ss in sh, 'sFullscreenActive anchor missing'
sh = sh.replace(old_ss, new_ss, 1)

old_exit_branch = '''        sPanelRevealPending = false;
        try {
            restorePanelLayoutAfterFullscreen();
        } catch (Throwable ignored) {
        }'''
new_exit_branch = '''        sPanelRevealPending = false;
        sLastInnerH = -1;
        try {
            restorePanelLayoutAfterFullscreen();
        } catch (Throwable ignored) {
        }
        final Activity exitAct = sPlayerActivity != null ? sPlayerActivity.get() : null;
        if (exitAct != null && !exitAct.isFinishing()) {
            for (long dly : new long[] { 150L, 450L, 900L }) {
                sHandler.postDelayed(new Runnable() {
                    @Override
                    public void run() {
                        try {
                            if (!exitAct.isFinishing() && isActivityPortraitLocal(exitAct) && !isFullscreenMode(exitAct)) {
                                apply(exitAct, true);
                                View c0 = exitAct.findViewById(ID_COORD);
                                View ct0 = exitAct.findViewById(ID_CONTENT);
                                if (c0 != null && ct0 != null && sEntered) {
                                    if (sVideoH <= 0) sVideoH = defaultPortraitVideoH(exitAct);
                                    applyInnerVideoHeight(c0, sVideoH);
                                    applyPortraitLp(c0, ct0);
                                    sLastInnerH = sVideoH;
                                }
                            }
                        } catch (Throwable ignored) {
                        }
                    }
                }, dly);
            }
        }'''
assert old_exit_branch in sh, 'exit branch block not found'
sh = sh.replace(old_exit_branch, new_exit_branch, 1)

open(r_path, 'w', encoding='utf-8').write(sh)
print('APPLIED [ui20] fullscreen viewport LP fix')
