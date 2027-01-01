package com.bilibili.ship.theseus.hd.detail;

import android.animation.ValueAnimator;
import android.app.Activity;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.util.Log;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewTreeObserver;
import android.view.animation.PathInterpolator;
import android.widget.ImageView;

import java.lang.ref.WeakReference;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.IdentityHashMap;
import java.util.Map;

/**
 * Native ScreenState-repository backed panel switch with card-ghost bridge.
 * hdUi14NativeRepoV5
 *
 * - Delegates switching to native screenstate repository: e() switchToFullscreen (full-width),
 *   g() switchToHalfscreen (two columns). Video content scales proportionally via player itself.
 * - Eliminates the 1-2 frame black card-sized hole during collapse: native e() hides content first
 *   and widens video 1-2 frames later. Before calling e() we snapshot the ordinary card View via
 *   View.draw() into an ImageView placed at the exact same position above it. Once coord reaches
 *   full width, the card ghost fades out over 120ms, so the card slot is never exposed as black.
 * - Zero per-frame relayout, zero video transform.
 */
public final class HDPanelAnimator {

    private static final int ID_CONTENT = 0x7f090931;
    private static final int ID_COORD = 0x7f090978;
    private static final String REPO_IFACE = "com.bilibili.ship.theseus.united.page.screenstate.d";

    private static WeakReference<Activity> sRepoAct;
    private static Object sRepoObj;

    private static ImageView sGhost;
    private static ViewGroup sGhostParent;
    private static ValueAnimator sGhostAnim;

    private HDPanelAnimator() {
    }

    private static boolean sInNativeSwitch; // hdUi24OrientSync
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

    public static void expandInstant(Activity activity) {
        setCollapsed(activity, false);
    }

    public static void abort() {
        clearGhost();
    }

    /** Snapshot ordinary card View into an overlay ImageView sitting on top of it. */
    private static void startCardGhost(View content, View coord) {
        clearGhost();
        try {
            int w = content.getWidth();
            int h = content.getHeight();
            if (w <= 0 || h <= 0 || !(content.getParent() instanceof ViewGroup)) {
                return;
            }
            Bitmap bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
            Canvas c = new Canvas(bmp);
            content.draw(c);

            ImageView img = new ImageView(content.getContext());
            img.setImageBitmap(bmp);
            img.setScaleType(ImageView.ScaleType.FIT_XY);
            ViewGroup parent = (ViewGroup) content.getParent();
            ViewGroup.LayoutParams lp = new ViewGroup.LayoutParams(w, h);
            int idx = parent.indexOfChild(content);
            parent.addView(img, idx + 1, lp);

            sGhost = img;
            sGhostParent = parent;

            final int[] cLoc = new int[2];
            final int[] pLoc = new int[2];
            // Position exact in pre-draw after layout using translation only (no extra layout pass).
            content.getViewTreeObserver().addOnPreDrawListener(new ViewTreeObserver.OnPreDrawListener() {
                @Override
                public boolean onPreDraw() {
                    try {
                        content.getViewTreeObserver().removeOnPreDrawListener(this);
                    } catch (Throwable ignored) {
                    }
                    if (sGhost != null && sGhost.getParent() != null) {
                        content.getLocationInWindow(cLoc);
                        ((View) sGhost.getParent()).getLocationInWindow(pLoc);
                        sGhost.setTranslationX(cLoc[0] - pLoc[0] - sGhost.getLeft());
                        sGhost.setTranslationY(cLoc[1] - pLoc[1] - sGhost.getTop());
                    }
                    return true;
                }
            });
            content.getLocationInWindow(cLoc);
            parent.getLocationInWindow(pLoc);
            img.setTranslationX(cLoc[0] - pLoc[0] - img.getLeft());
            img.setTranslationY(cLoc[1] - pLoc[1] - img.getTop());
        } catch (Throwable t) {
            clearGhost();
        }
    }

