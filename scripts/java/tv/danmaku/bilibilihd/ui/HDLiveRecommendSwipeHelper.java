package tv.danmaku.bilibilihd.ui;

import android.animation.Animator;
import android.animation.AnimatorListenerAdapter;
import android.animation.ValueAnimator;
import android.app.Activity;
import android.content.res.Configuration;
import android.graphics.Point;
import android.util.DisplayMetrics;
import android.view.MotionEvent;
import android.view.SurfaceView;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewTreeObserver;
import android.view.Window;
import android.view.animation.DecelerateInterpolator;
import android.widget.RelativeLayout;

import java.lang.ref.WeakReference;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;

/**
 * Controls the live room "more live" recommendation panel.
 *
 * Landscape: the panel is open by default (native HD_HALF_LAND layout). Swiping right inside the
 * panel slides it out to the right (same 280 ms decelerate drawer animation as the video detail
 * page) and expands roomContainerView to the full screen so the video fills it. Swiping left from
 * the right side of the screen slides the panel back in over the full-width video, then restores
 * the video to the left 65% once the panel covers the right side.
 *
 * Portrait: the panel is closed by default on entry and on rotation. A left swipe from the right
 * side slides it in as an overlay on top of the full-width video; it never changes the size of
 * roomContainerView. Swiping right on the panel slides it back out.
 */
public final class HDLiveRecommendSwipeHelper {

    private static final int ID_PANEL = 0x7f092cf6; // recommendContainer
    private static final int ID_TITLE = 0x7f092cf7; // recommendContainerTitle
    private static final int ID_CONTAINER = 0x7f092e9c; // roomContainerView
    private static final int ID_PLAYER = 0x7f092a35; // player_view_container
    private static final int ID_BIZ = 0x7f0929d8; // player_biz_container
    private static final int ID_CTRL = 0x7f09116c; // fl_play_controller
    private static final int ID_CHRONOS = 0x7f0929dc; // player_chronos_view
    private static final long DURATION_MS = 280L;
    private static final float PANEL_RATIO = 0.35f;
    private static final int MATCH = ViewGroup.LayoutParams.MATCH_PARENT;

    private static final ArrayList<MotionEvent> pending = new ArrayList<MotionEvent>();
    private static boolean tracking;
    private static boolean triggered;
    private static float downX;
    private static float downY;
    private static float slop;
    private static float dirSlop;

    private static WeakReference<View> sDecorRef;
    private static WeakReference<Activity> sActivityRef;
    private static View sObservedDecor;
    private static ViewTreeObserver.OnGlobalLayoutListener sLayoutListener;
    private static boolean sWantOpen;
    private static int sLastOrientation;
    private static int sPanelWidth;
    private static boolean sEnforcing;

    private static ValueAnimator sAnimator;
    private static View sAnimPanel;
    private static View sAnimTitle;
    private static int sVideoSizeState;
    private static int sVideoSizeW;
    private static int sVideoSizeH;

    private HDLiveRecommendSwipeHelper() {
    }

    /** Called from LiveRoomActivityV3.onResume / onConfigurationChanged. */
    public static void onHostState(Activity activity) {
        try {
            if (activity == null || activity.isFinishing()) {
                return;
            }
            Window win = activity.getWindow();
            View decor = win != null ? win.getDecorView() : null;
            if (decor == null) {
                return;
            }
            sActivityRef = new WeakReference<Activity>(activity);
            boolean newDecor = sDecorRef == null || sDecorRef.get() != decor;
            if (newDecor) {
                cancelAnim();
                sDecorRef = new WeakReference<View>(decor);
                sLastOrientation = 0;
                sPanelWidth = 0;
                attachLayoutListener(decor);
            }
            int orientation = activity.getResources().getConfiguration().orientation;
            if (orientation != sLastOrientation) {
                sLastOrientation = orientation;
                boolean wantOpen = orientation == Configuration.ORIENTATION_LANDSCAPE;
                applyStable(activity, decor, wantOpen);
                HDResponsiveUi.dbg("live host orient=" + orientation + " open=" + wantOpen);
            } else {
                enforce(activity, decor);
            }
        } catch (Throwable ignored) {
        }
    }

