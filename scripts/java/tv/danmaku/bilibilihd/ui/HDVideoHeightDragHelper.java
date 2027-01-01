package tv.danmaku.bilibilihd.ui;

import android.app.Activity;
import android.view.Choreographer;
import android.view.MotionEvent;
import android.view.View;
import android.view.Window;

import java.lang.reflect.Field;

/**
 * Portrait bottom-edge height drag for VERTICAL (9:16) videos only.
 * hdUi21SmoothHeightDrag (v2 slop-deferred, click-transparent)
 *
 * Click-transparent slop deferral:
 *  - ACTION_DOWN near the video bottom edge is only a CANDIDATE: it returns false so underlying
 *    views (fullscreen button, controls, author row) receive normal touch events.
 *  - A plain tap (finger moves less than touchSlop before UP) flows to normal onClick untouched.
 *  - Once vertical finger travel exceeds touchSlop, we inject a synthetic ACTION_CANCEL via
 *    Window.superDispatchTouchEvent() to cleanly cancel the child's touch target, then consume
 *    the rest of the gesture ourselves as a height drag.
 *  - During drag: Choreographer coalesces updates to at most 1 coordinator LP height write per
 *    vsync, absolute finger delta mapping (zero drift), inner containers MATCH_PARENT and
 *    content_container height locked to avoid per-frame measure of RecyclerViews/ComposeViews.
 */
public final class HDVideoHeightDragHelper {

    private static boolean sCandidate;
    private static boolean sDragging;
    private static float sDownX;
    private static float sDownY;
    private static float sLatestY;
    private static int sStartH;
    private static int sLastAppliedH;
    private static boolean sFramePosted;
    private static Activity sDragActivity;

    private static final Choreographer.FrameCallback sFrameCb = new Choreographer.FrameCallback() {
        @Override
        public void doFrame(long frameTimeNanos) {
            sFramePosted = false;
            Activity a = sDragActivity;
            if (!sDragging || a == null) {
                return;
            }
            applyForFingerY(a, sLatestY);
        }
    };

    private HDVideoHeightDragHelper() {
    }

    public static boolean isDragging() {
        return sDragging;
    }

    public static boolean onTouch(Activity activity, MotionEvent ev) {
        try {
            return handle(activity, ev);
        } catch (Throwable t) {
            resetStateOnly();
            return false;
        }
    }

    private static void resetStateOnly() {
        sCandidate = false;
        sDragging = false;
        sFramePosted = false;
        try {
            Choreographer.getInstance().removeFrameCallback(sFrameCb);
        } catch (Throwable ignored) {
        }
        try {
            HDPlayerPortraitHelper.endHeightDrag();
        } catch (Throwable ignored) {
        }
    }

    private static void applyForFingerY(Activity a, float fingerY) {
        float density = a.getResources().getDisplayMetrics().density;
        int minH = Math.round(280f * density);
        int maxH = Math.round(a.getResources().getDisplayMetrics().heightPixels * 0.80f);
        int newH = Math.round(sStartH + (fingerY - sDownY));
        if (newH < minH) newH = minH;
        if (newH > maxH) newH = maxH;
        if (newH != sLastAppliedH) {
            sLastAppliedH = newH;
            HDPlayerPortraitHelper.setPortraitVideoHeight(a, newH);
        }
    }

    private static void scheduleFrame(Activity a) {
        sDragActivity = a;
        if (!sFramePosted) {
            sFramePosted = true;
            try {
                Choreographer.getInstance().postFrameCallback(sFrameCb);
            } catch (Throwable t) {
                sFramePosted = false;
                applyForFingerY(a, sLatestY);
            }
        }
    }

    /** Send ACTION_CANCEL down to window decor so underlying child touch target cancels cleanly. */
    private static void cancelChildGesture(Activity activity, MotionEvent ev) {
        try {
            MotionEvent cancel = MotionEvent.obtain(ev);
            cancel.setAction(MotionEvent.ACTION_CANCEL);
            Window win = activity.getWindow();
            if (win != null) {
                win.superDispatchTouchEvent(cancel);
            }
            cancel.recycle();
        } catch (Throwable ignored) {
        }
    }

