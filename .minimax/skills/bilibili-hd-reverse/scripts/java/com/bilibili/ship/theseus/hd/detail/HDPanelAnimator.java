package com.bilibili.ship.theseus.hd.detail;

import android.animation.Animator;
import android.animation.ValueAnimator;
import android.app.Activity;
import android.view.View;
import android.view.ViewGroup;
import android.view.animation.PathInterpolator;

import java.lang.reflect.Field;
import java.lang.reflect.Method;

/**
 * Drawer animation for the HD video detail right-hand intro panel (ui14 smooth rewrite).
 *
 * hdUi14SmoothPanel: the old implementation changed coordinator LayoutParams.width on EVERY frame,
 * which forced full ConstraintLayout + player measure/layout on the UI thread (~42ms median frame
 * time measured via gfxinfo) plus per-frame Surface viewport resizes. That produced the visible
 * 'slow then fast' jumpiness (animator advances by wall-clock time while UI frames stall).
 *
 * Now:
 *  - Layout is applied ONCE before the animation (coord fixed width baseW=startW anchored left,
 *    content fixed width cw leftToRight=coord).
 *  - Each animation frame ONLY updates hardware-layer properties: coord.setScaleX(edge/baseW)
 *    (pivotX=0) and content.setTranslationX(edge-baseW). Zero measure/layout and zero Surface
 *    buffer resize during the animation.
 *  - edge goes fullW->startW (reveal) or startW->fullW (collapse); the content card's visual left
 *    edge always equals the video's visual right edge. At p=1 (reveal) scaleX=1 and
 *    translationX=0 match the stable layout exactly, so finishCurrent() applies applyStable with
 *    no visible jump.
 *  - Uses a smooth decelerating cubic-bezier PathInterpolator and keeps the same public API
 *    (setCollapsed / expandInstant / abort) so HDPlayerPortraitHelper callers are unchanged.
 */
public final class HDPanelAnimator implements ValueAnimator.AnimatorUpdateListener, Animator.AnimatorListener {

    private static final int ID_CONTENT = 0x7f090931;
    private static final int ID_COORD = 0x7f090978;
    private static final long DURATION_MS = 300L;

    private static ValueAnimator sAnimator;
    private static View sCoord;
    private static View sContent;
    private static boolean sTargetCollapsed;
    private static float sCurEdge;

    private HDPanelAnimator() {
    }

    public static void setCollapsed(Activity activity, boolean collapse) {
        if (activity == null || tv.danmaku.bilibilihd.ui.HDResponsiveUi.isPortrait()) {
            return;
        }
        View content = activity.findViewById(ID_CONTENT);
        View coord = activity.findViewById(ID_COORD);
        if (content == null || coord == null || coord.getParent() == null) {
            return;
        }
        if (!"androidx.constraintlayout.widget.ConstraintLayout$LayoutParams".equals(coord.getLayoutParams().getClass().getName())
                || !"androidx.constraintlayout.widget.ConstraintLayout$LayoutParams".equals(content.getLayoutParams().getClass().getName())) {
            return;
        }
        View parent = (coord.getParent() instanceof View) ? (View) coord.getParent() : null;
        if (parent == null) {
            cancelRunning(coord, content);
            applyStable(content, coord, collapse);
            return;
        }
        int fullW = parent.getWidth();
        int cw = stableContentWidth(content, fullW);
        if (fullW <= 0 || cw <= 0 || cw >= fullW) {
            cancelRunning(coord, content);
            applyStable(content, coord, collapse);
            return;
        }

        ValueAnimator running = sAnimator;
        if (running != null) {
            boolean oldTarget = sTargetCollapsed;
            float curEdge = sCurEdge;
            cancelRunning(coord, content);
            if (oldTarget == collapse) {
                // Already animating toward this exact state: keep it smooth, do not snap.
                resumeToward(content, coord, collapse, curEdge, fullW, cw);
                return;
            }
            startAnim(content, coord, collapse, curEdge, fullW, cw);
            return;
        }

        boolean expandedNow = (content.getVisibility() == View.VISIBLE)
                && isCoordAtExpandedWidth(coord, fullW, cw)
                && coord.getScaleX() == 1f && content.getTranslationX() == 0f;
        if (!collapse && expandedNow) {
            applyStable(content, coord, false);
            return;
        }
        if (collapse && content.getVisibility() != View.VISIBLE
                && coord.getScaleX() == 1f && content.getTranslationX() == 0f) {
            applyStable(content, coord, true);
            return;
        }

        float fromEdge = collapse ? (float) (fullW - cw) : (float) fullW;
        if (content.getVisibility() == View.VISIBLE && isCoordAtExpandedWidth(coord, fullW, cw)) {
            fromEdge = (float) (fullW - cw);
        }
        startAnim(content, coord, collapse, fromEdge, fullW, cw);
    }