    private static void attachLayoutListener(final View decor) {
        if (sObservedDecor == decor && sLayoutListener != null) {
            return;
        }
        if (sObservedDecor != null && sLayoutListener != null) {
            try {
                ViewTreeObserver old = sObservedDecor.getViewTreeObserver();
                if (old != null && old.isAlive()) {
                    old.removeOnGlobalLayoutListener(sLayoutListener);
                }
            } catch (Throwable ignored) {
            }
        }
        sLayoutListener = new ViewTreeObserver.OnGlobalLayoutListener() {
            @Override
            public void onGlobalLayout() {
                if (sAnimator != null || sEnforcing) {
                    return;
                }
                try {
                    Activity a = sActivityRef != null ? sActivityRef.get() : null;
                    if (a == null || a.isFinishing()) {
                        return;
                    }
                    View d = sDecorRef != null ? sDecorRef.get() : null;
                    if (d == null) {
                        return;
                    }
                    int orientation = a.getResources().getConfiguration().orientation;
                    if (orientation != sLastOrientation) {
                        sLastOrientation = orientation;
                        sWantOpen = orientation == Configuration.ORIENTATION_LANDSCAPE;
                        applyStable(a, d, sWantOpen);
                    } else {
                        enforce(a, d);
                    }
                } catch (Throwable ignored) {
                }
            }
        };
        sObservedDecor = decor;
        ViewTreeObserver vto = decor.getViewTreeObserver();
        if (vto != null && vto.isAlive()) {
            vto.addOnGlobalLayoutListener(sLayoutListener);
        }
    }

    private static boolean isLandscape(Activity activity) {
        return activity.getResources().getConfiguration().orientation == Configuration.ORIENTATION_LANDSCAPE;
    }

    private static int decorWidth(Activity activity, View decor) {
        int dw = decor != null ? decor.getWidth() : 0;
        if (dw > 0) {
            return dw;
        }
        try {
            DisplayMetrics dm = activity.getResources().getDisplayMetrics();
            return dm.widthPixels;
        } catch (Throwable t) {
            return 0;
        }
    }

    private static int resolvePanelWidth(Activity activity, View panel, View decor) {
        if (panel != null) {
            int w = panel.getWidth();
            if (w > 0) {
                sPanelWidth = w;
                return w;
            }
            int mw = panel.getMeasuredWidth();
            if (mw > 0) {
                sPanelWidth = mw;
                return mw;
            }
        }
        if (sPanelWidth > 0) {
            return sPanelWidth;
        }
        try {
            DisplayMetrics dm = activity.getResources().getDisplayMetrics();
            int maxDim = Math.max(dm.widthPixels, dm.heightPixels);
            sPanelWidth = Math.round(maxDim * PANEL_RATIO);
        } catch (Throwable t) {
        }
        if (sPanelWidth <= 0) {
            int dw = decorWidth(activity, decor);
            sPanelWidth = Math.round(dw * PANEL_RATIO);
        }
        return sPanelWidth;
    }

    private static int panelTopMargin(Activity activity, View panel) {
        if (panel != null) {
            ViewGroup.LayoutParams lp = panel.getLayoutParams();
            if (lp instanceof RelativeLayout.LayoutParams) {
                int tm = ((RelativeLayout.LayoutParams) lp).topMargin;
                if (tm > 0) {
                    return tm;
                }
            }
        }
        try {
            int resId = activity.getResources().getIdentifier("status_bar_height", "dimen", "android");
            if (resId > 0) {
                int h = activity.getResources().getDimensionPixelSize(resId);
                if (h > 0) {
                    return h;
                }
            }
        } catch (Throwable ignored) {
        }
        return 0;
    }