    private static void scheduleGhostRelease(final View coord) {
        final ViewGroup.LayoutParams dummy = null;
        ValueAnimator poll = ValueAnimator.ofFloat(0f, 1f);
        poll.setDuration(320L);
        final int fullW = (coord.getParent() instanceof View) ? ((View) coord.getParent()).getWidth() : 2560;
        poll.addUpdateListener(new ValueAnimator.AnimatorUpdateListener() {
            @Override
            public void onAnimationUpdate(ValueAnimator animation) {
                if (sGhost == null || sGhost.getParent() == null) {
                    return;
                }
                float t = (Float) animation.getAnimatedValue();
                if (coord.getWidth() >= fullW - 12 || t >= 0.98f) {
                    fadeOutGhost();
                }
            }
        });
        sGhostAnim = poll;
        poll.start();
    }

    private static void fadeOutGhost() {
        final ImageView img = sGhost;
        if (img == null || img.getParent() == null) {
            clearGhost();
            return;
        }
        // Detach from polling animator reference before starting fade.
        ValueAnimator prev = sGhostAnim;
        sGhostAnim = null;
        if (prev != null) {
            prev.cancel();
        }
        ValueAnimator fade = ValueAnimator.ofFloat(img.getAlpha(), 0f);
        fade.setDuration(110L);
        fade.setInterpolator(new PathInterpolator(0.2f, 0f, 0f, 1f));
        fade.addUpdateListener(new ValueAnimator.AnimatorUpdateListener() {
            @Override
            public void onAnimationUpdate(ValueAnimator animation) {
                img.setAlpha((Float) animation.getAnimatedValue());
            }
        });
        fade.addListener(new android.animation.AnimatorListenerAdapter() {
            @Override
            public void onAnimationEnd(android.animation.Animator animation) {
                if (sGhost == img) {
                    clearGhost();
                }
            }
        });
        sGhostAnim = fade;
        fade.start();
    }

    private static void clearGhost() {
        ValueAnimator a = sGhostAnim;
        sGhostAnim = null;
        if (a != null) {
            a.cancel();
        }
        ImageView img = sGhost;
        sGhost = null;
        if (img != null) {
            if (img.getParent() instanceof ViewGroup) {
                ((ViewGroup) img.getParent()).removeView(img);
            }
            Object d = img.getDrawable();
            img.setImageDrawable(null);
            if (d instanceof android.graphics.drawable.BitmapDrawable) {
                Bitmap b = ((android.graphics.drawable.BitmapDrawable) d).getBitmap();
                if (b != null && !b.isRecycled()) {
                    try { b.recycle(); } catch (Throwable ignored) { }
                }
            }
        }
    }

    public static boolean isNativeFullscreen(Activity activity) {
        try {
            Object repo = findRepo(activity);
            if (repo != null) {
                Object st = repo.getClass().getMethod("h").invoke(repo);
                return st != null && st.toString().contains("isFullscreen=true");
            }
        } catch (Throwable ignored) { }
        return false;
    }
    private static Object findRepo(Activity act) {
        if (act == null) {
            return null;
        }
        if (sRepoObj != null && sRepoAct != null && sRepoAct.get() == act) {
            return sRepoObj;
        }
        Object found = bfsFindRepo(act);
        if (found != null) {
            sRepoObj = found;
            sRepoAct = new WeakReference<Activity>(act);
        }
        return found;
    }

