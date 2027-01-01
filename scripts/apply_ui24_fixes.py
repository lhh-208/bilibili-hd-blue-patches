#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ui24: Fix portrait-vertical-fullscreen -> gyroscope landscape -> repeated intro swipe ANR/crash.

Root causes fixed (proven by StackOverflow + ANR reproduction on device):
1. HDPanelAnimator.setCollapsed called repo.g() synchronously -> nq1.a.v fired
   HDPlayerPortraitHelper.onScreenStateFullscreen(false) re-entrantly -> restorePanelLayoutAfterFullscreen
   saw content_container still GONE -> called expandInstant -> setCollapsed -> repo.g() again ->
   infinite synchronous recursion on main thread (ANR 5s + StackOverflow crash).
   -> Add sInNativeSwitch finally-guard and short same-target debounce in HDPanelAnimator.
   -> Make restorePanelLayoutAfterFullscreen post a delayed, non-recursive check instead of
      calling expandInstant inside the repo callback stack.
2. revealPanelFromFullscreen used activity.onBackPressed() and allowed repeated calls -> extra
   BACK presses popped HDUnitedBizDetailsActivity off the back stack (dropped user back to home).
   -> Guard with sPanelRevealPending, use native repo setCollapsed(false) directly (no Activity
      back-stack navigation), no blind onBackPressed retries.
3. Stale forced-portrait restore on fullscreen exit forced PORTRAIT even after user physically
   rotated device to landscape (gyroscope fight).
   -> Consult physical display rotation (Surface.ROTATION_0/180 portrait, 90/270 landscape):
      only restore PORTRAIT when device is physically held portrait; otherwise follow gyroscope
      (FULL_USER) and keep landscape half-screen layout.
4. Orientation decisions used mixed sources (Resources.getSystem() global lagging config vs
   Activity config). Add HDResponsiveUi orientation-change timestamp + isInOrientationTransition()
   (500ms settle cooldown), use Activity configuration in swipe/panel classes, debounce onPanelSwipe.
Idempotent via marker hdUi24OrientSync in all touched Java files.
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# hdUi30Gate: committed scripts/java/*.java are already the post-ui26-revert state. These historical
# panel-animation experiments assume pre-revert Java sources and would overwrite / re-slice them
# (e.g. ui22 drops ~33KB of HDPlayerPortraitHelper), breaking fresh rebuilds. Skip when ui26 is in.
_ANIM_JAVA_GATE = os.path.join(ROOT, 'scripts/java/com/bilibili/ship/theseus/hd/detail/HDPanelAnimator.java')
try:
    if 'hdUi26RevertAnim' in open(_ANIM_JAVA_GATE, encoding='utf-8').read():
        print('SKIP [ui24] obsolete panel-animation experiment (ui26 revert already present in Java sources)')
        sys.exit(0)
except OSError:
    pass

P_ANIM = os.path.join(ROOT, 'scripts/java/com/bilibili/ship/theseus/hd/detail/HDPanelAnimator.java')
P_HELP = os.path.join(ROOT, 'scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java')
P_RESP = os.path.join(ROOT, 'scripts/java/tv/danmaku/bilibilihd/ui/HDResponsiveUi.java')
P_SWIP = os.path.join(ROOT, 'scripts/java/tv/danmaku/bilibilihd/ui/HDIntroSwipeHelper.java')
MARK = 'hdUi24OrientSync'

anim = open(P_ANIM, encoding='utf-8').read()
help_ = open(P_HELP, encoding='utf-8').read()
resp = open(P_RESP, encoding='utf-8').read()
swip = open(P_SWIP, encoding='utf-8').read()

if all(MARK in s for s in (anim, help_, resp, swip)):
    print('SKIP [ui24] orientation/panel sync already applied')
    sys.exit(0)

# ---------------------------------------------------------------- 1. HDResponsiveUi: orientation memory + transition cooldown
assert 'public static void onConfigChanged(Activity activity)' in resp
assert 'private static void schedule(final Activity activity, long delay)' in resp
resp = resp.replace(
    '    public static void onConfigChanged(Activity activity) {\n        schedule(activity, 0L);',
    '    private static long sLastOrientChangeMs = 0L; // ' + MARK + '\n'
    '    private static boolean sLastKnownOrientPortrait = false;\n'
    '    private static boolean sHasKnownOrient = false;\n'
    '    public static void onConfigChanged(Activity activity) {\n'
    '        noteOrientationConfig(activity);\n'
    '        schedule(activity, 0L);',
    1
)