    private static void applyContainer(Activity activity, View decor, View container, boolean full, int pw) {
        if (container == null) {
            return;
        }
        int dw = decorWidth(activity, decor);
        if (dw <= 0) {
            return;
        }
        int targetW = full ? MATCH : Math.max(1, dw - pw);
        int bar = full ? 0 : panelTopMargin(activity, decor != null ? decor.findViewById(ID_PANEL) : null);
        ViewGroup.LayoutParams lp = container.getLayoutParams();
        if (lp == null) {
            return;
        }
        if (lp instanceof RelativeLayout.LayoutParams) {
            RelativeLayout.LayoutParams rlp = (RelativeLayout.LayoutParams) lp;
            if (rlp.width != targetW || rlp.height != MATCH || rlp.topMargin != bar) {
                rlp.width = targetW;
                rlp.height = MATCH;
                rlp.topMargin = bar;
                container.setLayoutParams(rlp);
                HDResponsiveUi.dbg("live container w=" + targetW + " bar=" + bar + " full=" + full);
            }
        } else if (lp.width != targetW || lp.height != MATCH) {
            lp.width = targetW;
            lp.height = MATCH;
            container.setLayoutParams(lp);
        }
    }

    private static boolean forceMatch(View v) {
        if (v == null) {
            return false;
        }
        ViewGroup.LayoutParams lp = v.getLayoutParams();
        if (lp == null) {
            return false;
        }
        boolean changed = false;
        if (lp.width != MATCH || lp.height != MATCH) {
            lp.width = MATCH;
            lp.height = MATCH;
            changed = true;
        }
        if (lp instanceof ViewGroup.MarginLayoutParams) {
            ViewGroup.MarginLayoutParams m = (ViewGroup.MarginLayoutParams) lp;
            if (m.topMargin != 0 || m.leftMargin != 0 || m.rightMargin != 0 || m.bottomMargin != 0) {
                m.setMargins(0, 0, 0, 0);
                changed = true;
            }
        }
        if (changed) {
            v.setLayoutParams(lp);
        }
        return changed;
    }

    private static void collectSurfaceViews(View root, ArrayList<SurfaceView> out) {
        if (root == null) {
            return;
        }
        if (root instanceof SurfaceView) {
            out.add((SurfaceView) root);
            return;
        }
        if (root instanceof ViewGroup) {
            ViewGroup g = (ViewGroup) root;
            for (int i = 0; i < g.getChildCount(); i++) {
                collectSurfaceViews(g.getChildAt(i), out);
            }
        }
    }

    private static void gatherSurfaces(View decor, ArrayList<SurfaceView> out) {
        out.clear();
        if (decor == null) {
            return;
        }
        collectSurfaceViews(decor.findViewById(ID_PLAYER), out);
        collectSurfaceViews(decor.findViewById(ID_BIZ), out);
    }

    /**
     * The live player resizes its own surface when the room container expands to full screen and
     * already letterboxes / crops the stream correctly for the new viewport, so the surfaces must
     * keep their identity transform. (An extra center-crop scale computed from the old panel-open
     * viewport double-zoomed the stream and cropped the full-screen playback.)
     */
    private static boolean applyVideoFill(Activity activity, View decor, boolean full, int pw) {
        ArrayList<SurfaceView> svs = new ArrayList<SurfaceView>();
        gatherSurfaces(decor, svs);
        if (svs.isEmpty()) {
            return false;
        }
        boolean changed = false;
        for (int i = 0; i < svs.size(); i++) {
            SurfaceView sv = svs.get(i);
            if (sv.getScaleX() != 1f || sv.getScaleY() != 1f
                    || sv.getTranslationX() != 0f || sv.getTranslationY() != 0f
                    || sv.getPivotX() != 0f || sv.getPivotY() != 0f) {
                sv.setPivotX(0f);
                sv.setPivotY(0f);
                sv.setScaleX(1f);
                sv.setScaleY(1f);
                sv.setTranslationX(0f);
                sv.setTranslationY(0f);
                changed = true;
            }
        }
        if (changed) {
            HDResponsiveUi.dbg("live video reset full=" + full + " n=" + svs.size());
        }
        return changed;
    }

