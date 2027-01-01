package tv.danmaku.bilibilihd.ui;

import android.app.Activity;
import android.view.MotionEvent;
import android.view.View;

import java.lang.reflect.Field;

/**
 * Portrait-mode bottom-edge height drag for VERTICAL (9:16) videos only.
 * hdUi19VideoHeightDragSafe
 *
 * Touch policy (critical):
 *  - Returns true ONLY for events belonging to an active edge drag gesture whose ACTION_DOWN
 *    started inside +-24dp of the video bottom edge on a vertical video in non-fullscreen portrait.
 *  - Returns false for EVERYTHING else so normal player, intro and comment touches flow untouched.
 *  - Always resets drag state on ACTION_DOWN, on non-portrait/fullscreen switch and on UP/CANCEL,
 *    so a stale drag can never swallow subsequent touches.
 */
public final class HDVideoHeightDragHelper {

    private static boolean sDragging;
    private static float sStartY;
    private static int sStartH;
    private static int sLastAppliedH;

    private HDVideoHeightDragHelper() {
    }

    public static boolean onTouch(Activity activity, MotionEvent ev) {
        try {
            return handle(activity, ev);
        } catch (Throwable t) {
            sDragging = false;
            return false;
        }
    }

    private static boolean handle(Activity activity, MotionEvent ev) {
        if (activity == null || ev == null) {
            sDragging = false;
            return false;
        }
        int action = ev.getActionMasked();
        if (action == MotionEvent.ACTION_DOWN) {
            sDragging = false; // never carry stale drag across gestures
        }
        if (!HDResponsiveUi.isPortrait() || HDPlayerPortraitHelper.isFullscreenMode(activity)) {
            sDragging = false;
            return false;
        }
        View coord = activity.findViewById(0x7f090978);
        if (coord == null) {
            sDragging = false;
            return false;
        }

        if (action == MotionEvent.ACTION_DOWN) {
            int[] loc = new int[2];
            coord.getLocationInWindow(loc);
            float edgeY = loc[1] + coord.getHeight();
            float y = ev.getY();
            float density = activity.getResources().getDisplayMetrics().density;
            float slop = 24f * density;
            // Cheap coordinate check FIRST: avoids reflection walk on 99.9% of touches.
            if (Math.abs(y - edgeY) > slop) {
                return false;
            }
            if (!isVerticalVideo(coord)) {
                return false;
            }
            int curH = coord.getLayoutParams() != null ? coord.getLayoutParams().height : coord.getHeight();
            if (curH <= 0) curH = coord.getHeight();
            sDragging = true;
            sStartY = y;
            sStartH = curH;
            sLastAppliedH = curH;
            return true;
        }

        if (!sDragging) {
            return false;
        }

        if (action == MotionEvent.ACTION_MOVE) {
            float density = activity.getResources().getDisplayMetrics().density;
            int minH = Math.round(280f * density);
            int maxH = Math.round(activity.getResources().getDisplayMetrics().heightPixels * 0.78f);
            int newH = Math.round(sStartH + (ev.getY() - sStartY));
            if (newH < minH) newH = minH;
            if (newH > maxH) newH = maxH;
            if (Math.abs(newH - sLastAppliedH) >= 3) {
                sLastAppliedH = newH;
                HDPlayerPortraitHelper.setPortraitVideoHeight(activity, newH);
            }
            return true;
        }

        if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
            sDragging = false;
            return true;
        }
        return true;
    }

    private static boolean isVerticalVideo(View root) {
        Object orient = findOrientationField(root, 0);
        return orient != null && "VERTICAL".equals(orient.toString());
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
                        if (v != null) return v;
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