schedule_anchor = '    private static void schedule(final Activity activity, long delay) {'
orient_helpers = '''    private static void noteOrientationConfig(Activity activity) {
        try {
            if (activity == null) return;
            Configuration cfg = activity.getResources().getConfiguration();
            if (cfg != null && (cfg.orientation == Configuration.ORIENTATION_PORTRAIT || cfg.orientation == Configuration.ORIENTATION_LANDSCAPE)) {
                boolean p = cfg.orientation == Configuration.ORIENTATION_PORTRAIT;
                if (!sHasKnownOrient || p != sLastKnownOrientPortrait) {
                    sLastOrientChangeMs = android.os.SystemClock.uptimeMillis();
                    sLastKnownOrientPortrait = p;
                    sHasKnownOrient = true;
                    dbg("orient state change -> portrait=" + p);
                }
            }
        } catch (Throwable ignored) {
        }
    }

    /** True while a gyroscope/config orientation change is still settling (500ms cooldown). */
    public static boolean isInOrientationTransition() {
        return sLastOrientChangeMs > 0L && (android.os.SystemClock.uptimeMillis() - sLastOrientChangeMs) < 500L;
    }

    /** Consistent per-activity portrait flag (not lagging global Resources.getSystem()). */
    public static boolean isActivityConfigPortrait(Activity activity) {
        try {
            if (activity != null) {
                Configuration cfg = activity.getResources().getConfiguration();
                if (cfg != null && (cfg.orientation == Configuration.ORIENTATION_PORTRAIT || cfg.orientation == Configuration.ORIENTATION_LANDSCAPE)) {
                    return cfg.orientation == Configuration.ORIENTATION_PORTRAIT;
                }
            }
        } catch (Throwable ignored) {
        }
        return isPortrait();
    }

''' + schedule_anchor
assert schedule_anchor in resp
resp = resp.replace(schedule_anchor, orient_helpers, 1)

# Also record orientation memory in applyNow (covers callers without direct onConfigChanged)
apply_now_sig = '    public static void applyNow(Activity activity) {\n        if (activity == null || activity.isFinishing()) {\n            return;\n        }'
assert apply_now_sig in resp
resp = resp.replace(apply_now_sig, apply_now_sig + '\n        noteOrientationConfig(activity);', 1)
open(P_RESP, 'w', encoding='utf-8').write(resp)

# ---------------------------------------------------------------- 2. HDPanelAnimator: re-entrancy guard + finally + debounce
# Locate setCollapsed by prefix: the ui16 stage-overlay template declares its parameters final
# ("setCollapsed(final Activity activity, final boolean collapse)"), older templates do not.
old_set = anim[anim.index('    public static void setCollapsed('):anim.index('    public static void expandInstant(Activity activity) {')]
new_set = '''    private static boolean sInNativeSwitch; // ''' + MARK + '''
    private static long sLastSwitchMs;
    private static boolean sLastSwitchTarget;

    public static void setCollapsed(Activity activity, boolean collapse) {
        if (activity == null || tv.danmaku.bilibilihd.ui.HDResponsiveUi.isActivityConfigPortrait(activity)) {
            return;
        }
        if (sInNativeSwitch) {
            tv.danmaku.bilibilihd.ui.HDResponsiveUi.dbg("setCollapsed ignored: reentrant native switch");
            return;
        }
        long now = android.os.SystemClock.uptimeMillis();
        // Coalesce duplicate rapid same-target requests during a transition.
        if (sLastSwitchMs != 0L && (now - sLastSwitchMs) < 350L && sLastSwitchTarget == collapse) {
            tv.danmaku.bilibilihd.ui.HDResponsiveUi.dbg("setCollapsed ignored: debounce target=" + collapse);
            return;
        }
        sLastSwitchMs = now;
        sLastSwitchTarget = collapse;

        final View content = activity.findViewById(ID_CONTENT);
        final View coord = activity.findViewById(ID_COORD);

        sInNativeSwitch = true;
        try {
            if (collapse && content != null && coord != null && content.getVisibility() == View.VISIBLE) {
                startCardGhost(content, coord);
            } else {
                clearGhost();
            }

            Object repo = findRepo(activity);
            if (repo != null) {
                try {
                    Method m = repo.getClass().getMethod(collapse ? "e" : "g");
                    m.setAccessible(true);
                    m.invoke(repo);
                    Log.i("ui14repo", "native switch ok: repo=" + repo.getClass().getName() + " method=" + (collapse ? "e" : "g"));
                    if (collapse && coord != null) {
                        scheduleGhostRelease(coord);
                    }
                    return;
                } catch (Throwable t) {
                    Log.w("ui14repo", "native invoke failed, fallback: " + t);
                }
            }
            clearGhost();
            applyStableNow(content, coord, collapse);
        } finally {
            sInNativeSwitch = false;
        }
    }

'''
anim = anim.replace(old_set, new_set, 1)
assert MARK in anim
open(P_ANIM, 'w', encoding='utf-8').write(anim)