    private static boolean videoNeedsChange(Activity activity, View decor, int pw) {
        return videoNeedsReset(decor);
    }

    private static boolean videoNeedsReset(View decor) {
        ArrayList<SurfaceView> svs = new ArrayList<SurfaceView>();
        gatherSurfaces(decor, svs);
        for (int i = 0; i < svs.size(); i++) {
            SurfaceView sv = svs.get(i);
            if (sv.getScaleX() != 1f || sv.getScaleY() != 1f
                    || sv.getTranslationX() != 0f || sv.getTranslationY() != 0f) {
                return true;
            }
        }
        return false;
    }

    private static boolean playerNeedsChange(View decor) {
        int[] ids = new int[]{ID_PLAYER, ID_BIZ, ID_CTRL};
        for (int i = 0; i < ids.length; i++) {
            View v = decor.findViewById(ids[i]);
            if (v == null) {
                continue;
            }
            ViewGroup.LayoutParams lp = v.getLayoutParams();
            if (lp == null) {
                continue;
            }
            if (lp.width != MATCH || lp.height != MATCH) {
                return true;
            }
            if (lp instanceof ViewGroup.MarginLayoutParams) {
                ViewGroup.MarginLayoutParams m = (ViewGroup.MarginLayoutParams) lp;
                if (m.topMargin != 0 || m.leftMargin != 0 || m.rightMargin != 0 || m.bottomMargin != 0) {
                    return true;
                }
            }
        }
        return false;
    }

    /** Landscape full-screen: let the player views fill the expanded room container. */
    private static void applyPlayerFull(View decor) {
        if (decor == null) {
            return;
        }
        int[] ids = new int[]{ID_PLAYER, ID_BIZ, ID_CTRL};
        boolean changed = false;
        for (int i = 0; i < ids.length; i++) {
            if (forceMatch(decor.findViewById(ids[i]))) {
                changed = true;
            }
        }
        if (changed) {
            HDResponsiveUi.dbg("live player full");
        }
    }

    private static boolean containerNeedsChange(Activity activity, View decor, View container, boolean open, int pw) {
        if (container == null) {
            return false;
        }
        int dw = decorWidth(activity, decor);
        if (dw <= 0) {
            return false;
        }
        int targetW = open ? Math.max(1, dw - pw) : MATCH;
        int bar = open ? panelTopMargin(activity, decor.findViewById(ID_PANEL)) : 0;
        ViewGroup.LayoutParams lp = container.getLayoutParams();
        if (lp == null) {
            return false;
        }
        if (lp instanceof RelativeLayout.LayoutParams) {
            RelativeLayout.LayoutParams rlp = (RelativeLayout.LayoutParams) lp;
            return rlp.width != targetW || rlp.height != MATCH || rlp.topMargin != bar;
        }
        return lp.width != targetW || lp.height != MATCH;
    }

