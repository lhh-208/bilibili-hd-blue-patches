package com.bilibili.ship.theseus.hd.detail;

import android.animation.Animator;
import android.animation.ValueAnimator;
import android.app.Activity;
import android.view.View;
import android.view.ViewGroup;
import android.view.animation.DecelerateInterpolator;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.ref.WeakReference;
import java.util.ArrayList;
import java.util.IdentityHashMap;
import java.util.Map;

/**
 * Drawer animation for the HD video detail right-hand intro panel.
 *
 * The panel (content_container) slides horizontally with translationX only (a draw-time property that
 * never triggers layout), while the coordinator stays in the full-width LayoutParams state that the
 * app itself also uses (width=0, leftToLeft=parent, rightToRight=parent, weight=0). This avoids the
 * app's own updateContainerSize() flow resetting an animated LP width back to 0 mid-animation.
 *
 * Geometry when the coordinator is full-width (parentW = fullW, panel width = cw):
 *   content base layout left = fullW - cw/2  (bias 0.5 between coordinator.right and parent.right)
 *   expanded visual left     = fullW - cw
 *   collapsed visual left    = fullW      (completely off-screen to the right)
 *   txExpand   = (fullW - cw) - baseLeft
 *   txCollapse = fullW - baseLeft + 1
 *
 * Collapse: set coordinator to full-width LP once, shift content by txExpand so its on-screen
 * position stays put, then animate translationX txExpand -> txCollapse; at the end hide content and
 * apply the stable collapsed LP. Expand: keep coordinator full-width, show content at txCollapse
 * (off-screen), animate translationX txCollapse -> txExpand; at the end apply the stable expanded LP
 * (coordinator weight 5.0 + rightToLeft=content), which snaps the video area back to fullW - cw while
 * the panel is already in place covering the remaining cw pixels.
 *
 * hdUi26RevertAnim: restored to the initial translationX drawer animation (ui12/14/16/25 reverted).
 * ConstraintLayout$LayoutParams fields are accessed via reflection so this class only depends on
 * the Android SDK at compile time (lives in the extra classesN.dex).
 */
public final class HDPanelAnimator implements ValueAnimator.AnimatorUpdateListener, Animator.AnimatorListener {

    private static final int ID_CONTENT = 0x7f090931;
    private static final int ID_COORD = 0x7f090978;
    private static final long DURATION_MS = 280L;
    private static final float DEFAULT_BIAS = 0.5f;

    private static ValueAnimator sAnimator;
    private static View sCoord;
    private static View sContent;
    private static ViewGroup.LayoutParams sCoordLp;
    private static boolean sTargetCollapsed;

    // ---- hdUi26RevertAnim: read-only native fullscreen probe kept for ui18-22 portrait layout ----
    private static final String REPO_IFACE = "com.bilibili.ship.theseus.united.page.screenstate.d";
    private static WeakReference<Activity> sRepoAct;
    private static Object sRepoObj;


    // Metrics cached for the running animation (recomputed on every fresh setCollapsed).
    private static int sFullW;
    private static int sCw;
    private static int sBaseLeft;
    private static float sTxExpand;
    private static float sTxCollapse;

    private HDPanelAnimator() {
    }

    private static WeakReference<Activity> sDrawerAct; // hdUi33DrawerFullscreenIcon: activity for button icon sync

