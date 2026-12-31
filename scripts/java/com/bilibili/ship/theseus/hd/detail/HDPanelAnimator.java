package com.bilibili.ship.theseus.hd.detail;

import android.animation.Animator;
import android.animation.ValueAnimator;
import android.app.Activity;
import android.view.View;
import android.view.ViewGroup;
import android.view.animation.DecelerateInterpolator;

import java.lang.reflect.Field;
import java.lang.reflect.Method;

/**
 * Drawer animation for the HD video detail right-hand intro panel.
 *
 * The animation runs at the display frame rate (ValueAnimator frame callback) and resizes the
 * video area progressively instead of snapping:
 *
 *   coordinator_layout (video area) has a free fixed width animated from
 *   fullW - cw (expanded) <-> fullW (collapsed) with left anchor only,
 *   content_container keeps its fixed width cw and rides on the coordinator's right edge
 *   (translationX compensates the centring bias of its two constraints), so the panel slides
 *   out/in together with the growing/shrinking video area.
 *
 * When the animation ends the original stable LayoutParams are re-applied
 * (expanded: coordinator weight 5 + rightToLeft=content, content VISIBLE;
 *  collapsed: coordinator full-width weight 0, content GONE).
 *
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
    private static int sFullW;
    private static int sCw;
    private static int sStartW;
    private static float sCurW;

    private HDPanelAnimator() {
    }

    public static void setCollapsed(Activity activity, boolean collapse) {
        if (activity == null) {
            return;
        }
        if (tv.danmaku.bilibilihd.ui.HDResponsiveUi.isPortrait()) {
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
            cancelRunning();
            applyStable(content, coord, collapse);
            return;
        }

        ValueAnimator running = sAnimator;
        if (running != null) {
            boolean oldTarget = sTargetCollapsed;
            float curW = sCurW;
            int oldFullW = sFullW;
            int oldCw = sCw;
            sAnimator = null;
            sCoord = null;
            sContent = null;
            sCoordLp = null;
            running.cancel();
            if (oldTarget == collapse) {
                applyStable(content, coord, collapse);
                return;
            }
            if (oldFullW == fullW && oldCw == cw) {
                startAnim(content, coord, collapse, curW, fullW, cw);
                return;
            }
            applyStable(content, coord, oldTarget);
        }

        boolean currentlyExpanded = content.getVisibility() == View.VISIBLE;
        if (collapse != currentlyExpanded) {
            applyStable(content, coord, collapse);
            return;
        }

        int startW = fullW - cw;
        float fromW = collapse ? (float) startW : (float) fullW;
        startAnim(content, coord, collapse, fromW, fullW, cw);
    }

    /** Restores the standard expanded layout immediately (no animation). */
    public static void expandInstant(Activity activity) {
        if (activity == null) {
            return;
        }
        if (tv.danmaku.bilibilihd.ui.HDResponsiveUi.isPortrait()) {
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
        cancelRunning();
        applyStable(content, coord, false);
    }

    private static void startAnim(View content, View coord, boolean collapse, float fromW,
            int fullW, int cw) {
        ViewGroup.LayoutParams contentLp = content.getLayoutParams();
        if (!isConstraintLp(contentLp)) {
            applyStable(content, coord, collapse);
            return;
        }
        setFloatField(contentLp, "horizontalBias", DEFAULT_BIAS);
        content.setLayoutParams(contentLp);
        content.setVisibility(View.VISIBLE);

        int startW = fullW - cw;
        float targetW = collapse ? (float) fullW : (float) startW;

        applyAnimLp(coord, fromW);
        content.setTranslationX((fromW - (float) startW) / 2f);

        sCoord = coord;
        sContent = content;
        sCoordLp = coord.getLayoutParams();
        sTargetCollapsed = collapse;
        sFullW = fullW;
        sCw = cw;
        sStartW = startW;
        sCurW = fromW;

        ValueAnimator anim = ValueAnimator.ofFloat(fromW, targetW);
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
        float w = ((Float) value).floatValue();
        sCurW = w;
        ViewGroup.LayoutParams lp = coord.getLayoutParams();
        if (lp == null || lp != sCoordLp) {
            applyAnimLp(coord, w);
            sCoordLp = coord.getLayoutParams();
        } else {
            lp.width = Math.max(1, Math.round(w));
            coord.setLayoutParams(lp);
        }
        content.setTranslationX((w - (float) sStartW) / 2f);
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

    /**
     * Coordinator LP during the animation: fixed width (animated px), anchored to the left only so
     * the video area grows/shrinks from the left edge.
     */
    private static void applyAnimLp(View coord, float width) {
        ViewGroup.LayoutParams lp = coord.getLayoutParams();
        if (!isConstraintLp(lp)) {
            return;
        }
        lp.width = Math.max(1, Math.round(width));
        setIntField(lp, "leftToLeft", 0);
        setIntField(lp, "leftToRight", -1);
        setIntField(lp, "rightToRight", -1);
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
}