    private static boolean isCoordAtExpandedWidth(View coord, int fullW, int cw) {
        int w = coord.getWidth();
        return w > 0 && Math.abs(w - (fullW - cw)) <= Math.max(4, (fullW - cw) / 50);
    }

    public static void expandInstant(Activity activity) {
        if (activity == null || tv.danmaku.bilibilihd.ui.HDResponsiveUi.isPortrait()) {
            return;
        }
        View content = activity.findViewById(ID_CONTENT);
        View coord = activity.findViewById(ID_COORD);
        if (content == null || coord == null) {
            return;
        }
        cancelRunning(coord, content);
        applyStable(content, coord, false);
    }

    private static void resumeToward(View content, View coord, boolean collapse, float fromEdge, int fullW, int cw) {
        startAnim(content, coord, collapse, fromEdge, fullW, cw);
    }

    private static void startAnim(View content, View coord, boolean collapse, float fromEdge,
            int fullW, int cw) {
        ViewGroup.LayoutParams lpObj = coord.getLayoutParams();
        ViewGroup.LayoutParams clpObj = content.getLayoutParams();
        if (clpObj == null || lpObj == null) {
            cancelRunning(coord, content);
            applyStable(content, coord, collapse);
            return;
        }

        int startW = fullW - cw;
        float targetLeft = (float) startW;
        if (collapse) {
            // When collapsing from an already-collapsed or fullscreen panel, nothing to slide.
            if (content.getVisibility() != View.VISIBLE && fromEdge >= fullW - 2f) {
                applyStable(content, coord, true);
                return;
            }
            targetLeft = (float) fullW;
        } else {
            // When revealing an already-expanded panel, settle immediately.
            if (content.getVisibility() == View.VISIBLE && isCoordAtExpandedWidth(coord, fullW, cw)
                    && content.getTranslationX() == 0f && fromEdge <= startW + 4f) {
                applyStable(content, coord, false);
                return;
            }
        }

        // ONE-TIME layout setup for the animation: ONLY coord gets a fixed width startW (matching
        // startW = fullW - cw). content's own LayoutParams constraints are NEVER touched, so its
        // original constraints naturally place it at x=startW (span width == content width cw).
        setFloatField(clpObj, "horizontalBias", 0.5f);

        lpObj.width = startW;
        setIntField(lpObj, "leftToLeft", 0);
        setIntField(lpObj, "leftToRight", -1);
        setIntField(lpObj, "rightToRight", -1);
        setIntField(lpObj, "rightToLeft", -1);
        setFloatField(lpObj, "horizontalWeight", 0f);
        setFloatField(lpObj, "horizontalBias", 0.5f);
        resolveLp(coord, lpObj);

        coord.setPivotX(0f);
        coord.setPivotY(0f);
        content.setVisibility(View.VISIBLE);
        applyEdge(coord, content, startW, fromEdge);

        coord.setLayoutParams(lpObj);
        content.setLayoutParams(clpObj);

        sCoord = coord;
        sContent = content;
        sTargetCollapsed = collapse;
        sCurEdge = fromEdge;

        float finalTargetEdge = targetLeft;
        // ValueAnimator drives progress 0..1 (linear time); PathInterpolator shapes easing.
        ValueAnimator anim = ValueAnimator.ofFloat(fromEdge, finalTargetEdge);
        anim.setDuration(DURATION_MS);
        anim.setInterpolator(new PathInterpolator(0.2f, 0.0f, 0.0f, 1.0f));
        HDPanelAnimator listener = new HDPanelAnimator();
        anim.addUpdateListener(listener);
        anim.addListener(listener);
        sAnimator = anim;
        anim.start();
    }