# ---------------------------------------------------------------- 3. HDPlayerPortraitHelper: non-recursive restore, safe reveal, gyro-aware exit, swipe debounce
# 3a. restorePanelLayoutAfterFullscreen -> delayed non-recursive restore
r0 = help_.index('    private static void restorePanelLayoutAfterFullscreen() {')
r1 = help_.index('    /** True when the intro panel is visible and actually on screen', r0)
new_restore = '''    private static boolean sFsRestoreScheduled;

    private static void restorePanelLayoutAfterFullscreen() {
        final Activity a = sPlayerActivity != null ? sPlayerActivity.get() : null;
        if (a == null || a.isFinishing()) {
            return;
        }
        if (sFsRestoreScheduled) {
            return;
        }
        sFsRestoreScheduled = true;
        sHandler.postDelayed(new Runnable() {
            @Override
            public void run() {
                sFsRestoreScheduled = false;
                try {
                    if (a.isFinishing() || isFullscreenMode(a)) {
                        return;
                    }
                    // Only handle landscape half-screen panel restore here; portrait split uses apply().
                    if (isActivityPortraitLocal(a)) {
                        return;
                    }
                    View content = a.findViewById(ID_CONTENT);
                    if (content == null) {
                        return;
                    }
                    if (content.getVisibility() != View.VISIBLE || isPanelOffscreen(a)) {
                        HDResponsiveUi.dbg("fullscreen exit (delayed): restore half-screen panel once");
                        HDPanelAnimator.setCollapsed(a, false);
                    }
                } catch (Throwable ignored) {
                }
            }
        }, 220L);
    }

'''
help_ = help_[:r0] + new_restore + help_[r1:]

# 3b. onPanelSwipe debounce + transition cooldown; reveal without Activity.onBackPressed()
p0 = help_.index('    public static void onPanelSwipe(Activity activity, boolean collapse) {')
p1 = help_.index('    private static Activity findActivity(Context ctx) {', p0)
new_swipe_and_reveal = '''    private static long sLastPanelSwipeMs;

    public static void onPanelSwipe(Activity activity, boolean collapse) {
        if (activity == null) {
            return;
        }
        try {
            long now = android.os.SystemClock.uptimeMillis();
            if (HDResponsiveUi.isInOrientationTransition()) {
                HDResponsiveUi.dbg("onPanelSwipe ignored: orientation transition cooling");
                return;
            }
            if (now - sLastPanelSwipeMs < 650L) {
                HDResponsiveUi.dbg("onPanelSwipe ignored: debounce");
                return;
            }
        } catch (Throwable ignored) {
        }
        try {
            HDResponsiveUi.dbg("onPanelSwipe collapse=" + collapse + " offscreen=" + isPanelOffscreen(activity)
                    + " fullscreen=" + sFullscreenActive);
        } catch (Throwable ignored) {
        }
        try {
            if (!collapse && (sFullscreenActive || isPanelOffscreen(activity) || isFullscreenMode(activity))) {
                sLastPanelSwipeMs = android.os.SystemClock.uptimeMillis();
                revealPanelFromFullscreen(activity);
                return;
            }
        } catch (Throwable ignored) {
        }
        sLastPanelSwipeMs = android.os.SystemClock.uptimeMillis();
        try {
            HDPanelAnimator.setCollapsed(activity, collapse);
        } catch (Throwable ignored) {
        }
    }

    private static void revealPanelFromFullscreen(final Activity activity) {
        if (activity == null || activity.isFinishing()) {
            return;
        }
        if (sPanelRevealPending) {
            HDResponsiveUi.dbg("panel reveal ignored: already pending");
            return;
        }
        sPanelRevealPending = true;
        HDResponsiveUi.dbg("panel reveal from fullscreen via native repo (no Activity BACK)");
        try {
            // Native repo g() switches ScreenState to half-screen directly; avoids activity.onBackPressed()
            // which would pop the detail Activity off the task stack if fullscreen already exited.
            HDPanelAnimator.setCollapsed(activity, false);
        } catch (Throwable ignored) {
        }
        sHandler.postDelayed(new Runnable() {
            @Override
            public void run() {
                if (!sPanelRevealPending) {
                    return;
                }
                sPanelRevealPending = false;
                try {
                    if (activity.isFinishing()) {
                        return;
                    }
                    if (isFullscreenMode(activity) || HDResponsiveUi.isInOrientationTransition()) {
                        // Still transitioning; do one non-recursive coalesced expand later.
                        HDResponsiveUi.dbg("panel reveal fallback: retry setCollapsed once");
                        HDPanelAnimator.setCollapsed(activity, false);
                    } else {
                        HDPanelAnimator.setCollapsed(activity, false);
                    }
                } catch (Throwable ignored) {
                }
            }
        }, 550L);
    }

'''
help_ = help_[:p0] + new_swipe_and_reveal + help_[p1:]

