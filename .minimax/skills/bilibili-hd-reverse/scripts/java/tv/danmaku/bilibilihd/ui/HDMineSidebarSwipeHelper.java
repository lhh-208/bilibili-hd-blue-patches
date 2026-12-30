package tv.danmaku.bilibilihd.ui;

import android.app.Activity;
import android.graphics.Rect;
import android.os.Build;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewParent;
import android.view.Window;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.Collections;

/**
 * Horizontal swipe gesture for the "Mine" page left sidebar card.
 *
 * Swiping left on the expanded sidebar (or its collapse button) collapses it; swiping right on the
 * collapsed left-edge toggle strip expands it. The gesture reuses the app's own toggle button
 * (performClick) so the native 220 ms slide animation, label ("收起"/"展开") and content padding
 * switch stay identical. Ordinary taps, vertical scrolls and all touches outside the sidebar area
 * are replayed to the activity unchanged.
 */
public final class HDMineSidebarSwipeHelper {

    private static final int ID_SIDEBAR = 0x7f09143c;
    private static final int ID_CONTENT = 0x7f09143b;

    private static final ArrayList<MotionEvent> pending = new ArrayList<MotionEvent>();
    private static boolean tracking;
    private static boolean triggered;
    private static boolean collapsedAtDown;
    private static float downX;
    private static float downY;
    private static float slop;
    private static float dirSlop;

    private HDMineSidebarSwipeHelper() {
    }

    public static boolean onTouch(Activity activity, MotionEvent ev) {
        try {
            if (activity == null || ev == null) {
                return false;
            }
            Window win = activity.getWindow();
            View decor = win != null ? win.getDecorView() : null;
            if (decor == null) {
                return false;
            }
            int action = ev.getActionMasked();
            if (triggered) {
                if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
                    tracking = false;
                    triggered = false;
                    discardHeld();
                }
                return true;
            }
            if (action == MotionEvent.ACTION_DOWN) {
                discardHeld();
                tracking = false;
                triggered = false;
                View sidebar = decor.findViewById(ID_SIDEBAR);
                if (sidebar == null || sidebar.getVisibility() != View.VISIBLE || !sidebar.isShown()) {
                    return false;
                }
                TextView button = findToggle(sidebar);
                if (button == null) {
                    return false;
                }
                View content = decor.findViewById(ID_CONTENT);
                if (content == null || !content.isShown()) {
                    return false;
                }
                float x = ev.getX();
                float y = ev.getY();
                float density = activity.getResources().getDisplayMetrics().density;
                installExclusion(button, density);
                if (!hitRegion(sidebar, button, x, density)) {
                    return false;
                }
                slop = 28f * density;
                dirSlop = 16f * density;
                downX = x;
                downY = y;
                collapsedAtDown = isCollapsed(sidebar, button);
                tracking = true;
                triggered = false;
                addHeld(ev);
                return true;
            }
            if (!tracking) {
                return false;
            }
            if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
                tracking = false;
                startReplay(ev);
                return true;
            }
            if (action == MotionEvent.ACTION_MOVE) {
                float dx = ev.getX() - downX;
                float dy = ev.getY() - downY;
                float ax = dx < 0 ? -dx : dx;
                float ay = dy < 0 ? -dy : dy;
                if (ax > dirSlop && ax > ay) {
                    boolean trigger = (!collapsedAtDown && dx < 0) || (collapsedAtDown && dx > 0);
                    if (trigger) {
                        View sidebar = decor.findViewById(ID_SIDEBAR);
                        TextView button = sidebar != null ? findToggle(sidebar) : null;
                        if (button != null) {
                            float density = activity.getResources().getDisplayMetrics().density;
                            installExclusion(button, density);
                            button.performClick();
                            HDResponsiveUi.dbg("mine swipe toggle collapsed=" + collapsedAtDown);
                            final TextView postButton = button;
                            final float postDensity = density;
                            postButton.postDelayed(new Runnable() {
                                @Override
                                public void run() {
                                    installExclusion(postButton, postDensity);
                                }
                            }, 280L);
                        }
                        discardHeld();
                        triggered = true;
                        return true;
                    }
                }
                if (ay > slop && ay > ax) {
                    tracking = false;
                    startReplay(ev);
                    return true;
                }
                addHeld(ev);
                return true;
            }
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    public static MotionEvent nextReplay() {
        if (pending.isEmpty()) {
            return null;
        }
        return pending.remove(0);
    }

    private static TextView findToggle(View sidebar) {
        ViewParent parent = sidebar.getParent();
        if (!(parent instanceof ViewGroup)) {
            return null;
        }
        ViewGroup group = (ViewGroup) parent;
        if (group.getChildCount() <= 2) {
            return null;
        }
        View child = group.getChildAt(2);
        if (!(child instanceof TextView)) {
            return null;
        }
        return (TextView) child;
    }

    private static boolean isCollapsed(View sidebar, TextView button) {
        CharSequence text = button.getText();
        if (text != null) {
            String s = text.toString();
            if ("展开".equals(s)) {
                return true;
            }
            if ("收起".equals(s)) {
                return false;
            }
        }
        return sidebar.getTranslationX() < -1f;
    }

    private static boolean hitRegion(View sidebar, TextView button, float x, float density) {
        int[] loc = new int[2];
        sidebar.getLocationInWindow(loc);
        float sidebarRight = loc[0] + sidebar.getWidth();
        button.getLocationInWindow(loc);
        float buttonRight = loc[0] + button.getWidth();
        float right;
        if (isCollapsed(sidebar, button)) {
            right = Math.max(buttonRight, 0f) + 120f * density;
        } else {
            right = Math.max(Math.max(sidebarRight, buttonRight), 0f);
        }
        return x >= 0f && x <= right;
    }

    /**
     * Excludes the small region around the collapse/expand toggle from the system back gesture so
     * that a right swipe starting on the collapsed "展开" tab is not stolen by edge navigation.
     */
    private static void installExclusion(TextView button, float density) {
        if (Build.VERSION.SDK_INT < 29 || button == null) {
            return;
        }
        try {
            ViewParent parent = button.getParent();
            if (!(parent instanceof View)) {
                return;
            }
            int bw = button.getWidth();
            int bh = button.getHeight();
            if (bw <= 0 || bh <= 0) {
                return;
            }
            float left = button.getLeft() + button.getTranslationX();
            float top = button.getTop() + button.getTranslationY();
            float right = left + bw;
            float bottom = top + bh;
            float pad = 64f * density;
            Rect rect = new Rect((int) (left - pad), (int) (top - pad), (int) (right + pad), (int) (bottom + pad));
            ((View) parent).setSystemGestureExclusionRects(Collections.singletonList(rect));
        } catch (Throwable ignored) {
        }
    }

    private static void discardHeld() {
        for (int i = 0; i < pending.size(); i++) {
            try {
                pending.get(i).recycle();
            } catch (Throwable ignored) {
            }
        }
        pending.clear();
    }

    private static void addHeld(MotionEvent ev) {
        try {
            pending.add(MotionEvent.obtain(ev));
        } catch (Throwable ignored) {
        }
    }

    private static void startReplay(MotionEvent up) {
        addHeld(up);
        tracking = false;
        triggered = false;
    }
}