    private static void applyEdge(View coord, View content, float startW, float edge) {
        float scale = (startW > 0f) ? (edge / startW) : 1f;
        if (scale < 0.01f) {
            scale = 0.01f;
        }
        // coord visual right edge = 0 + startW * (edge/startW) = edge.
        // content is laid out at x=startW (its available span width equals its own width cw),
        // so translationX = (edge - startW) puts content's visual left edge at exactly edge.
        coord.setScaleX(scale);
        content.setTranslationX(edge - startW);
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
            return;
        }
        Object value = animation.getAnimatedValue();
        if (!(value instanceof Float)) {
            return;
        }
        float edge = ((Float) value).floatValue();
        sCurEdge = edge;
        // Only hardware transform properties are touched here -> NO requestLayout, NO Surface resize.
        float startW = (float) coord.getLayoutParams().width;
        applyEdge(coord, content, startW, edge);
    }

    @Override public void onAnimationStart(Animator animation) { }

    @Override
    public void onAnimationEnd(Animator animation) {
        if (animation != null && animation == sAnimator) {
            finishCurrent();
        }
    }

    @Override public void onAnimationCancel(Animator animation) { }
    @Override public void onAnimationRepeat(Animator animation) { }

    public static void abort() {
        View coord = sCoord;
        View content = sContent;
        cancelRunning(coord, content);
    }

    private static void cancelRunning(View coord, View content) {
        ValueAnimator running = sAnimator;
        sAnimator = null;
        sCoord = null;
        sContent = null;
        if (running != null) {
            running.cancel();
        }
        if (coord != null) {
            coord.setScaleX(1f);
        }
        if (content != null) {
            content.setTranslationX(0f);
        }
    }

    private static void finishCurrent() {
        View coord = sCoord;
        View content = sContent;
        boolean target = sTargetCollapsed;
        sAnimator = null;
        sCoord = null;
        sContent = null;
        if (coord != null && content != null) {
            applyStable(content, coord, target);
        }
    }

    private static void applyStable(View content, View coord, boolean collapse) {
        if (content == null || coord == null) {
            return;
        }
        ViewGroup.LayoutParams lp = coord.getLayoutParams();
        ViewGroup.LayoutParams clp = content.getLayoutParams();
        if (lp == null || clp == null) {
            return;
        }
        content.setTranslationX(0f);
        coord.setScaleX(1f);
        coord.setPivotX(0f);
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

    private static int stableContentWidth(View content, int fullW) {
        if (content == null) {
            return 0;
        }
        int w = content.getWidth();
        if (w > 0 && w < fullW / 2) {
            return w;
        }
        w = content.getMeasuredWidth();
        if (w > 0 && w < fullW / 2) {
            return w;
        }
        ViewGroup.LayoutParams lp = content.getLayoutParams();
        if (lp != null && lp.width > 0 && lp.width < fullW / 2) {
            return lp.width;
        }
        // Known HD intro card width is ~375dp (~797px on 340dpi landscape). Used when GONE has 0 measured width.
        float density = content.getResources().getDisplayMetrics().density;
        int fallback = Math.round(375f * density);
        if (fallback < fullW / 2) {
            return fallback;
        }
        return fullW * 3 / 10;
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