    public static void setCollapsed(Activity activity, boolean collapse) {
        if (activity == null) {
            return;
        }
        sDrawerAct = new WeakReference<Activity>(activity);
        if (tv.danmaku.bilibilihd.ui.HDResponsiveUi.isActivityConfigPortrait(activity)) {
            // The panel is not a side drawer in portrait (the player page splits vertically).
            return;
        }
        View content = activity.findViewById(ID_CONTENT);
        View coord = activity.findViewById(ID_COORD);
        if (content == null || coord == null) {
            return;
        }
        if (!isConstraintLp(coord.getLayoutParams()) || !isConstraintLp(content.getLayoutParams())) {
            return;
        }
        View parent = (coord.getParent() instanceof View) ? (View) coord.getParent() : null;
        if (parent == null) {
            cancelRunning();
            applyStable(content, coord, collapse);
            return;
        }

        int fullW = parent.getWidth();
        int cw = stableContentWidth(content);
        if (fullW <= 0 || cw <= 0 || cw >= fullW) {
            // Not laid out yet (or unusable dimensions): fall back to the original immediate switch.
            cancelRunning();
            applyStable(content, coord, collapse);
            return;
        }

        ValueAnimator running = sAnimator;
        if (running != null) {
            boolean oldTarget = sTargetCollapsed;
            float curTx = content.getTranslationX();
            int oldFullW = sFullW;
            int oldCw = sCw;
            int oldBaseLeft = sBaseLeft;
            float oldTxExpand = sTxExpand;
            float oldTxCollapse = sTxCollapse;
            // Detach first so cancel()'s onAnimationEnd does not apply the old target state.
            sAnimator = null;
            sCoord = null;
            sContent = null;
            sCoordLp = null;
            running.cancel();
            if (oldTarget == collapse) {
                // Already heading to the requested state: finish immediately at the stable end state.
                applyStable(content, coord, collapse);
                return;
            }
            if (oldFullW == fullW && oldCw == cw && oldCw > 0) {
                // Reverse direction from the current translationX towards the other endpoint.
                float targetTx = collapse ? oldTxCollapse : oldTxExpand;
                startAnim(content, coord, collapse, curTx, targetTx,
                        oldFullW, oldCw, oldBaseLeft, oldTxExpand, oldTxCollapse);
                return;
            }
            // Metrics changed mid-flight: snap to the old target's stable state and handle as a fresh call.
            applyStable(content, coord, oldTarget);
        }

        boolean currentlyExpanded = content.getVisibility() == View.VISIBLE;
        if (collapse != currentlyExpanded) {
            // Already in the requested state (expanded: content VISIBLE; collapsed: content GONE).
            applyStable(content, coord, collapse);
            return;
        }

        int baseLeft = fullW - cw / 2;
        float txCollapse = (float) (fullW - baseLeft + 1);
        float txExpand;
        if (collapse) {
            // Currently expanded: use the panel's current layout left if it looks sane so the visual
            // start position does not move when the coordinator switches to full width.
            int expandedLeft = fullW - cw;
            int cl = content.getLeft();
            if (cl > 0 && cl < fullW && cl != baseLeft) {
                expandedLeft = cl;
            }
            txExpand = (float) (expandedLeft - baseLeft);
            startAnim(content, coord, true, txExpand, txCollapse,
                    fullW, cw, baseLeft, txExpand, txCollapse);
        } else {
            // Currently collapsed (content GONE): derive both endpoints from the layout geometry.
            txExpand = (float) ((fullW - cw) - baseLeft);
            startAnim(content, coord, false, txCollapse, txExpand,
                    fullW, cw, baseLeft, txExpand, txCollapse);
        }
    }

    private static void startAnim(View content, View coord, boolean collapse, float fromTx, float toTx,
            int fullW, int cw, int baseLeft, float txExpand, float txCollapse) {
        // Keep the panel's original LP bias so the base layout left is fullW - cw/2 while the
        // coordinator is full-width.
        ViewGroup.LayoutParams contentLp = content.getLayoutParams();
        if (!isConstraintLp(contentLp)) {
            applyStable(content, coord, collapse);
            return;
        }
        setFloatField(contentLp, "horizontalBias", DEFAULT_BIAS);
        content.setLayoutParams(contentLp);
        content.setVisibility(View.VISIBLE);

        // Coordinator stays in the app-approved full-width state for the whole animation.
        applyFullWidthLp(coord);

        content.setTranslationX(fromTx);

        sCoord = coord;
        sContent = content;
        sCoordLp = coord.getLayoutParams();
        sTargetCollapsed = collapse;
        sFullW = fullW;
        sCw = cw;
        sBaseLeft = baseLeft;
        sTxExpand = txExpand;
        sTxCollapse = txCollapse;

        ValueAnimator anim = ValueAnimator.ofFloat(fromTx, toTx);
        anim.setDuration(DURATION_MS);
        anim.setInterpolator(new DecelerateInterpolator());
        HDPanelAnimator listener = new HDPanelAnimator();
        anim.addUpdateListener(listener);
        anim.addListener(listener);
        sAnimator = anim;
        anim.start();
    }

    @Override
    public void onAnimationUpdate(ValueAnimator animation) {
        if (animation == null || animation != sAnimator) {
            return;
        }
        View coord = sCoord;
        View content = sContent;
        if (coord == null || content == null) {
            sAnimator = null;
            sCoord = null;
            sContent = null;
            sCoordLp = null;
            return;
        }
        Object value = animation.getAnimatedValue();
        if (!(value instanceof Float)) {
            return;
        }
        float tx = ((Float) value).floatValue();
        // Guard: keep the coordinator in full-width LP even if app logic touched its LayoutParams.
        ViewGroup.LayoutParams lp = coord.getLayoutParams();
        if (lp == null || lp != sCoordLp || lp.width != 0) {
            applyFullWidthLp(coord);
            sCoordLp = coord.getLayoutParams();
        }
        content.setTranslationX(tx);
    }

    @Override
    public void onAnimationStart(Animator animation) {
    }

    @Override
    public void onAnimationEnd(Animator animation) {
        if (animation != null && animation == sAnimator) {
            finishCurrent();
        }
    }

    @Override
    public void onAnimationCancel(Animator animation) {
    }

    @Override
    public void onAnimationRepeat(Animator animation) {
    }

    /** Stops a running animation immediately without applying any end state. */
    public static void abort() {
        ValueAnimator running = sAnimator;
        sAnimator = null;
        sCoord = null;
        sContent = null;
        sCoordLp = null;
        if (running != null) {
            running.cancel();
        }
    }