    /**
     * The live video is composited by the Chronos JS scene inside the rect published through
     * LiveChronosRpcRemoteService.onVideoSizeChanged(PlayerSizeInfo). Resizing the Android views
     * alone leaves the JS layer drawing the picture in the old panel-open rect, so re-publish the
     * current video area to the JS layer whenever the panel is collapsed or expanded.
     */
    private static void syncChronosVideoArea(final Activity activity, final View decor, boolean open, int pw) {
        if (decor == null) {
            return;
        }
        int dw = decor.getWidth();
        int dh = decor.getHeight();
        if (dw <= 0 || dh <= 0) {
            return;
        }
        int bar = open ? panelTopMargin(activity, decor.findViewById(ID_PANEL)) : 0;
        int targetW = open ? Math.max(1, dw - pw) : dw;
        int targetH = Math.max(1, dh - bar);
        int state = open ? 1 : 2;
        if (state == sVideoSizeState && targetW == sVideoSizeW && targetH == sVideoSizeH) {
            return;
        }
        sVideoSizeState = state;
        sVideoSizeW = targetW;
        sVideoSizeH = targetH;
        final int w = targetW;
        final int h = targetH;
        decor.postDelayed(new Runnable() {
            @Override
            public void run() {
                if (sVideoSizeState == state) {
                    publishChronosVideoSize(decor, w, h);
                }
            }
        }, 180L);
        // The Chronos provider can still be null right after the room is created; send once more.
        decor.postDelayed(new Runnable() {
            @Override
            public void run() {
                if (sVideoSizeState == state) {
                    publishChronosVideoSize(decor, w, h);
                }
            }
        }, 600L);
    }

    private static void publishChronosVideoSize(View decor, int targetW, int targetH) {
        try {
            View cv = decor.findViewById(ID_CHRONOS);
            if (cv == null) {
                return;
            }
            Object controller = cv.getClass().getMethod("getChronosController").invoke(cv);
            if (controller == null) {
                return;
            }
            Object provider = null;
            Class<?> cls = controller.getClass();
            while (cls != null && provider == null) {
                try {
                    Field f = cls.getDeclaredField("Q");
                    f.setAccessible(true);
                    Object v = f.get(controller);
                    if (v != null && !(v instanceof String)) {
                        try {
                            v.getClass().getMethod("d");
                            provider = v;
                        } catch (NoSuchMethodException ignored2) {
                        }
                    }
                } catch (NoSuchFieldException ignored) {
                }
                cls = cls.getSuperclass();
            }
            if (provider == null) {
                HDResponsiveUi.dbg("live video area: provider missing");
                return;
            }
            Method dm = provider.getClass().getMethod("d");
            dm.setAccessible(true);
            Object sender = dm.invoke(provider);
            if (sender == null) {
                return;
            }
            float density = decor.getResources().getDisplayMetrics().density;
            if (density <= 0f) {
                density = 1f;
            }
            int dpW = Math.round(targetW / density);
            int dpH = Math.round(targetH / density);
            int pxW = Math.round(dpW * density);
            int pxH = Math.round(dpH * density);
            Class<?> infoCls = Class.forName("com.bilibili.bililive.room.ui.roomv3.player.LiveRoomPlayerViewModel$d");
            Class<?> modeCls = Class.forName("com.bilibili.bililive.room.ui.roomv3.player.resize.LivePlayerResizeView$StreamScreenMode");
            Object mode = null;
            Object[] modes = modeCls.getEnumConstants();
            if (modes != null) {
                for (int i = 0; i < modes.length; i++) {
                    if ("UNKNOWN".equals(String.valueOf(modes[i]))) {
                        mode = modes[i];
                    }
                }
                if (mode == null && modes.length > 0) {
                    mode = modes[0];
                }
            }
            Constructor<?> ctor = infoCls.getConstructor(int.class, int.class, int.class,
                    int.class, int.class, modeCls);
            Object info = ctor.newInstance(pxW, pxH, 0, 0, 0, mode);
            Method send = null;
            Method[] methods = sender.getClass().getMethods();
            for (int i = 0; i < methods.length; i++) {
                Method m = methods[i];
                if ("m".equals(m.getName()) && m.getParameterTypes().length == 1
                        && m.getParameterTypes()[0] == infoCls) {
                    send = m;
                    break;
                }
            }
            if (send == null) {
                HDResponsiveUi.dbg("live video area: sender m() missing");
                return;
            }
            send.setAccessible(true);
            send.invoke(sender, info);
            HDResponsiveUi.dbg("live video area -> JS " + pxW + "x" + pxH + " dp=" + dpW + "x" + dpH);
        } catch (Throwable t) {
            HDResponsiveUi.dbg("live video area fail " + t);
        }
    }