# 3c. onScreenStateFullscreen(false): forced-landscape exit respects current physical device rotation
anchor_forced_exit = '''        sForcedFullscreenLandscape = false;
        final Activity a = sPlayerActivity != null ? sPlayerActivity.get() : null;
        if (a == null || a.isFinishing()) {
            return;
        }'''
assert anchor_forced_exit in help_, 'forced exit anchor missing'
new_forced_exit = '''        final Activity a = sPlayerActivity != null ? sPlayerActivity.get() : null;
        if (a == null || a.isFinishing()) {
            sForcedFullscreenLandscape = false;
            return;
        }
        // hdUi24OrientSync: respect the device's current physical gyroscope/display orientation.
        // Only force PORTRAIT restore if the user is still physically holding the device upright.
        boolean physicallyPortrait = true;
        try {
            int rot = a.getWindowManager().getDefaultDisplay().getRotation();
            physicallyPortrait = (rot == android.view.Surface.ROTATION_0 || rot == android.view.Surface.ROTATION_180);
        } catch (Throwable ignored) {
        }
        if (!physicallyPortrait) {
            sForcedFullscreenLandscape = false;
            sRestoringPortrait = false;
            HDResponsiveUi.dbg("fs exit: device physically landscape -> follow gyro (FULL_USER), keep landscape half-screen");
            try {
                a.setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_FULL_USER);
            } catch (Throwable ignored) {
            }
            scheduleExpandDelayed();
            return;
        }
        sForcedFullscreenLandscape = false;'''
help_ = help_.replace(anchor_forced_exit, new_forced_exit, 1)

# Also add sFsRestoreScheduled reset when entering fullscreen so fresh exit can schedule restore
help_ = help_.replace('''        if (fullscreen) {
            sPanelRevealPending = false;''', '''        if (fullscreen) {
            sPanelRevealPending = false;
            sFsRestoreScheduled = false;''', 1)

# Also use consistent activity-config portrait check in isFullscreenMode / HDResponsiveUi callers? apply already uses portrait param.
assert MARK in help_
open(P_HELP, 'w', encoding='utf-8').write(help_)

# ---------------------------------------------------------------- 4. HDIntroSwipeHelper: use activity config portrait + skip interception during orientation transition
sw_anchor = '''        if (HDResponsiveUi.isPortrait()) {
            HDResponsiveUi.dbg("swipe ignore: portrait");
            return false;
        }'''
assert sw_anchor in swip, 'swipe portrait block anchor missing'
new_sw_block = '''        if (HDResponsiveUi.isActivityConfigPortrait(activity)) {
            HDResponsiveUi.dbg("swipe ignore: activity portrait");
            return false;
        }
        if (HDResponsiveUi.isInOrientationTransition()) {
            HDResponsiveUi.dbg("swipe ignore: orientation transition settling");
            return false;
        }'''
swip = swip.replace(sw_anchor, new_sw_block, 1)

# Reset any in-flight tracking when orientation changes mid-gesture so held DOWN never leaks stuck
tracker_reset_anchor = '''        if (!tracking) {
            return false;
        }'''
new_tracker_reset = '''        if (HDResponsiveUi.isInOrientationTransition()) {
            if (tracking) {
                tracking = false;
                triggered = false;
                panelDir = false;
                try { cancelFlush(); } catch (Throwable ignored) {}
                discardHeld();
            }
            return false;
        }

''' + tracker_reset_anchor
assert tracker_reset_anchor in swip
swip = swip.replace(tracker_reset_anchor, new_tracker_reset, 1)

# Marker comment in swipe file for idempotency check
swip = swip.replace('    private static boolean directReplay;', '    private static boolean directReplay; // ' + MARK, 1)
assert MARK in swip
open(P_SWIP, 'w', encoding='utf-8').write(swip)

print('APPLIED [ui24] gyro/orientation state sync + non-recursive panel/fullscreen restore + gesture debounce')