    private static Object bfsFindRepo(Object root) {
        ArrayList<Object> queue = new ArrayList<Object>();
        ArrayList<Integer> depths = new ArrayList<Integer>();
        IdentityHashMap<Object, Boolean> seen = new IdentityHashMap<Object, Boolean>();
        queue.add(root);
        depths.add(0);
        seen.put(root, Boolean.TRUE);

        int scanned = 0;
        for (int i = 0; i < queue.size() && scanned < 4000; i++) {
            Object obj = queue.get(i);
            int depth = depths.get(i);
            if (obj == null || depth > 5) {
                continue;
            }
            scanned++;
            if (isRepo(obj)) {
                return obj;
            }
            Class<?> cls = obj.getClass();
            String cn = cls.getName();
            if (obj instanceof Map) {
                try {
                    for (Object v : ((Map<?, ?>) obj).values()) {
                        enqueue(queue, depths, seen, v, depth + 1);
                    }
                } catch (Throwable ignored) {
                }
                continue;
            }
            if (cls.isArray()) {
                try {
                    int len = java.lang.reflect.Array.getLength(obj);
                    for (int k = 0; k < Math.min(len, 64); k++) {
                        enqueue(queue, depths, seen, java.lang.reflect.Array.get(obj, k), depth + 1);
                    }
                } catch (Throwable ignored) {
                }
                continue;
            }
            if (cn.startsWith("java.") || cn.startsWith("android.") || cn.startsWith("androidx.") || cn.startsWith("kotlin.")) {
                continue;
            }
            while (cls != null && cls != Object.class) {
                Field[] fs = cls.getDeclaredFields();
                for (Field f : fs) {
                    try {
                        f.setAccessible(true);
                        Object val = f.get(obj);
                        enqueue(queue, depths, seen, val, depth + 1);
                    } catch (Throwable ignored) {
                    }
                }
                cls = cls.getSuperclass();
            }
        }
        return null;
    }

    private static void enqueue(ArrayList<Object> queue, ArrayList<Integer> depths, IdentityHashMap<Object, Boolean> seen, Object v, int d) {
        if (v == null || seen.containsKey(v)) {
            return;
        }
        Class<?> c = v.getClass();
        if (c.isPrimitive() || v instanceof String || v instanceof Number || v instanceof Boolean) {
            return;
        }
        seen.put(v, Boolean.TRUE);
        queue.add(v);
        depths.add(d);
    }

    private static boolean isRepo(Object obj) {
        if (obj == null) {
            return false;
        }
        Class<?> c = obj.getClass();
        while (c != null) {
            Class<?>[] ifs = c.getInterfaces();
            for (Class<?> itf : ifs) {
                if (REPO_IFACE.equals(itf.getName())) {
                    return true;
                }
            }
            c = c.getSuperclass();
        }
        return false;
    }

    private static void applyStableNow(View content, View coord, boolean collapse) {
        if (content == null || coord == null) {
            return;
        }
        ViewGroup.LayoutParams lp = coord.getLayoutParams();
        ViewGroup.LayoutParams clp = content.getLayoutParams();
        if (lp == null || clp == null) {
            return;
        }
        content.setTranslationX(0f);
        content.setScaleX(1f);
        content.setScaleY(1f);
        coord.setScaleX(1f);
        coord.setScaleY(1f);
        setFloatField(clp, "horizontalBias", 0.5f);
        content.setLayoutParams(clp);
        lp.width = 0;
        if (collapse) {
            content.setVisibility(View.GONE);
            setIntField(lp, "leftToLeft", 0);
            setIntField(lp, "leftToRight", -1);
            setIntField(lp, "rightToRight", 0);
            setIntField(lp, "rightToLeft", -1);
            setFloatField(lp, "horizontalWeight", 0f);
            setFloatField(lp, "horizontalBias", 0.5f);
        } else {
            content.setVisibility(View.VISIBLE);
            setIntField(lp, "leftToLeft", 0);
            setIntField(lp, "leftToRight", -1);
            setIntField(lp, "rightToRight", 0);
            setIntField(lp, "rightToLeft", ID_CONTENT);
            setFloatField(lp, "horizontalWeight", 5.0f);
            setFloatField(lp, "horizontalBias", 0.5f);
        }
        resolveLp(coord, lp);
        coord.setLayoutParams(lp);
        coord.requestLayout();
        content.requestLayout();
    }

    private static void setIntField(Object target, String name, int value) {
        try {
            target.getClass().getField(name).setInt(target, value);
        } catch (Throwable ignored) {
        }
    }

    private static void setFloatField(Object target, String name, float value) {
        try {
            target.getClass().getField(name).setFloat(target, value);
        } catch (Throwable ignored) {
        }
    }

    private static void resolveLp(View view, ViewGroup.LayoutParams lp) {
        try {
            Method method = lp.getClass().getMethod("resolveLayoutDirection", int.class);
            method.invoke(lp, view.getLayoutDirection());
        } catch (Throwable ignored) {
        }
    }
}