    /** Brings the panel and container back to the settled state without animation. */
    private static void applyStable(Activity activity, View decor, boolean open) {
        cancelAnim();
        View panel = decor.findViewById(ID_PANEL);
        if (panel == null) {
            sWantOpen = open;
            return;
        }
        View title = decor.findViewById(ID_TITLE);
        View container = decor.findViewById(ID_CONTAINER);
        int pw = resolvePanelWidth(activity, panel, decor);
        boolean landscape = isLandscape(activity);
        ViewGroup.LayoutParams lp = panel.getLayoutParams();
        if (lp != null && lp.height != MATCH) {
            lp.height = MATCH;
            panel.setLayoutParams(lp);
        }
        panel.setTranslationX(0f);
        if (title != null) {
            title.setTranslationX(0f);
        }
        if (open) {
            if (title != null) {
                title.setVisibility(View.VISIBLE);
            }
            panel.setVisibility(View.VISIBLE);
            if (landscape) {
                applyContainer(activity, decor, container, false, pw);
                applyVideoFill(activity, decor, false, pw);
                syncChronosVideoArea(activity, decor, true, pw);
            }
        } else {
            panel.setVisibility(View.GONE);
            if (title != null) {
                title.setVisibility(View.GONE);
            }
            if (landscape) {
                applyContainer(activity, decor, container, true, pw);
                applyPlayerFull(decor);
                applyVideoFill(activity, decor, true, pw);
                syncChronosVideoArea(activity, decor, false, pw);
            }
        }
        if (!landscape) {
            applyVideoFill(activity, decor, false, pw);
            if (sVideoSizeState != 0) {
                sVideoSizeState = 0;
                sVideoSizeW = 1664;
                sVideoSizeH = 1532;
                decor.postDelayed(new Runnable() {
                    @Override
                    public void run() {
                        if (sVideoSizeState == 0) {
                            publishChronosVideoSize(decor, 1664, 1532);
                        }
                    }
                }, 180L);
                decor.postDelayed(new Runnable() {
                    @Override
                    public void run() {
                        if (sVideoSizeState == 0) {
                            publishChronosVideoSize(decor, 1664, 1532);
                        }
                    }
                }, 600L);
            }
        }
        sWantOpen = open;
    }

    private static void enforce(Activity activity, View decor) {
        if (sAnimator != null || sEnforcing) {
            return;
        }
        View panel = decor.findViewById(ID_PANEL);
        if (panel == null) {
            return;
        }
        View title = decor.findViewById(ID_TITLE);
        int pw = resolvePanelWidth(activity, panel, decor);
        boolean landscape = isLandscape(activity);
        boolean needs;
        if (sWantOpen) {
            needs = panel.getVisibility() != View.VISIBLE || Math.abs(panel.getTranslationX()) > 0.5f;
            if (title != null && (title.getVisibility() != View.VISIBLE
                    || Math.abs(title.getTranslationX()) > 0.5f)) {
                needs = true;
            }
        } else {
            needs = panel.getVisibility() != View.GONE;
            if (title != null && title.getVisibility() != View.GONE) {
                needs = true;
            }
        }
        if (landscape) {
            View container = decor.findViewById(ID_CONTAINER);
            if (containerNeedsChange(activity, decor, container, sWantOpen, pw)) {
                needs = true;
            }
            if (!sWantOpen && playerNeedsChange(decor)) {
                needs = true;
            }
            if (sWantOpen && videoNeedsReset(decor)) {
                needs = true;
            }
            if (!sWantOpen && videoNeedsChange(activity, decor, pw)) {
                needs = true;
            }
        } else if (videoNeedsReset(decor)) {
            needs = true;
        }
        if (!needs) {
            return;
        }
        sEnforcing = true;
        try {
            applyStable(activity, decor, sWantOpen);
        } finally {
            sEnforcing = false;
        }
    }

