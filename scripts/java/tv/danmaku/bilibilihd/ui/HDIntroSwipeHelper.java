package tv.danmaku.bilibilihd.ui;

import android.app.Activity;
import android.os.Handler;
import android.os.Looper;
import android.view.MotionEvent;
import android.view.View;

import java.util.ArrayList;

/**
 * Player page intro panel swipe gesture helper (replaces the smali HDIntroPanelSwipeHelper onTouch
 * flow at the HDUnitedBizDetailsActivity dispatchTouchEvent hook).
 *
 * Behaviour:
 *  - Only active in landscape (portrait split layout has no side intro panel).
 *  - Expanded panel: touches on the video area (left of content_container) are tracked; a swipe
 *    to the right collapses the panel. Touches inside the intro card are left alone.
 *  - Collapsed panel (or fullscreen where the card is pushed off-screen): a swipe to the left
 *    anywhere over the video area reveals the panel.
 *  - Events are held for the first few dp of movement so a panel swipe never leaks into the
 *    player's seek gesture. If the finger stays still (no direction decided), the held events are
 *    flushed to the normal touch pipeline after LONG_PRESS_FLUSH_MS so that the player's long-press
 *    2x speed gesture keeps working.
 */
public final class HDIntroSwipeHelper {

    private static final int ID_CONTENT = 0x7f090931;
    private static final int ID_COORD = 0x7f090978;

    /** Hold still this long without movement -> hand the held DOWN/MOVE stream back to the player. */
    private static final long LONG_PRESS_FLUSH_MS = 150L;

    private static final ArrayList<MotionEvent> pending = new ArrayList<MotionEvent>();
    private static boolean tracking;
    private static boolean triggered;
    private static boolean panelDir;
    private static boolean expanded;
    private static boolean replaying;
    private static boolean directReplay; // hdUi24OrientSync
    // hdUi25FollowDrag: follow-finger collapse for the expanded landscape intro panel
    private static View dragContentView;
    private static boolean following;
    private static float followDx;
    private static float downX;
    private static float downY;
    private static float slop;
    private static float dirSlop;
    private static Activity trackedActivity;

    private static final Handler HANDLER = new Handler(Looper.getMainLooper());
    private static final Runnable FLUSH_RUNNABLE = new Runnable() {
        @Override
        public void run() {
            try {
                flushHeldToApp();
            } catch (Throwable ignored) {
            }
        }
    };

    private HDIntroSwipeHelper() {
    }

    private static void addHeld(MotionEvent ev) {
        if (ev == null) {
            return;
        }
        try {
            MotionEvent copy = MotionEvent.obtain(ev);
            if (copy != null) {
                pending.add(copy);
            }
        } catch (Throwable ignored) {
        }
    }

    private static void discardHeld() {
        replaying = false;
        for (int i = pending.size() - 1; i >= 0; i--) {
            try {
                pending.remove(i).recycle();
            } catch (Throwable ignored) {
            }
        }
        pending.clear();
    }

    public static MotionEvent nextReplay() {
        if (!replaying) {
            return null;
        }
        if (pending.isEmpty()) {
            replaying = false;
            return null;
        }
        return pending.remove(0);
    }

    private static void cancelFlush() {
        try {
            HANDLER.removeCallbacks(FLUSH_RUNNABLE);
        } catch (Throwable ignored) {
        }
    }

    private static void startReplay(MotionEvent ev) {
        addHeld(ev);
        replaying = true;
        tracking = false;
        triggered = false;
        panelDir = false;
        cancelFlush();
    }

    /**
     * The finger has been held still (no swipe direction decided yet): hand the held DOWN/MOVE
     * events to the app so taps/long-press (2x speed) still work. Re-injects through
     * Activity.dispatchTouchEvent(); the hook sees directReplay and forwards straight to super.
     */
    private static void flushHeldToApp() {
        if (!tracking || triggered || panelDir) {
            return;
        }
        Activity act = trackedActivity;
        tracking = false;
        cancelFlush();
        ArrayList<MotionEvent> copy = new ArrayList<MotionEvent>(pending);
        pending.clear();
        if (act == null) {
            for (int i = 0; i < copy.size(); i++) {
                try {
                    copy.get(i).recycle();
                } catch (Throwable ignored) {
                }
            }
            return;
        }
        directReplay = true;
        try {
            for (int i = 0; i < copy.size(); i++) {
                MotionEvent e = copy.get(i);
                try {
                    act.dispatchTouchEvent(e);
                } catch (Throwable ignored) {
                }
                try {
                    e.recycle();
                } catch (Throwable ignored) {
                }
            }
        } finally {
            directReplay = false;
        }
    }