    /** hdUi33DrawerFullscreenIcon: true while the drawer is animating towards the collapsed state. */
    public static boolean isCollapsingDrawer() {
        return sAnimator != null && sTargetCollapsed;
    }

    private static void cancelRunning() {
        ValueAnimator running = sAnimator;
        if (running != null) {
            sAnimator = null;
            sCoord = null;
            sContent = null;
            sCoordLp = null;
            running.cancel();
        }
    }

    private static void finishCurrent() {
        View coord = sCoord;
        View content = sContent;
        boolean target = sTargetCollapsed;
        sAnimator = null;
        sCoord = null;
        sContent = null;
        sCoordLp = null;
        if (coord != null && content != null) {
            applyStable(content, coord, target);
        }
    }

    /** Coordinator LP for the app-approved full-width (collapsed) state. */
    private static void applyFullWidthLp(View coord) {
        ViewGroup.LayoutParams lp = coord.getLayoutParams();
        if (!isConstraintLp(lp)) {
            return;
        }
        lp.width = 0;
        setIntField(lp, "leftToLeft", 0);
        setIntField(lp, "leftToRight", -1);
        setIntField(lp, "rightToRight", 0);
        setIntField(lp, "rightToLeft", -1);
        setFloatField(lp, "horizontalWeight", 0f);
        setFloatField(lp, "horizontalBias", DEFAULT_BIAS);
        resolveLp(coord, lp);
        coord.setLayoutParams(lp);
    }

    /** Re-applies the original stable LayoutParams for the requested state (expanded / collapsed). */
    private static void applyStable(View content, View coord, boolean collapse) {
        if (content == null || coord == null) {
            return;
        }
        ViewGroup.LayoutParams lp = coord.getLayoutParams();
        ViewGroup.LayoutParams clp = content.getLayoutParams();
        if (!isConstraintLp(lp) || !isConstraintLp(clp)) {
            return;
        }
        content.setTranslationX(0f);
        setFloatField(clp, "horizontalBias", DEFAULT_BIAS);
        content.setLayoutParams(clp);
        lp.width = 0;
        if (collapse) {
            content.setVisibility(View.GONE);
            setIntField(lp, "leftToLeft", 0);
            setIntField(lp, "leftToRight", -1);
            setIntField(lp, "rightToRight", 0);
            setIntField(lp, "rightToLeft", -1);
            setFloatField(lp, "horizontalWeight", 0f);
            setFloatField(lp, "horizontalBias", DEFAULT_BIAS);
        } else {
            content.setVisibility(View.VISIBLE);
            setIntField(lp, "leftToLeft", 0);
            setIntField(lp, "leftToRight", -1);
            setIntField(lp, "rightToRight", 0);
            setIntField(lp, "rightToLeft", ID_CONTENT);
            setFloatField(lp, "horizontalWeight", 5.0f);
            setFloatField(lp, "horizontalBias", DEFAULT_BIAS);
        }
        resolveLp(coord, lp);
        coord.setLayoutParams(lp);
        coord.requestLayout();
        content.requestLayout();
        // hdUi33DrawerFullscreenIcon: keep the bottom-right fullscreen button in sync with the drawer state
        try {
            Activity act = sDrawerAct != null ? sDrawerAct.get() : null;
            if (act != null) {
                tv.danmaku.bilibilihd.ui.HDPlayerPortraitHelper.onDrawerPanelState(act, collapse);
            }
        } catch (Throwable ignored) {
        }
    }

    private static boolean isConstraintLp(Object lp) {
        return lp != null
                && "androidx.constraintlayout.widget.ConstraintLayout$LayoutParams".equals(lp.getClass().getName());
    }

    private static int stableContentWidth(View content) {
        int w = content.getWidth();
        if (w > 0) {
            return w;
        }
        w = content.getMeasuredWidth();
        if (w > 0) {
            return w;
        }
        ViewGroup.LayoutParams lp = content.getLayoutParams();
        if (lp != null && lp.width > 0) {
            return lp.width;
        }
        return sCw;
    }

    private static void setIntField(Object target, String name, int value) {
        try {
            Field field = target.getClass().getField(name);
            field.setInt(target, value);
        } catch (Throwable ignored) {
        }
    }

    private static void setFloatField(Object target, String name, float value) {
        try {
            Field field = target.getClass().getField(name);
            field.setFloat(target, value);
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

    /**
     * hdUi38StoryMode: ask the native screen-state repository (nq1.a) to switch between
     * fullscreen (e) and half-screen (g). In story mode the coordinator fills the portrait
     * screen; telling the player's own state machine makes it recompute the video playing area
     * for the full portrait viewport instead of keeping the old 16:9 half-screen viewport.
     */
    public static boolean hdStorySetScreenState(Activity activity, boolean fullscreen) {
        try {
            Object repo = findRepo(activity);
            if (repo == null) {
                return false;
            }
            Method m = repo.getClass().getMethod(fullscreen ? "e" : "g");
            m.setAccessible(true);
            m.invoke(repo);
            return true;
        } catch (Throwable ignored) {
            return false;
        }
    }
}