    private static void finishEndpoint(Activity activity, View decor, boolean open, int pw, boolean landscape) {
        sWantOpen = open;
        View panel = decor.findViewById(ID_PANEL);
        View title = decor.findViewById(ID_TITLE);
        View container = decor.findViewById(ID_CONTAINER);
        if (panel == null) {
            return;
        }
        if (open) {
            panel.setTranslationX(0f);
            panel.setVisibility(View.VISIBLE);
            if (title != null) {
                title.setTranslationX(0f);
                title.setVisibility(View.VISIBLE);
            }
            if (landscape) {
                applyContainer(activity, decor, container, false, pw);
                applyVideoFill(activity, decor, false, pw);
                syncChronosVideoArea(activity, decor, true, pw);
            }
        } else {
            panel.setTranslationX(0f);
            panel.setVisibility(View.GONE);
            if (title != null) {
                title.setTranslationX(0f);
                title.setVisibility(View.GONE);
            }
            if (landscape) {
                applyContainer(activity, decor, container, true, pw);
                applyPlayerFull(decor);
                applyVideoFill(activity, decor, true, pw);
                syncChronosVideoArea(activity, decor, false, pw);
            }
        }
        HDResponsiveUi.dbg("live settle open=" + open + " land=" + landscape + " pw=" + pw);
    }

    private static void animateTo(final Activity activity, final View decor, final boolean open) {
        View panel = decor.findViewById(ID_PANEL);
        if (panel == null) {
            return;
        }
        View title = decor.findViewById(ID_TITLE);
        View container = decor.findViewById(ID_CONTAINER);
        int dw = decorWidth(activity, decor);
        if (dw <= 0) {
            applyStable(activity, decor, open);
            return;
        }
        int pw = resolvePanelWidth(activity, panel, decor);
        boolean landscape = isLandscape(activity);
        float from;
        if (sAnimator != null) {
            boolean oldTarget = sWantOpen;
            float cur = sAnimPanel != null ? sAnimPanel.getTranslationX() : 0f;
            cancelAnim();
            if (oldTarget == open) {
                finishEndpoint(activity, decor, open, pw, landscape);
                return;
            }
            from = cur;
        } else {
            boolean visible = panel.getVisibility() == View.VISIBLE;
            if (open) {
                if (visible) {
                    float tx = panel.getTranslationX();
                    if (Math.abs(tx) < 0.5f) {
                        applyStable(activity, decor, true);
                        return;
                    }
                    from = tx;
                } else {
                    from = pw;
                }
            } else {
                if (!visible) {
                    applyStable(activity, decor, false);
                    return;
                }
                from = panel.getTranslationX();
            }
        }
        final float to = open ? 0f : (float) pw;
        if (panel.getVisibility() != View.VISIBLE) {
            panel.setTranslationX(from);
            if (title != null) {
                title.setTranslationX(from);
                title.setVisibility(View.VISIBLE);
            }
            panel.setVisibility(View.VISIBLE);
            ViewGroup.LayoutParams lp = panel.getLayoutParams();
            if (lp != null && lp.height != MATCH) {
                lp.height = MATCH;
                panel.setLayoutParams(lp);
            }
        } else {
            panel.setTranslationX(from);
            if (title != null) {
                title.setTranslationX(from);
                if (title.getVisibility() != View.VISIBLE) {
                    title.setVisibility(View.VISIBLE);
                }
            }
        }
        // Landscape: keep the video full width behind the sliding panel for the whole animation.
        if (landscape) {
            applyContainer(activity, decor, container, true, pw);
            applyPlayerFull(decor);
            applyVideoFill(activity, decor, true, pw);
        }
        final View fPanel = panel;
        final View fTitle = title;
        final ValueAnimator anim = ValueAnimator.ofFloat(from, to);
        anim.setDuration(DURATION_MS);
        anim.setInterpolator(new DecelerateInterpolator());
        anim.addUpdateListener(new ValueAnimator.AnimatorUpdateListener() {
            @Override
            public void onAnimationUpdate(ValueAnimator a) {
                if (a != sAnimator) {
                    return;
                }
                Object value = a.getAnimatedValue();
                if (!(value instanceof Float)) {
                    return;
                }
                float tx = ((Float) value).floatValue();
                if (fPanel != null) {
                    fPanel.setTranslationX(tx);
                }
                if (fTitle != null) {
                    fTitle.setTranslationX(tx);
                }
            }
        });
        anim.addListener(new AnimatorListenerAdapter() {
            @Override
            public void onAnimationEnd(Animator a) {
                if (a != sAnimator) {
                    return;
                }
                sAnimator = null;
                sAnimPanel = null;
                sAnimTitle = null;
                finishEndpoint(activity, decor, open, pw, landscape);
            }
        });
        sAnimator = anim;
        sAnimPanel = panel;
        sAnimTitle = title;
        sWantOpen = open;
        HDResponsiveUi.dbg("live anim open=" + open + " from=" + from + " to=" + to + " land=" + landscape);
        anim.start();
    }