    private static void resetFollow(boolean animateBack) {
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

    public static boolean onTouch(Activity activity, MotionEvent ev) {
        try {
            return handleTouch(activity, ev);
        } catch (Throwable t) {
            return false;
        }
    }

    private static boolean handleTouch(Activity activity, MotionEvent ev) {
        if (directReplay) {
            return false;
        }
        if (activity == null || ev == null) {
            return false;
        }
        if (HDResponsiveUi.isActivityConfigPortrait(activity)) {
            HDResponsiveUi.dbg("swipe ignore: activity portrait");
            return false;
        }
        if (HDResponsiveUi.isInOrientationTransition()) {
            HDResponsiveUi.dbg("swipe ignore: orientation transition settling");
            return false;
        }

        int action = ev.getActionMasked();

        if (action == MotionEvent.ACTION_DOWN) {
            cancelFlush();
            discardHeld();
            resetFollow(false);
            triggered = false;
            tracking = false;
            panelDir = false;

            // hdUi17BottomQuarterSeek: bottom 1/5 of screen belongs exclusively to player progress/seek.
            float hdWinH = activity.getWindow().getDecorView().getHeight();
            if (hdWinH <= 0) {
                hdWinH = activity.getResources().getDisplayMetrics().heightPixels;
            }
            if (hdWinH > 0 && ev.getY() >= hdWinH * 0.8f) {
                HDResponsiveUi.dbg("swipe skip bottom 1/5 y=" + ev.getY() + " h=" + hdWinH);
                return false;
            }

            View content = activity.findViewById(ID_CONTENT);
            if (content == null) {
                HDResponsiveUi.dbg("swipe ignore: content null");
                return false;
            }
            View coord = activity.findViewById(ID_COORD);
            if (coord == null) {
                HDResponsiveUi.dbg("swipe ignore: coord null");
                return false;
            }

            expanded = HDPlayerPortraitHelper.isPanelExpandedForSwipe(activity);
            float x = ev.getX();
            float y = ev.getY();
            downX = x;
            downY = y;

            float density;
            try {
                density = activity.getResources().getDisplayMetrics().density;
            } catch (Throwable t) {
                return false;
            }
            slop = 18f * density; // hdUi14SmoothPanel
            dirSlop = 8f * density;

            boolean eligible;
            if (expanded) {
                // Video area only: exclude the intro card region (content_container).
                int[] loc = new int[2];
                content.getLocationInWindow(loc);
                eligible = x < (float) loc[0];
            } else {
                // Collapsed / fullscreen: the whole video playback area is active.
                eligible = true;
            }
            if (!eligible) {
                HDResponsiveUi.dbg("swipe down ineligible x=" + x + " expanded=" + expanded);
                return false;
            }

            HDResponsiveUi.dbg("swipe down x=" + x + " expanded=" + expanded + " vis=" + content.getVisibility());
            tracking = true;
            trackedActivity = activity;
            addHeld(ev);
            try {
                HANDLER.postDelayed(FLUSH_RUNNABLE, LONG_PRESS_FLUSH_MS);
            } catch (Throwable ignored) {
            }
            return true;
        }

        if (HDResponsiveUi.isInOrientationTransition()) {
            if (tracking) {
                tracking = false;
                triggered = false;
                panelDir = false;
                try { cancelFlush(); } catch (Throwable ignored) {}
                discardHeld();
            }
            resetFollow(true);
            return false;
        }

        if (!tracking) {
            return false;
        }

        if (triggered) {
            if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
                tracking = false;
                triggered = false;
                panelDir = false;
                discardHeld();
            }
            return true;
        }

        if (action == MotionEvent.ACTION_MOVE) {
            if (ev.getPointerCount() > 1) {
                startReplay(ev);
                return true;
            }
            float x = ev.getX();
            float y = ev.getY();
            float dx = x - downX;
            float dy = y - downY;
            float ax = Math.abs(dx);
            float ay = Math.abs(dy);

            if (!panelDir) {
                if (ax < dirSlop && ay < dirSlop) {
                    addHeld(ev);
                    return true;
                }
                if (ax < 1.4f * ay) {
                    startReplay(ev);
                    return true;
                }
                if (expanded) {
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
            }

            if (expanded) {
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
            return true;
        }

        if (action == MotionEvent.ACTION_UP) {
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
        }

        if (action == MotionEvent.ACTION_CANCEL) {
            cancelFlush();
            discardHeld();
            tracking = false;
            panelDir = false;
            resetFollow(true);
            return true;
        }

        startReplay(ev);
        return true;
    }
}