    private static boolean handle(Activity activity, MotionEvent ev) {
        if (activity == null || ev == null) {
            resetStateOnly();
            return false;
        }
        int action = ev.getActionMasked();

        if (action == MotionEvent.ACTION_DOWN) {
            sCandidate = false;
            if (sDragging) {
                resetStateOnly();
            }
            if (!HDResponsiveUi.isPortrait() || HDPlayerPortraitHelper.isFullscreenMode(activity)) {
                return false;
            }
            View coord = activity.findViewById(0x7f090978);
            if (coord == null || coord.getHeight() <= 0) {
                return false;
            }
            int[] loc = new int[2];
            coord.getLocationInWindow(loc);
            float edgeY = loc[1] + coord.getHeight();
            float y = ev.getY();
            float density = activity.getResources().getDisplayMetrics().density;
            float band = 22f * density; // ~47px band on either side, slop-deferred so clicks still pass
            if (Math.abs(y - edgeY) > band) {
                return false;
            }
            if (!isVerticalVideo(coord)) {
                return false;
            }
            sCandidate = true;
            sDownX = ev.getX();
            sDownY = y;
            sLatestY = y;
            sStartH = coord.getHeight();
            sLastAppliedH = sStartH;
            return false; // pass DOWN through so clicks work normally
        }

        if (action == MotionEvent.ACTION_MOVE) {
            if (sDragging) {
                sLatestY = ev.getY();
                scheduleFrame(activity);
                return true;
            }
            if (sCandidate) {
                float dy = ev.getY() - sDownY;
                float dx = ev.getX() - sDownX;
                float density = activity.getResources().getDisplayMetrics().density;
                float touchSlop = 10f * density; // ~21px vertical travel before claiming gesture
                if (Math.abs(dy) > touchSlop && Math.abs(dy) > Math.abs(dx) * 1.2f) {
                    // Claim gesture: cancel child touch target first, then start drag at current finger pos.
                    cancelChildGesture(activity, ev);
                    sCandidate = false;
                    sDragging = true;
                    // Keep sDownY as original finger down reference so divider follows finger 1:1 with zero offset jump.
                    sLatestY = ev.getY();
                    HDPlayerPortraitHelper.beginHeightDrag(activity);
                    scheduleFrame(activity);
                    return true;
                }
            }
            return false;
        }

        if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
            if (sDragging) {
                if (action == MotionEvent.ACTION_UP) {
                    sLatestY = ev.getY();
                    if (sFramePosted) {
                        sFramePosted = false;
                        try {
                            Choreographer.getInstance().removeFrameCallback(sFrameCb);
                        } catch (Throwable ignored) {
                        }
                    }
                    applyForFingerY(activity, sLatestY);
                }
                resetStateOnly();
                return true;
            }
            sCandidate = false;
            return false;
        }

        // Other pointer / non-move events: if already dragging, keep consuming.
        return sDragging;
    }

    private static Field sCachedOrientField;
    private static Field sWidgetOrientField;

    private static boolean isVerticalVideo(View root) {
        try {
            View w = findViewBySimpleName(root, "GeminiPlayerFullscreenWidget");
            if (w != null) {
                Field f = sWidgetOrientField;
                if (f == null || !f.getDeclaringClass().isInstance(w)) {
                    f = findOrientFieldOnClass(w.getClass());
                    if (f != null) sWidgetOrientField = f;
                }
                if (f != null) {
                    Object val = f.get(w);
                    if (val != null) {
                        return "VERTICAL".equals(val.toString());
                    }
                }
            }
            Object orient = findOrientationField(root, 0);
            return orient != null && "VERTICAL".equals(orient.toString());
        } catch (Throwable ignored) {
            return false;
        }
    }

    private static Field findOrientFieldOnClass(Class<?> cls) {
        while (cls != null && cls != Object.class) {
            try {
                for (Field f : cls.getDeclaredFields()) {
                    if ("tv.danmaku.biliplayerv2.DisplayOrientation".equals(f.getType().getName())) {
                        f.setAccessible(true);
                        return f;
                    }
                }
            } catch (Throwable ignored) {
            }
            cls = cls.getSuperclass();
        }
        return null;
    }

    private static View findViewBySimpleName(View v, String simpleName) {
        if (v == null) return null;
        if (v.getClass().getSimpleName().equals(simpleName)) return v;
        if (v instanceof android.view.ViewGroup) {
            android.view.ViewGroup g = (android.view.ViewGroup) v;
            for (int i = 0; i < g.getChildCount(); i++) {
                View r = findViewBySimpleName(g.getChildAt(i), simpleName);
                if (r != null) return r;
            }
        }
        return null;
    }

    private static Object findOrientationField(Object obj, int depth) {
        if (obj == null || depth > 10) return null;
        Class<?> cls = obj.getClass();
        while (cls != null && cls != Object.class) {
            Field[] fs;
            try { fs = cls.getDeclaredFields(); } catch (Throwable t) { break; }
            for (Field f : fs) {
                try {
                    if ("tv.danmaku.biliplayerv2.DisplayOrientation".equals(f.getType().getName())) {
                        f.setAccessible(true);
                        Object v = f.get(obj);
                        if (v != null) {
                            sCachedOrientField = f;
                            return v;
                        }
                    }
                } catch (Throwable ignored) {
                }
            }
            cls = cls.getSuperclass();
        }
        if (obj instanceof android.view.ViewGroup) {
            android.view.ViewGroup g = (android.view.ViewGroup) obj;
            for (int i = 0; i < g.getChildCount(); i++) {
                Object r = findOrientationField(g.getChildAt(i), depth + 1);
                if (r != null) return r;
            }
        }
        return null;
    }
}