    private static void cancelAnim() {
        ValueAnimator running = sAnimator;
        sAnimator = null;
        sAnimPanel = null;
        sAnimTitle = null;
        if (running != null) {
            try {
                running.cancel();
            } catch (Throwable ignored) {
            }
        }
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
            if (sDecorRef == null || sDecorRef.get() != decor || sActivityRef == null
                    || sActivityRef.get() != activity) {
                onHostState(activity);
            }
            int action = ev.getActionMasked();
            if (tracking && triggered) {
                if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
                    tracking = false;
                    triggered = false;
                    discardHeld();
                }
                return true;
            }
            if (sAnimator != null) {
                return false;
            }
            if (action == MotionEvent.ACTION_DOWN) {
                discardHeld();
                tracking = false;
                triggered = false;
                int orientation = activity.getResources().getConfiguration().orientation;
                if (orientation != sLastOrientation) {
                    onHostState(activity);
                } else {
                    enforce(activity, decor);
                }
                View panel = decor.findViewById(ID_PANEL);
                if (panel == null) {
                    return false;
                }
                int dw = decor.getWidth();
                if (dw <= 0) {
                    return false;
                }
                int pw = resolvePanelWidth(activity, panel, decor);
                boolean open = sWantOpen;
                float x = ev.getX();
                float y = ev.getY();
                HDResponsiveUi.dbg("live down x=" + x + " y=" + y + " dw=" + dw + " open=" + open
                        + " pw=" + pw + " land=" + isLandscape(activity));
                if (!open) {
                    if (x < dw * 0.55f) {
                        return false;
                    }
                } else {
                    if (x < dw - pw - 8) {
                        return false;
                    }
                }
                float density = activity.getResources().getDisplayMetrics().density;
                slop = 28f * density;
                dirSlop = 8f * density;
                downX = x;
                downY = y;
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
                    if (!sWantOpen && dx < 0) {
                        HDResponsiveUi.dbg("live show dx=" + dx);
                        animateTo(activity, decor, true);
                        discardHeld();
                        triggered = true;
                        return true;
                    }
                    if (sWantOpen && dx > 0) {
                        HDResponsiveUi.dbg("live hide dx=" + dx);
                        animateTo(activity, decor, false);
                        discardHeld();
                        triggered = true;
                        return true;
                    }
                }
                if (ay > slop && ay > ax) {
                    // Vertical gesture: hand it back to the player list.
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

    private static void resetGesture() {
        discardHeld();
        tracking = false;
        triggered = false;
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
