package tv.danmaku.bilibilihd.ui;

import android.app.Activity;
import android.content.Context;
import android.content.pm.ActivityInfo;
import android.content.res.Configuration;
import android.os.SystemClock;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewTreeObserver;
import android.widget.FrameLayout;
import android.widget.LinearLayout;

import com.bilibili.ship.theseus.hd.detail.HDPanelAnimator;

import java.lang.ref.WeakReference;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

/**
 * Portrait layout for the HD video detail (player) page.
 *
 * Landscape keeps the original layout: video on the left and a 375dp panel on the right, where
 * only one tab page (intro OR comments) is visible at a time. In portrait the page is rebuilt in
 * place without recreating the activity:
 *
 *   - coordinator_layout (video area) becomes top full-width with a 16:9 height,
 *   - content_container fills the remaining height below it,
 *   - the two existing ViewPager page views (intro page and comment page) are moved into a
 *     vertical two-slot container (intro on top, comments below) so both are visible together,
 *   - the pager and the tab strip are hidden.
 *
 * Rotating back restores the original LayoutParams, visibility and re-attaches the pages to the
 * pager, so media playback and the fragment state are never torn down.
 */
public final class HDPlayerPortraitHelper {

    private static final int ID_COORD = 0x7f090978;
    private static final int ID_CONTENT = 0x7f090931;
    private static final int ID_PAGER = 0x7f092897;
    private static final int ID_TABS = 0x7f0935bd;
    private static final int ID_TABS_BACK = 0x7f0935be;
    private static final int ID_SHADOW = 0x7f0930bb;
    private static final int ID_BOTTOM = 0x7f091146;
    private static final int ID_UNDER = 0x7f093d2e;
    private static final int ID_INTRO_RECYCLER = 0x7f092d2a;
    private static final int ID_COMMENT_CONTAINER = 0x7f09088f;
    /** In-player nested page container (UP author space etc.) inside content_container. */
    private static final int ID_NESTED_PAGER = 0x7f09117c;

    private static final int UNSET = -1;
    private static final int PARENT = 0;

    private static final String CLS_LP = "androidx.constraintlayout.widget.ConstraintLayout$LayoutParams";

    private static WeakReference<Activity> sActivity;
    private static WeakReference<Activity> sPlayerActivity;
    private static boolean sForcedFullscreenLandscape;
    private static boolean sPanelRevealPending;
    private static boolean sRestoringPortrait;
    private static boolean sEntered;
    private static int sVideoH;
    private static int sCustomVideoH;
    private static LinearLayout sSlots;
    private static FrameLayout sTopSlot;
    private static FrameLayout sBottomSlot;
    private static View sCoordRef;
    private static View sContentRef;
    private static View sPagerRef;
    private static boolean sPagerWasVisible = true;
    private static ViewTreeObserver.OnGlobalLayoutListener sListener;
    private static long sLastGuard;
    private static SnapLp sCoordSnap;
    private static SnapLp sContentSnap;

    private static final List<PageRec> sPages = new ArrayList<PageRec>();
    private static final List<HiddenRec> sHidden = new ArrayList<HiddenRec>();
    private static final android.os.Handler sHandler = new android.os.Handler(android.os.Looper.getMainLooper());
    private static int sSyncCount;
    private static Runnable sHintRunnable;
    private static int sHintAttempts;
    private static final Runnable sSyncRunnable = new Runnable() {
        @Override
        public void run() {
            if (!sEntered) {
                return;
            }
            syncPages();
            sSyncCount++;
            if (sSyncCount < 60 && sPages.size() < 2) {
                sHandler.postDelayed(this, 150L);
            }
        }
    };

    private HDPlayerPortraitHelper() {
    }

    private static final class PageRec {
        View view;
        ViewGroup.LayoutParams lp;
        int index;
        boolean comment;

        PageRec(View v, ViewGroup.LayoutParams p, int i, boolean c) {
            view = v;
            lp = p;
            index = i;
            comment = c;
        }
    }

    private static final class HiddenRec {
        View view;
        int visibility;

        HiddenRec(View v, int vis) {
            view = v;
            visibility = vis;
        }
    }

    private static final class SnapLp {
        int width;
        int height;
        int leftToLeft;
        int leftToRight;
        int leftToTop;
        int leftToBottom;
        int rightToRight;
        int rightToLeft;
        int rightToTop;
        int rightToBottom;
        int topToTop;
        int topToBottom;
        int topToLeft;
        int topToRight;
        int bottomToBottom;
        int bottomToTop;
        int bottomToLeft;
        int bottomToRight;
        float horizontalWeight;
        float verticalWeight;
        float horizontalBias;
        float verticalBias;
    }

    /** Maps the app's landscape-only orientation requests to "follow the user rotation". */
    public static void requestOrientation(Activity activity, int orientation) {
        if (activity == null) {
            return;
        }
        sPlayerActivity = new WeakReference<Activity>(activity);
        int mapped = orientation;
        switch (orientation) {
            case ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE:
            case ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE:
            case ActivityInfo.SCREEN_ORIENTATION_REVERSE_LANDSCAPE:
            case ActivityInfo.SCREEN_ORIENTATION_USER_LANDSCAPE:
                if (sForcedFullscreenLandscape) {
                    mapped = ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE;
                } else if (sRestoringPortrait) {
                    mapped = ActivityInfo.SCREEN_ORIENTATION_PORTRAIT;
                } else {
                    mapped = ActivityInfo.SCREEN_ORIENTATION_FULL_USER;
                }
                break;
            default:
                break;
        }
        try {
            activity.setRequestedOrientation(mapped);
        } catch (Throwable ignored) {
        }
        HDResponsiveUi.dbg("player req orient=" + orientation + " mapped=" + mapped + " forced=" + sForcedFullscreenLandscape);
    }

    /**
     * Fullscreen button of the HD player (GeminiPlayerFullscreenWidget). A landscape video in
     * the portrait page must rotate to landscape fullscreen; a vertical video keeps its vertical
     * fullscreen path untouched.
     */
    public static void onPlayerFullscreenClick(android.view.View widget) {
        try {
            if (widget == null) {
                return;
            }
            Activity a = findActivity(widget.getContext());
            if (a == null) {
                a = sPlayerActivity != null ? sPlayerActivity.get() : null;
            }
            if (a == null || a.isFinishing()) {
                return;
            }
            sPlayerActivity = new WeakReference<Activity>(a);
            if (isVerticalVideo(widget)) {
                HDResponsiveUi.dbg("fs click vertical video, keep mode");
                return;
            }
            if (isActivityPortrait(a)) {
                sForcedFullscreenLandscape = true;
                sRestoringPortrait = false;
                HDResponsiveUi.dbg("fs click portrait: force landscape");
                a.setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE);
            } else {
                sForcedFullscreenLandscape = false;
                HDResponsiveUi.dbg("fs click already landscape");
            }
        } catch (Throwable ignored) {
        }
    }

    private static boolean sFullscreenActive; // hdUi26RevertAnim: state flag only (ui18-22 portrait layout)

    /** Called by the screen state repository before it publishes the new ScreenState. */
    public static void onScreenStateFullscreen(boolean fullscreen) {
        sFullscreenActive = fullscreen; // hdUi26RevertAnim
        sLastInnerH = -1; // hdUi20FullscreenLp: reset cached inner height so exit restores it
        if (fullscreen) {
            sPanelRevealPending = false;
            // hdUi36DrawerQualitySwitch: native fullscreen has its own quality switch; drop our drawer one
            Activity fsAct = sPlayerActivity != null ? sPlayerActivity.get() : null;
            if (fsAct == null && sActivity != null) {
                fsAct = sActivity.get();
            }
            HDDrawerQualityHelper.sync(fsAct, false);
            return;
        }
        final Activity exitAct = sPlayerActivity != null ? sPlayerActivity.get() : null;
        if (exitAct != null && !exitAct.isFinishing()) {
            // hdUi20FullscreenLp: restore portrait split layout + inner video height after fullscreen exit
            for (long dly : new long[] { 150L, 450L, 900L }) {
                sHandler.postDelayed(new Runnable() {
                    @Override
                    public void run() {
                        try {
                            if (!exitAct.isFinishing() && isActivityPortraitLocal(exitAct) && !isFullscreenMode(exitAct)) {
                                apply(exitAct, true);
                                View c0 = exitAct.findViewById(ID_COORD);
                                View ct0 = exitAct.findViewById(ID_CONTENT);
                                if (c0 != null && ct0 != null && sEntered) {
                                    if (sVideoH <= 0) sVideoH = defaultPortraitVideoH(exitAct);
                                    applyInnerVideoHeight(c0, sVideoH);
                                    applyPortraitLp(c0, ct0);
                                    sLastInnerH = sVideoH;
                                }
                            }
                        } catch (Throwable ignored) {
                        }
                    }
                }, dly);
            }
        }
        if (!sForcedFullscreenLandscape) {
            return;
        }
        if (sPanelRevealPending) {
            // The user swiped the intro panel back out of landscape fullscreen: leave the player's
            // fullscreen state but keep landscape so the video shrinks back beside the panel
            // instead of rotating to the portrait split layout.
            sPanelRevealPending = false;
            HDResponsiveUi.dbg("fs exit: keep landscape for panel");
            final Activity pa = sPlayerActivity != null ? sPlayerActivity.get() : null;
            if (pa != null && !pa.isFinishing()) {
                sHandler.postDelayed(new Runnable() {
                    @Override
                    public void run() {
                        try {
                            HDPanelAnimator.setCollapsed(pa, false);
                        } catch (Throwable ignored) {
                        }
                    }
                }, 300L);
            }
            return;
        }
        sForcedFullscreenLandscape = false;
        final Activity a = sPlayerActivity != null ? sPlayerActivity.get() : null;
        if (a == null || a.isFinishing()) {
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
            return;
        }
        sForcedFullscreenLandscape = false;
        try {
            // We entered fullscreen from the portrait page: rotate back to portrait first (a flat
            // device gives the sensor no orientation, so FULL_USER alone would stay landscape),
            // then hand control back to "follow the user rotation" for later device rotation.
            sRestoringPortrait = true;
            HDResponsiveUi.dbg("fs exit: restore portrait");
            a.setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_PORTRAIT);
            sHandler.postDelayed(new Runnable() {
                @Override
                public void run() {
                    try {
                        if (sForcedFullscreenLandscape || a.isFinishing()) {
                            return;
                        }
                        sRestoringPortrait = false;
                        HDResponsiveUi.dbg("fs exit delayed: follow-user");
                        a.setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_FULL_USER);
                    } catch (Throwable ignored) {
                    }
                }
            }, 450L);
        } catch (Throwable ignored) {
        }
    }

    /** True when the intro panel is visible and actually on screen (not pushed off by fullscreen). */
    public static boolean isPanelExpandedForSwipe(Activity activity) {
        try {
            if (activity == null) {
                return false;
            }
            View content = activity.findViewById(ID_CONTENT);
            if (content == null || content.getVisibility() != View.VISIBLE) {
                return false;
            }
            int[] loc = new int[2];
            content.getLocationInWindow(loc);
            int w = windowWidth(activity);
            return w <= 0 || loc[0] < w - 1;
        } catch (Throwable ignored) {
            return false;
        }
    }

    private static int windowWidth(Activity activity) {
        try {
            if (activity == null) {
                return 0;
            }
            android.view.Window win = activity.getWindow();
            View decor = win != null ? win.getDecorView() : null;
            int w = decor != null ? decor.getWidth() : 0;
            if (w <= 0) {
                w = activity.getResources().getDisplayMetrics().widthPixels;
            }
            return w;
        } catch (Throwable ignored) {
            return 0;
        }
    }

    private static boolean isPanelOffscreen(Activity activity) {
        try {
            if (activity == null) {
                return false;
            }
            View content = activity.findViewById(ID_CONTENT);
            if (content == null || content.getVisibility() != View.VISIBLE) {
                return false;
            }
            int[] loc = new int[2];
            content.getLocationInWindow(loc);
            int w = windowWidth(activity);
            return w > 0 && loc[0] >= w - 1;
        } catch (Throwable ignored) {
            return false;
        }
    }

    /** Entry point for the intro panel swipe helper: collapse normally, or reveal from fullscreen. */
    public static void onPanelSwipe(Activity activity, boolean collapse) {
        if (activity == null) {
            return;
        }
        try {
            if (HDResponsiveUi.isInOrientationTransition()) {
                HDResponsiveUi.dbg("onPanelSwipe ignored: orientation transition cooling");
                return;
            }
        } catch (Throwable ignored) {
        }
        try {
            if (!collapse && (sFullscreenActive || isPanelOffscreen(activity) || isFullscreenMode(activity))) {
                revealPanelFromFullscreen(activity);
                return;
            }
        } catch (Throwable ignored) {
        }
        try {
            HDPanelAnimator.setCollapsed(activity, collapse);
        } catch (Throwable ignored) {
        }
    }

    private static void revealPanelFromFullscreen(final Activity activity) {
        sPanelRevealPending = true;
        HDResponsiveUi.dbg("panel reveal from fullscreen");
        boolean sent = false;
        try {
            // Only send BACK while the player is still in fullscreen; otherwise BACK would finish
            // the detail activity instead of revealing the panel.
            if (isFullscreenMode(activity)) {
                activity.onBackPressed();
                sent = true;
            }
        } catch (Throwable ignored) {
        }
        if (!sent) {
            sPanelRevealPending = false;
            try {
                HDPanelAnimator.setCollapsed(activity, false);
            } catch (Throwable ignored) {
            }
            return;
        }
        sHandler.postDelayed(new Runnable() {
            @Override
            public void run() {
                if (sPanelRevealPending) {
                    sPanelRevealPending = false;
                    HDResponsiveUi.dbg("panel reveal fallback");
                    try {
                        HDPanelAnimator.setCollapsed(activity, false);
                    } catch (Throwable ignored) {
                    }
                }
            }
        }, 600L);
    }

    // ---- hdUi33DrawerFullscreenIcon: 抽屉收起简介卡片后的「伪全屏」按钮/图标同步 ----
    // 抽屉收起后 content_container 为 GONE、视频全宽，但 App ScreenState 仍是半屏：半屏控制条右下角
    // 仍是 GeminiPlayerFullscreenWidget(gemini_halfscreen_expand，「进入全屏」图标)。这里把它改成原生全屏
    // 控制条同款的「切回半屏 / 收起」图标，点击时恢复简介卡片（不再进入原生全屏、不触发 repo 重排）。
    private static final int ID_HALFSCREEN_EXPAND = 0x7f0912be;
    private static final int DRAWABLE_FULLSCREEN_SWITCH_HALF = 0x7f08103d;
    private static final int DRAWABLE_FULLSCREEN_EXPAND_H = 0x7f081052;

    /** True when the intro panel was hidden by our landscape drawer and the player is not natively fullscreen. */
    public static boolean isDrawerPseudoFullscreen(Activity activity) {
        try {
            if (activity == null || isActivityPortraitLocal(activity)) {
                return false;
            }
            if (HDPanelAnimator.isNativeFullscreen(activity)) {
                return false;
            }
            if (HDPanelAnimator.isCollapsingDrawer()) {
                return true;
            }
            View content = activity.findViewById(ID_CONTENT);
            return content != null && content.getVisibility() != View.VISIBLE;
        } catch (Throwable ignored) {
            return false;
        }
    }

    /** Hook at the start of GeminiPlayerFullscreenWidget.onClick: in pseudo fullscreen the button reveals the panel. */
    public static boolean onDrawerFullscreenButtonClick(View widget) {
        try {
            if (widget == null) {
                return false;
            }
            Activity a = findActivity(widget.getContext());
            if (a == null || a.isFinishing() || !isDrawerPseudoFullscreen(a)) {
                return false;
            }
            HDResponsiveUi.dbg("fullscreen button in drawer pseudo fullscreen -> reveal intro panel");
            HDPanelAnimator.setCollapsed(a, false);
            return true;
        } catch (Throwable ignored) {
            return false;
        }
    }

    /** Hook at the end of GeminiPlayerFullscreenWidget.b2(): switch to the half-screen (collapse) icon when collapsed. */
    public static void onFullscreenWidgetIcon(View widget) {
        try {
            if (widget == null || !(widget instanceof android.widget.ImageView)) {
                return;
            }
            Activity a = findActivity(widget.getContext());
            if (a == null) {
                return;
            }
            boolean pseudo = isDrawerPseudoFullscreen(a);
            // hdUi36DrawerQualitySwitch: the quality switch is shown in all landscape half-screen states
            // (intro panel expanded or drawer-collapsed pseudo fullscreen); helper excludes portrait/fullscreen.
            HDDrawerQualityHelper.sync(a, true);
            if (!pseudo) {
                return;
            }
            android.graphics.drawable.Drawable d = a.getDrawable(DRAWABLE_FULLSCREEN_SWITCH_HALF);
            if (d != null) {
                ((android.widget.ImageView) widget).setImageDrawable(d);
            }
        } catch (Throwable ignored) {
        }
    }

    /** Called by HDPanelAnimator when our drawer reaches its stable state: refresh the fullscreen button icon. */
    public static void onDrawerPanelState(Activity activity, boolean collapsed) {
        try {
            if (activity == null) {
                return;
            }
            if (isActivityPortraitLocal(activity)) {
                HDDrawerQualityHelper.sync(activity, false); // hdUi36DrawerQualitySwitch: never in portrait
                return;
            }
            // hdUi36DrawerQualitySwitch: landscape half-screen (expanded or pseudo fullscreen) keeps the
            // native quality switch; helper excludes portrait/fullscreen.
            HDDrawerQualityHelper.sync(activity, true);
            View w = activity.findViewById(ID_HALFSCREEN_EXPAND);
            if (w == null || !(w instanceof android.widget.ImageView)) {
                return;
            }
            if (collapsed) {
                onFullscreenWidgetIcon(w);
                return;
            }
            // Expanded: let the widget recompute its native expand icon (horizontal / vertical video).
            try {
                Method b2 = w.getClass().getDeclaredMethod("b2");
                b2.setAccessible(true);
                b2.invoke(w);
            } catch (Throwable ignored) {
                android.graphics.drawable.Drawable d = activity.getDrawable(DRAWABLE_FULLSCREEN_EXPAND_H);
                if (d != null) {
                    ((android.widget.ImageView) w).setImageDrawable(d);
                }
            }
        } catch (Throwable ignored) {
        }
    }

    private static Activity findActivity(Context ctx) {
        while (ctx != null) {
            if (ctx instanceof Activity) {
                return (Activity) ctx;
            }
            if (ctx instanceof android.content.ContextWrapper) {
                ctx = ((android.content.ContextWrapper) ctx).getBaseContext();
            } else {
                return null;
            }
        }
        return null;
    }

    private static boolean isVerticalVideo(android.view.View widget) {
        try {
            Field[] fields = widget.getClass().getDeclaredFields();
            for (int i = 0; i < fields.length; i++) {
                Field f = fields[i];
                if ("tv.danmaku.biliplayerv2.DisplayOrientation".equals(f.getType().getName())) {
                    f.setAccessible(true);
                    Object v = f.get(widget);
                    return v != null && "VERTICAL".equals(v.toString());
                }
            }
        } catch (Throwable ignored) {
        }
        return false;
    }

    private static boolean isActivityPortrait(Activity a) {
        try {
            Configuration cfg = a.getResources().getConfiguration();
            return cfg != null && cfg.orientation == Configuration.ORIENTATION_PORTRAIT;
        } catch (Throwable ignored) {
            return false;
        }
    }

    public static void apply(Activity activity, boolean portrait) {
        if (activity == null || activity.isFinishing()) {
            return;
        }
        try {
            View coord = activity.findViewById(ID_COORD);
            View content = activity.findViewById(ID_CONTENT);
            if (coord == null || content == null) {
                return;
            }
            // hdUi38StoryMode: vertical story mode owns the whole portrait page (full-screen player).
            if (portrait && HDStoryModeHelper.onApplyStory(activity, coord, content)) {
                return;
            }
            if (sActivity == null || sActivity.get() != activity) {
                resetState();
                sActivity = new WeakReference<Activity>(activity);
                sCoordSnap = null;
                sContentSnap = null;
            }
            if (portrait) {
                // hdUi18Fix: do not fight native fullscreen layout while in fullscreen.
                if (isFullscreenMode(activity)) {
                    applyFullscreenLp(activity, coord, content);
                    HDStoryModeHelper.setEntryVisible(activity, false); // hdUi38StoryMode
                    return;
                }
                if (sHeightDragging || HDVideoHeightDragHelper.isDragging()) {
                    return;
                }
                maintainNonFullscreenHeight(activity, coord);
                if (!sEntered) {
                    enter(activity, coord, content);
                }
                boolean vertVid = isVerticalVideoInActivity(activity);
                if (vertVid && sCustomVideoH > 0) {
                    sVideoH = sCustomVideoH;
                } else if (!vertVid && sCustomVideoH != 0) {
                    sCustomVideoH = 0;
                    sVideoH = defaultPortraitVideoH(activity);
                }
                if (!sHeightDragging && sLastInnerH != sVideoH) {
                    sLastInnerH = sVideoH;
                    applyInnerVideoHeight(coord, sVideoH);
                }
                if (!lpIsPortrait(coord, content)) {
                    applyPortraitLp(coord, content);
                }
                HDStoryModeHelper.syncEntry(activity, coord); // hdUi38StoryMode
            } else {
                HDStoryModeHelper.setEntryVisible(activity, false); // hdUi38StoryMode
                if (sEntered) {
                    exit(activity, coord, content);
                }
            }
        } catch (Throwable ignored) {
        }
    }

    private static void resetState() {
        sEntered = false;
        sSlots = null;
        sTopSlot = null;
        sBottomSlot = null;
        sCoordRef = null;
        sContentRef = null;
        sPagerRef = null;
        sListener = null;
        sPages.clear();
        sHidden.clear();
    }

    // ------------------------------------------------------------------ portrait enter / exit

    private static void enter(Activity activity, View coord, View content) {
        View pager = activity.findViewById(ID_PAGER);
        if (pager == null) {
            return;
        }
        // The landscape intro drawer may be collapsed (or mid-animation) when the user rotates to
        // portrait. Normalize it to the canonical expanded landscape state first, otherwise the
        // snapshot below records the collapsed full-width coordinator LP and exit() later restores
        // it, leaving the intro panel half off-screen in landscape.
        abortPanelAnim();
        applyExpandedLandscapeLp(coord, content);
        if (sCoordSnap == null) {
            sCoordSnap = snapshot(coord);
        }
        if (sContentSnap == null) {
            sContentSnap = snapshot(content);
        }
        sCoordRef = coord;
        sContentRef = content;
        sPagerRef = pager;
        sPagerWasVisible = pager.getVisibility() == View.VISIBLE;

        int w = activity.getResources().getDisplayMetrics().widthPixels;
        int h = activity.getResources().getDisplayMetrics().heightPixels;
        int videoH = (int) (w * 9f / 16f);
        int maxH = (int) (h * 0.5f);
        if (videoH > maxH) {
            videoH = maxH;
        }
        if (videoH < 0) {
            videoH = 0;
        }
        sVideoH = videoH;

        try {
            HDPanelAnimator.abort();
        } catch (Throwable ignored) {
        }

        hideAux(activity);
        if (sSlots == null) {
            buildSlots(activity, content, pager);
        }
        sEntered = true;
        applyPortraitLp(coord, content);
        attachGuard(coord, content);
        syncPages();
        startSyncLoop();
        content.requestLayout();
    }

    private static final int[] AUX_IDS = new int[] { ID_TABS, ID_TABS_BACK, ID_SHADOW, ID_BOTTOM, ID_UNDER };

    private static void hideAux(Activity activity) {
        sHidden.clear();
        for (int i = 0; i < AUX_IDS.length; i++) {
            hideById(activity, AUX_IDS[i]);
        }
    }

    /**
     * Hides one auxiliary view and remembers its original visibility so exit() can restore it.
     * Safe to call repeatedly: the first recorded visibility wins and later calls only re-hide a
     * view the app brought back (the ad slot below the player re-shows itself once an ad loads).
     */
    private static void hideById(Activity activity, int id) {
        if (activity == null) {
            return;
        }
        View v = null;
        try {
            v = activity.findViewById(id);
        } catch (Throwable ignored) {
        }
        if (v == null) {
            return;
        }
        boolean known = false;
        for (int i = 0; i < sHidden.size(); i++) {
            if (sHidden.get(i).view == v) {
                known = true;
                break;
            }
        }
        if (!known) {
            sHidden.add(new HiddenRec(v, v.getVisibility()));
        }
        if (v.getVisibility() != View.GONE) {
            v.setVisibility(View.GONE);
        }
    }

    private static void buildSlots(Activity activity, View content, View pager) {
        Context ctx = content.getContext();
        LinearLayout ll = new LinearLayout(ctx);
        // v3: portrait player shows intro (left) and comments (right) as two equal side-by-side columns.
        ll.setOrientation(LinearLayout.HORIZONTAL);
        ll.setClickable(false);
        ll.setFocusable(false);

        FrameLayout top = new FrameLayout(ctx);
        FrameLayout bottom = new FrameLayout(ctx);
        View divider = new View(ctx);
        divider.setBackgroundColor(0xFFE4E4E4);

        // hdUi34NoWeightMeasure: do NOT use width=0 + weight for the two columns. LinearLayout's
        // first measure pass hands weighted children an UNSPECIFIED width; RecyclerView then measures
        // its items unbounded and Compose layouts inside (OGV intro headline: OGVHeadlineTitleKt,
        // fixedWidth(maxWidth - 69)) crash with "Can't represent a size of 2147483578 in Constraints"
        // when an OGV/bangumi detail page is opened in portrait. Use fixed pixel widths instead and
        // keep them in sync on layout changes.
        int slotTotal = content.getWidth();
        if (slotTotal <= 0) {
            slotTotal = ctx.getResources().getDisplayMetrics().widthPixels;
        }
        if (slotTotal <= 0) {
            slotTotal = 1080;
        }
        int slotHalf = Math.max(0, (slotTotal - 2) / 2);
        int slotRest = Math.max(0, slotTotal - 2 - slotHalf);
        ll.addView(top, new LinearLayout.LayoutParams(slotHalf, ViewGroup.LayoutParams.MATCH_PARENT));
        ll.addView(divider, new LinearLayout.LayoutParams(2, ViewGroup.LayoutParams.MATCH_PARENT));
        ll.addView(bottom, new LinearLayout.LayoutParams(slotRest, ViewGroup.LayoutParams.MATCH_PARENT));
        final FrameLayout fTopSlot = top;
        final FrameLayout fBottomSlot = bottom;
        ll.addOnLayoutChangeListener(new View.OnLayoutChangeListener() {
            @Override
            public void onLayoutChange(View v, int l, int t, int r, int b, int ol, int ot, int or, int ob) {
                int w = r - l;
                if (w <= 0) {
                    return;
                }
                int half = Math.max(0, (w - 2) / 2);
                int rest = Math.max(0, w - 2 - half);
                ViewGroup.LayoutParams lpTop = fTopSlot.getLayoutParams();
                if (lpTop != null && lpTop.width != half) {
                    lpTop.width = half;
                    lpTop.height = ViewGroup.LayoutParams.MATCH_PARENT;
                    fTopSlot.setLayoutParams(lpTop);
                }
                ViewGroup.LayoutParams lpBottom = fBottomSlot.getLayoutParams();
                if (lpBottom != null && lpBottom.width != rest) {
                    lpBottom.width = rest;
                    lpBottom.height = ViewGroup.LayoutParams.MATCH_PARENT;
                    fBottomSlot.setLayoutParams(lpBottom);
                }
            }
        });

        ViewGroup.LayoutParams fillLp = createFillConstraintLp();
        if (fillLp == null) {
            fillLp = new ViewGroup.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
        }
        addSlotsBelowNestedPage(content, ll, fillLp);
        sSlots = ll;
        sTopSlot = top;
        sBottomSlot = bottom;
        // Pages are moved by syncPages(): at this moment the pager may not have populated yet,
        // because it only instantiates its fragment pages on its first measure/layout pass.
    }

    /**
     * hdUi27NestedPageOnTop: the app opens in-player nested pages (UP author space, nested video
     * detail, ...) inside fl_tab_pager_container, a direct child of content_container. In landscape
     * that container sits above the pager and covers the panel, but in portrait the intro/comment
     * pages live in sSlots which used to be appended AFTER it, so the slots drew on top of the
     * nested page and both layers appeared overlapped. Insert sSlots right before the nested
     * container so the nested page covers it exactly like in landscape.
     */
    private static void addSlotsBelowNestedPage(View content, View slots, ViewGroup.LayoutParams lp) {
        if (!(content instanceof ViewGroup)) {
            return;
        }
        ViewGroup group = (ViewGroup) content;
        try {
            View nested = content.findViewById(ID_NESTED_PAGER);
            if (nested != null && nested != slots && nested.getParent() == group) {
                int idx = group.indexOfChild(nested);
                if (idx >= 0) {
                    group.addView(slots, idx, lp);
                    return;
                }
            }
        } catch (Throwable ignored) {
        }
        group.addView(slots, lp);
    }

    /**
     * Moves every page view currently inside the pager into the portrait slots, and hides the pager
     * once at least one page has been taken over. Called repeatedly (layout callback + handler loop)
     * so pages created asynchronously after entry are picked up too.
     */
    private static void syncPages() {
        if (!sEntered || sPagerRef == null || sSlots == null || sTopSlot == null || sBottomSlot == null) {
            return;
        }
        View pager = sPagerRef;
        if (!(pager instanceof ViewGroup)) {
            if (pager.getVisibility() != View.GONE) {
                pager.setVisibility(View.GONE);
            }
            return;
        }
        ViewGroup pagerGroup = (ViewGroup) pager;
        int n = pagerGroup.getChildCount();
        if (n > 0) {
            List<PageRec> toMove = new ArrayList<PageRec>();
            for (int i = 0; i < n; i++) {
                View child = pagerGroup.getChildAt(i);
                if (!(child instanceof ViewGroup)) {
                    continue;
                }
                boolean isComment = child.findViewById(ID_COMMENT_CONTAINER) != null;
                boolean isIntro = child.findViewById(ID_INTRO_RECYCLER) != null;
                if (!isComment && !isIntro) {
                    isComment = sTopSlot.getChildCount() > 0;
                }
                toMove.add(new PageRec(child, child.getLayoutParams(), i, isComment));
            }
            for (int i = 0; i < toMove.size(); i++) {
                PageRec r = toMove.get(i);
                pagerGroup.removeView(r.view);
                FrameLayout target = r.comment ? sBottomSlot : sTopSlot;
                if (target.getChildCount() > 0) {
                    target = (target == sBottomSlot) ? sTopSlot : sBottomSlot;
                }
                target.addView(r.view, new FrameLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
                sPages.add(r);
                if (r.comment) {
                    // The comment page only starts loading while it is the visible hint target.
                    // In landscape the ViewPager marks page 1 visible when the user taps its tab;
                    // in portrait both pages are shown at once, so mark the comment page visible
                    // explicitly (after its inner fragment has been created).
                    Activity act = sActivity != null ? sActivity.get() : null;
                    scheduleCommentHint(act, r.view);
                }
            }
            if (!toMove.isEmpty()) {
                sTopSlot.requestLayout();
                sBottomSlot.requestLayout();
            }
        }
        if (!sPages.isEmpty() && pager.getVisibility() != View.GONE) {
            pager.setVisibility(View.GONE);
        }
    }

    private static void scheduleCommentHint(final Activity activity, final View pageView) {
        if (activity == null || pageView == null) {
            return;
        }
        if (sHintRunnable != null) {
            sHandler.removeCallbacks(sHintRunnable);
        }
        sHintAttempts = 0;
        sHintRunnable = new Runnable() {
            @Override
            public void run() {
                if (!sEntered) {
                    return;
                }
                sHintAttempts++;
                boolean done = tryHintComment(activity, pageView);
                if (!done && sHintAttempts < 40) {
                    sHandler.postDelayed(this, 150L);
                }
            }
        };
        sHandler.postDelayed(sHintRunnable, 60L);
    }

    private static boolean tryHintComment(Activity activity, View pageView) {
        try {
            Object frag = findFragmentByView(activity, pageView);
            if (frag == null) {
                return false;
            }
            if (frag.getClass().getName().endsWith("TheseusCommentFragment")) {
                // Wait until its inner comment fragment exists; setUserVisibleCompat only forwards
                // to that inner fragment.
                if (getFieldValue(frag, "e") == null) {
                    return false;
                }
            }
            invokeSetUserVisibleHint(frag, true);
            setChildFragmentsVisible(frag, true);
            return true;
        } catch (Throwable t) {
            return true;
        }
    }

    private static Object findFragmentByView(Activity activity, View pageView) {
        if (activity == null || pageView == null) {
            return null;
        }
        try {
            Object fm = activity.getClass().getMethod("getSupportFragmentManager").invoke(activity);
            if (fm == null) {
                return null;
            }
            Object listObj = fm.getClass().getMethod("getFragments").invoke(fm);
            if (!(listObj instanceof List)) {
                return null;
            }
            List<?> frags = (List<?>) listObj;
            for (int i = 0; i < frags.size(); i++) {
                Object frag = frags.get(i);
                if (frag == null) {
                    continue;
                }
                try {
                    Object fv = frag.getClass().getMethod("getView").invoke(frag);
                    if (fv == pageView) {
                        return frag;
                    }
                } catch (Throwable ignored) {
                }
            }
        } catch (Throwable ignored) {
        }
        return null;
    }

    private static void setChildFragmentsVisible(Object frag, boolean visible) {
        try {
            Object cfm = frag.getClass().getMethod("getChildFragmentManager").invoke(frag);
            if (cfm == null) {
                return;
            }
            Object listObj = cfm.getClass().getMethod("getFragments").invoke(cfm);
            if (!(listObj instanceof List)) {
                return;
            }
            List<?> list = (List<?>) listObj;
            for (int i = 0; i < list.size(); i++) {
                Object child = list.get(i);
                if (child != null) {
                    invokeSetUserVisibleHint(child, visible);
                }
            }
        } catch (Throwable ignored) {
        }
    }

    private static void invokeSetUserVisibleHint(Object frag, boolean visible) {
        try {
            frag.getClass().getMethod("setUserVisibleHint", boolean.class)
                    .invoke(frag, Boolean.valueOf(visible));
        } catch (Throwable ignored) {
        }
    }

    private static Object getFieldValue(Object target, String name) {
        Class<?> c = target.getClass();
        while (c != null) {
            try {
                Field f = c.getDeclaredField(name);
                f.setAccessible(true);
                return f.get(target);
            } catch (NoSuchFieldException e) {
                c = c.getSuperclass();
            } catch (Throwable t) {
                return null;
            }
        }
        return null;
    }

    private static void startSyncLoop() {
        sSyncCount = 0;
        sHandler.removeCallbacks(sSyncRunnable);
        sHandler.postDelayed(sSyncRunnable, 120L);
    }

    private static void stopSyncLoop() {
        sHandler.removeCallbacks(sSyncRunnable);
    }

    private static ViewGroup.LayoutParams createFillConstraintLp() {
        try {
            Class<?> lpCls = Class.forName(CLS_LP);
            Constructor<?> ctor = lpCls.getConstructor(int.class, int.class);
            Object lp = ctor.newInstance(Integer.valueOf(0), Integer.valueOf(0));
            setIntField(lp, "leftToLeft", PARENT);
            setIntField(lp, "leftToRight", UNSET);
            setIntField(lp, "rightToRight", PARENT);
            setIntField(lp, "rightToLeft", UNSET);
            setIntField(lp, "topToTop", PARENT);
            setIntField(lp, "topToBottom", UNSET);
            setIntField(lp, "bottomToBottom", PARENT);
            setIntField(lp, "bottomToTop", UNSET);
            setFloatField(lp, "horizontalWeight", 0f);
            setFloatField(lp, "verticalWeight", 0f);
            setFloatField(lp, "horizontalBias", 0.5f);
            setFloatField(lp, "verticalBias", 0.5f);
            resolveLp(null, lp);
            return (ViewGroup.LayoutParams) lp;
        } catch (Throwable t) {
            return null;
        }
    }

    // --- ui18 helpers ---
    public static boolean isFullscreenMode(Activity activity) {
        try {
            if (sFullscreenActive || HDPanelAnimator.isNativeFullscreen(activity)) {
                return true;
            }
            if (activity != null && (activity.getWindow().getAttributes().flags & android.view.WindowManager.LayoutParams.FLAG_FULLSCREEN) != 0) {
                return true;
            }
        } catch (Throwable ignored) {
        }
        return false;
    }

    private static int defaultPortraitVideoH(Activity activity) {
        int w = activity.getResources().getDisplayMetrics().widthPixels;
        int h = activity.getResources().getDisplayMetrics().heightPixels;
        int videoH = (int) (w * 9f / 16f);
        int maxH = (int) (h * 0.5f);
        return videoH > maxH ? maxH : videoH;
    }

    private static Field sOrientFieldCache;
    private static long sVertCheckMs;
    private static boolean sVertCheckVal;

    public static boolean isVerticalVideoInActivity(Activity activity) {
        long now = SystemClock.uptimeMillis();
        if (now - sVertCheckMs < 200L) {
            return sVertCheckVal;
        }
        sVertCheckMs = now;
        sVertCheckVal = computeVerticalVideoInActivity(activity);
        return sVertCheckVal;
    }

    private static boolean computeVerticalVideoInActivity(Activity activity) {
        try {
            if (activity == null) return false;
            View coord = activity.findViewById(ID_COORD);
            Object orient = findOrientFieldFast(coord, 0);
            return orient != null && "VERTICAL".equals(orient.toString());
        } catch (Throwable ignored) {
            return false;
        }
    }

    private static Object findOrientFieldFast(Object obj, int depth) {
        if (obj == null) return null;
        if (sOrientFieldCache != null) {
            try {
                Object v = findByOwner(obj, sOrientFieldCache.getDeclaringClass(), sOrientFieldCache);
                if (v != null) return v;
            } catch (Throwable ignored) {
            }
        }
        return findOrientField(obj, 0);
    }

    private static Object findByOwner(Object obj, Class<?> owner, Field f) {
        if (obj == null) return null;
        if (owner.isInstance(obj)) {
            try {
                Object v = f.get(obj);
                if (v != null) return v;
            } catch (Throwable ignored) {
            }
        }
        if (obj instanceof ViewGroup) {
            ViewGroup g = (ViewGroup) obj;
            for (int i = 0; i < g.getChildCount(); i++) {
                Object r = findByOwner(g.getChildAt(i), owner, f);
                if (r != null) return r;
            }
        }
        return null;
    }

    private static Object findOrientField(Object obj, int depth) {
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
                            sOrientFieldCache = f;
                            return v;
                        }
                    }
                } catch (Throwable ignored) {
                }
            }
            cls = cls.getSuperclass();
        }
        if (obj instanceof ViewGroup) {
            ViewGroup g = (ViewGroup) obj;
            for (int i = 0; i < g.getChildCount(); i++) {
                Object r = findOrientField(g.getChildAt(i), depth + 1);
                if (r != null) return r;
            }
        }
        return null;
    }

    private static int sLastInnerH = -1;

    private static boolean sHeightDragging;

    public static void beginHeightDrag(Activity activity) {
        sHeightDragging = true; // hdUi22ContentFollowDivider
        try {
            View coord = activity != null ? activity.findViewById(ID_COORD) : null;
            View content = activity != null ? activity.findViewById(ID_CONTENT) : null;
            if (coord != null) applyInnerVideoHeight(coord, sVideoH);
            if (content != null && content.getParent() instanceof View) {
                int ph = ((View) content.getParent()).getHeight();
                if (ph <= 0) {
                    ph = content.getHeight() + sVideoH;
                }
                Object olp = content.getLayoutParams();
                if (isConstraintLp(olp) && ph > 0) {
                    ViewGroup.LayoutParams vglp = (ViewGroup.LayoutParams) olp;
                    vglp.width = 0;
                    vglp.height = ph;
                    setIntField(olp, "leftToLeft", PARENT);
                    setIntField(olp, "leftToRight", UNSET);
                    setIntField(olp, "rightToRight", PARENT);
                    setIntField(olp, "rightToLeft", UNSET);
                    setIntField(olp, "topToTop", UNSET);
                    setIntField(olp, "topToBottom", ID_COORD);
                    setIntField(olp, "bottomToBottom", UNSET);
                    setIntField(olp, "bottomToTop", UNSET);
                    resolveLp(content, olp);
                    content.setLayoutParams(vglp);
                }
                if (content.getTranslationY() != 0f) {
                    content.setTranslationY(0f);
                }
                if (content.getVisibility() != View.VISIBLE) {
                    content.setVisibility(View.VISIBLE);
                }
            }
        } catch (Throwable ignored) {
        }
    }

    public static void endHeightDrag() {
        sHeightDragging = false;
        try {
            Activity a = sActivity != null ? sActivity.get() : null;
            if (a != null && !a.isFinishing() && isActivityPortraitLocal(a) && !isFullscreenMode(a)) {
                View coord = a.findViewById(ID_COORD);
                View content = a.findViewById(ID_CONTENT);
                if (coord != null && content != null) {
                    if (content.getTranslationY() != 0f) {
                        content.setTranslationY(0f);
                    }
                    applyPortraitLp(coord, content);
                }
            }
        } catch (Throwable ignored) {
        }
    }

    public static boolean isHeightDragging() {
        return sHeightDragging;
    }

    public static void setPortraitVideoHeight(Activity activity, int newH) {
        if (activity == null || newH <= 0) return;
        try {
            sCustomVideoH = newH;
            sVideoH = newH;
            View coord = activity.findViewById(ID_COORD);
            if (coord == null) return;
            ViewGroup.LayoutParams lp = coord.getLayoutParams();
            if (lp != null && lp.height != newH) {
                lp.height = newH;
                coord.setLayoutParams(lp);
            }
        } catch (Throwable ignored) {
        }
    }

    /** Inner video containers match coordinator size; only writes LP when out of sync. */
    private static void applyInnerVideoHeight(View coord, int newH) {
        int[] ids = new int[] { 0x7f093e42, 0x7f093e4b, 0x7f093e43 };
        for (int id : ids) {
            View v = coord.findViewById(id);
            if (v == null) continue;
            ViewGroup.LayoutParams lp = v.getLayoutParams();
            if (lp != null && (lp.height != ViewGroup.LayoutParams.MATCH_PARENT || lp.width != ViewGroup.LayoutParams.MATCH_PARENT)) {
                lp.height = ViewGroup.LayoutParams.MATCH_PARENT;
                lp.width = ViewGroup.LayoutParams.MATCH_PARENT;
                v.setLayoutParams(lp);
            }
        }
        View va = coord.findViewById(0x7f093e42);
        if (va != null) {
            resetAspectNaN(va);
        }
    }
    // --- hdUi20FullscreenLp ---
    private static long sLastFsLpApply;
    private static long sLastVertCheck;
    private static boolean sLastKnownVertical;

    private static boolean isActivityPortraitLocal(Activity activity) {
        try {
            Configuration cfg = activity.getResources().getConfiguration();
            return cfg != null && cfg.orientation == Configuration.ORIENTATION_PORTRAIT;
        } catch (Throwable ignored) {
            return true;
        }
    }

    private static void applyFullscreenLp(Activity activity, View coord, View content) {
        long now = SystemClock.uptimeMillis();
        if (now - sLastFsLpApply < 120L) {
            return;
        }
        sLastFsLpApply = now;
        try {
            Object clp = coord.getLayoutParams();
            if (isConstraintLp(clp)) {
                ViewGroup.LayoutParams vglp = (ViewGroup.LayoutParams) clp;
                boolean dirty = vglp.height != 0 || vglp.width != 0
                        || getIntField(clp, "bottomToBottom") != PARENT
                        || getIntField(clp, "topToTop") != PARENT
                        || getIntField(clp, "rightToRight") != PARENT
                        || getIntField(clp, "leftToLeft") != PARENT
                        || getIntField(clp, "rightToLeft") != UNSET
                        || getIntField(clp, "topToBottom") != UNSET;
                if (dirty) {
                    vglp.width = 0;
                    vglp.height = 0;
                    setIntField(clp, "leftToLeft", PARENT);
                    setIntField(clp, "leftToRight", UNSET);
                    setIntField(clp, "rightToRight", PARENT);
                    setIntField(clp, "rightToLeft", UNSET);
                    setIntField(clp, "topToTop", PARENT);
                    setIntField(clp, "topToBottom", UNSET);
                    setIntField(clp, "bottomToBottom", PARENT);
                    setIntField(clp, "bottomToTop", UNSET);
                    resolveLp(coord, clp);
                    coord.setLayoutParams(vglp);
                }
            }
            if (coord.getVisibility() != View.VISIBLE) {
                coord.setVisibility(View.VISIBLE);
            }
            int[] ids = new int[] { 0x7f093e42, 0x7f093e4b, 0x7f093e43 };
            for (int id : ids) {
                View v = coord.findViewById(id);
                if (v == null) continue;
                ViewGroup.LayoutParams lp = v.getLayoutParams();
                if (lp != null && (lp.height != ViewGroup.LayoutParams.MATCH_PARENT || lp.width != ViewGroup.LayoutParams.MATCH_PARENT)) {
                    lp.width = ViewGroup.LayoutParams.MATCH_PARENT;
                    lp.height = ViewGroup.LayoutParams.MATCH_PARENT;
                    v.setLayoutParams(lp);
                }
                resetAspectNaN(v);
            }
            sLastInnerH = -1;
        } catch (Throwable ignored) {
        }
    }

    private static void resetAspectNaN(View v) {
        try {
            Method m = v.getClass().getMethod("getAspectRatio");
            Object cur = m.invoke(v);
            if (cur instanceof Float && !Float.isNaN(((Float) cur).floatValue())) {
                Method s = v.getClass().getMethod("setAspectRatio", float.class);
                s.invoke(v, Float.valueOf(Float.NaN));
            }
        } catch (Throwable ignored) {
            try {
                Method s = v.getClass().getMethod("setAspectRatio", float.class);
                s.invoke(v, Float.valueOf(Float.NaN));
            } catch (Throwable ignored2) {
            }
        }
    }

    private static void maintainNonFullscreenHeight(Activity activity, View coord) {
        try {
            if (sCustomVideoH > 0) {
                long now = SystemClock.uptimeMillis();
                if (now - sLastVertCheck > 400L) {
                    sLastVertCheck = now;
                    sLastKnownVertical = isVerticalVideoInActivity(activity);
                }
                if (!sLastKnownVertical && sCustomVideoH != 0) {
                    sCustomVideoH = 0;
                    sVideoH = defaultPortraitVideoH(activity);
                    sLastInnerH = -1;
                }
            }
        } catch (Throwable ignored) {
        }
    }
    private static void applyPortraitLp(View coord, View content) {
        boolean cChanged = false;
        Object clp = coord.getLayoutParams();
        if (isConstraintLp(clp)) {
            ViewGroup.LayoutParams vglp = (ViewGroup.LayoutParams) clp;
            if (vglp.width != 0 || vglp.height != sVideoH
                    || getIntField(clp, "leftToLeft") != PARENT || getIntField(clp, "rightToRight") != PARENT
                    || getIntField(clp, "topToTop") != PARENT || getIntField(clp, "bottomToBottom") != UNSET
                    || getIntField(clp, "rightToLeft") != UNSET || getIntField(clp, "topToBottom") != UNSET) {
                vglp.width = 0;
                vglp.height = sVideoH;
                setIntField(clp, "leftToLeft", PARENT);
                setIntField(clp, "leftToRight", UNSET);
                setIntField(clp, "rightToRight", PARENT);
                setIntField(clp, "rightToLeft", UNSET);
                setIntField(clp, "topToTop", PARENT);
                setIntField(clp, "topToBottom", UNSET);
                setIntField(clp, "bottomToBottom", UNSET);
                setIntField(clp, "bottomToTop", UNSET);
                setFloatField(clp, "horizontalWeight", 0f);
                setFloatField(clp, "verticalWeight", 0f);
                setFloatField(clp, "horizontalBias", 0.5f);
                resolveLp(coord, clp);
                cChanged = true;
            }
            if (cChanged) {
                coord.setLayoutParams(vglp);
            }
        }
        boolean tChanged = false;
        Object lp = content.getLayoutParams();
        if (isConstraintLp(lp)) {
            ViewGroup.LayoutParams vglp = (ViewGroup.LayoutParams) lp;
            if (vglp.width != 0 || vglp.height != 0
                    || getIntField(lp, "topToBottom") != ID_COORD || getIntField(lp, "bottomToBottom") != PARENT
                    || getIntField(lp, "leftToLeft") != PARENT || getIntField(lp, "rightToRight") != PARENT
                    || getIntField(lp, "topToTop") != UNSET || getIntField(lp, "rightToLeft") != UNSET) {
                vglp.width = 0;
                vglp.height = 0;
                setIntField(lp, "leftToLeft", PARENT);
                setIntField(lp, "leftToRight", UNSET);
                setIntField(lp, "rightToRight", PARENT);
                setIntField(lp, "rightToLeft", UNSET);
                setIntField(lp, "topToTop", UNSET);
                setIntField(lp, "topToBottom", ID_COORD);
                setIntField(lp, "bottomToBottom", PARENT);
                setIntField(lp, "bottomToTop", UNSET);
                setFloatField(lp, "horizontalWeight", 0f);
                setFloatField(lp, "verticalWeight", 0f);
                setFloatField(lp, "horizontalBias", 0.5f);
                resolveLp(content, lp);
                tChanged = true;
            }
            if (tChanged) {
                content.setLayoutParams(vglp);
            }
        }
        if (content.getTranslationX() != 0f) {
            content.setTranslationX(0f);
        }
        if (content.getVisibility() != View.VISIBLE) {
            content.setVisibility(View.VISIBLE);
        }
    }

    private static boolean lpIsPortrait(View coord, View content) {
        Object clp = coord.getLayoutParams();
        if (!isConstraintLp(clp)) {
            return true;
        }
        ViewGroup.LayoutParams cv = (ViewGroup.LayoutParams) clp;
        if (cv.width != 0 || cv.height != sVideoH) {
            return false;
        }
        if (getIntField(clp, "rightToLeft") != UNSET
                || getIntField(clp, "rightToRight") != PARENT
                || getIntField(clp, "topToTop") != PARENT
                || getIntField(clp, "bottomToBottom") != UNSET) {
            return false;
        }
        Object lp = content.getLayoutParams();
        if (!isConstraintLp(lp)) {
            return true;
        }
        ViewGroup.LayoutParams cv2 = (ViewGroup.LayoutParams) lp;
        if (cv2.width != 0 || cv2.height != 0) {
            return false;
        }
        if (getIntField(lp, "topToBottom") != ID_COORD
                || getIntField(lp, "bottomToBottom") != PARENT
                || getIntField(lp, "leftToLeft") != PARENT
                || getIntField(lp, "rightToRight") != PARENT) {
            return false;
        }
        if (content.getTranslationX() != 0f || content.getVisibility() != View.VISIBLE) {
            return false;
        }
        return true;
    }

    private static void attachGuard(final View coord, final View content) {
        if (sListener != null) {
            return;
        }
        final WeakReference<Activity> ref = sActivity;
        sListener = new ViewTreeObserver.OnGlobalLayoutListener() {
            @Override
            public void onGlobalLayout() {
                if (!sEntered || sCoordRef == null || sContentRef == null) {
                    return;
                }
                Activity a = ref != null ? ref.get() : null;
                if (a == null || a.isFinishing()) {
                    return;
                }
                if (HDStoryModeHelper.isStoryActivity(a)) { // hdUi38StoryMode
                    return;
                }
                if (isFullscreenMode(a)) {
                    applyFullscreenLp(a, sCoordRef, sContentRef);
                    return;
                }
                if (sHeightDragging || HDVideoHeightDragHelper.isDragging()) {
                    return;
                }
                maintainNonFullscreenHeight(a, sCoordRef);
                syncPages();
                hideById(a, ID_UNDER);
                if (lpIsPortrait(sCoordRef, sContentRef)) {
                    return;
                }
                long now = SystemClock.uptimeMillis();
                if (now - sLastGuard < 150L) {
                    return;
                }
                sLastGuard = now;
                applyPortraitLp(sCoordRef, sContentRef);
            }
        };
        content.getViewTreeObserver().addOnGlobalLayoutListener(sListener);
    }

    private static void detachGuard(View content) {
        if (sListener == null || content == null) {
            sListener = null;
            return;
        }
        try {
            ViewTreeObserver vto = content.getViewTreeObserver();
            if (vto != null && vto.isAlive()) {
                vto.removeOnGlobalLayoutListener(sListener);
            }
        } catch (Throwable ignored) {
        }
        sListener = null;
    }

    private static void exit(Activity activity, View coord, View content) {
        stopSyncLoop();
        if (sHintRunnable != null) {
            sHandler.removeCallbacks(sHintRunnable);
            sHintRunnable = null;
        }
        // Restore the landscape visibility hints: only the intro page (page 0) is the primary one.
        for (int i = 0; i < sPages.size(); i++) {
            PageRec r = sPages.get(i);
            if (r.comment) {
                try {
                    Object frag = findFragmentByView(activity, r.view);
                    if (frag != null) {
                        invokeSetUserVisibleHint(frag, false);
                        setChildFragmentsVisible(frag, false);
                    }
                } catch (Throwable ignored) {
                }
            }
        }
        detachGuard(content);
        View pager = sPagerRef != null ? sPagerRef : activity.findViewById(ID_PAGER);
        if (pager instanceof ViewGroup) {
            ViewGroup pagerGroup = (ViewGroup) pager;
            for (int i = 0; i < sPages.size(); i++) {
                PageRec r = sPages.get(i);
                View v = r.view;
                if (v.getParent() instanceof ViewGroup) {
                    ((ViewGroup) v.getParent()).removeView(v);
                }
                int idx = r.index;
                int count = pagerGroup.getChildCount();
                if (idx > count) {
                    idx = count;
                }
                if (idx < 0) {
                    idx = 0;
                }
                try {
                    if (r.lp != null) {
                        pagerGroup.addView(v, idx, r.lp);
                    } else {
                        pagerGroup.addView(v, idx);
                    }
                } catch (Throwable t) {
                    pagerGroup.addView(v);
                }
            }
            pager.setVisibility(sPagerWasVisible ? View.VISIBLE : View.GONE);
            pager.requestLayout();
        }
        sPages.clear();
        if (sSlots != null && sSlots.getParent() instanceof ViewGroup) {
            ((ViewGroup) sSlots.getParent()).removeView(sSlots);
        }
        sSlots = null;
        sTopSlot = null;
        sBottomSlot = null;

        for (int i = 0; i < sHidden.size(); i++) {
            HiddenRec hr = sHidden.get(i);
            if (hr.view != null) {
                hr.view.setVisibility(hr.visibility);
            }
        }
        sHidden.clear();

        if (sCoordSnap != null) {
            restore(coord, sCoordSnap);
        }
        if (sContentSnap != null) {
            restore(content, sContentSnap);
        }
        // Always come back to the canonical expanded landscape layout (video left + intro panel
        // docked at the right edge), even if the snapshot was taken in a collapsed/dirty state.
        abortPanelAnim();
        applyExpandedLandscapeLp(coord, content);
        coord.requestLayout();
        content.requestLayout();

        sEntered = false;
        sCoordRef = null;
        sContentRef = null;
        sPagerRef = null;
    }

    // ------------------------------------------------------------------ snapshot helpers

    private static void abortPanelAnim() {
        try {
            HDPanelAnimator.abort();
        } catch (Throwable ignored) {
        }
    }

    /**
     * Canonical expanded landscape layout: coordinator_layout is the left chain part (weight 5,
     * rightToLeftOf content_container) and content_container is the visible 375dp intro panel
     * docked at the right edge with no translation. Called before snapshotting on portrait entry
     * and after restoring on exit, so a collapsed or mid-animation drawer can never leak into the
     * landscape page (which left the intro panel half off-screen).
     */
    private static void applyExpandedLandscapeLp(View coord, View content) {
        Object clp = coord.getLayoutParams();
        if (isConstraintLp(clp)) {
            ViewGroup.LayoutParams vglp = (ViewGroup.LayoutParams) clp;
            vglp.width = 0;
            setIntField(clp, "leftToLeft", PARENT);
            setIntField(clp, "leftToRight", UNSET);
            setIntField(clp, "rightToRight", PARENT);
            setIntField(clp, "rightToLeft", ID_CONTENT);
            setFloatField(clp, "horizontalWeight", 5.0f);
            setFloatField(clp, "horizontalBias", 0.5f);
            resolveLp(coord, clp);
            coord.setLayoutParams(vglp);
        }
        Object lp = content.getLayoutParams();
        if (isConstraintLp(lp)) {
            setIntField(lp, "leftToLeft", UNSET);
            setIntField(lp, "leftToRight", ID_COORD);
            setIntField(lp, "rightToRight", PARENT);
            setIntField(lp, "rightToLeft", UNSET);
            setFloatField(lp, "horizontalBias", 0.5f);
            resolveLp(content, lp);
            content.setLayoutParams((ViewGroup.LayoutParams) lp);
        }
        if (content.getTranslationX() != 0f) {
            content.setTranslationX(0f);
        }
        if (content.getVisibility() != View.VISIBLE) {
            content.setVisibility(View.VISIBLE);
        }
    }

    private static SnapLp snapshot(View view) {
        toConstraintLp(view);
        SnapLp s = new SnapLp();
        Object lp = view.getLayoutParams();
        if (lp == null) {
            return s;
        }
        ViewGroup.LayoutParams vglp = (ViewGroup.LayoutParams) lp;
        s.width = vglp.width;
        s.height = vglp.height;
        s.leftToLeft = getIntField(lp, "leftToLeft");
        s.leftToRight = getIntField(lp, "leftToRight");
        s.leftToTop = getIntField(lp, "leftToTop");
        s.leftToBottom = getIntField(lp, "leftToBottom");
        s.rightToRight = getIntField(lp, "rightToRight");
        s.rightToLeft = getIntField(lp, "rightToLeft");
        s.rightToTop = getIntField(lp, "rightToTop");
        s.rightToBottom = getIntField(lp, "rightToBottom");
        s.topToTop = getIntField(lp, "topToTop");
        s.topToBottom = getIntField(lp, "topToBottom");
        s.topToLeft = getIntField(lp, "topToLeft");
        s.topToRight = getIntField(lp, "topToRight");
        s.bottomToBottom = getIntField(lp, "bottomToBottom");
        s.bottomToTop = getIntField(lp, "bottomToTop");
        s.bottomToLeft = getIntField(lp, "bottomToLeft");
        s.bottomToRight = getIntField(lp, "bottomToRight");
        s.horizontalWeight = getFloatField(lp, "horizontalWeight");
        s.verticalWeight = getFloatField(lp, "verticalWeight");
        s.horizontalBias = getFloatField(lp, "horizontalBias");
        s.verticalBias = getFloatField(lp, "verticalBias");
        return s;
    }

    /** Coordinator must be a ConstraintLayout child; if the flutter/other LP type is present bail out safely. */
    private static boolean toConstraintLp(View view) {
        Object lp = view.getLayoutParams();
        return isConstraintLp(lp);
    }

    private static void restore(View view, SnapLp s) {
        Object lp = view.getLayoutParams();
        if (lp == null || !isConstraintLp(lp)) {
            return;
        }
        ViewGroup.LayoutParams vglp = (ViewGroup.LayoutParams) lp;
        vglp.width = s.width;
        vglp.height = s.height;
        setIntField(lp, "leftToLeft", s.leftToLeft);
        setIntField(lp, "leftToRight", s.leftToRight);
        setIntField(lp, "leftToTop", s.leftToTop);
        setIntField(lp, "leftToBottom", s.leftToBottom);
        setIntField(lp, "rightToRight", s.rightToRight);
        setIntField(lp, "rightToLeft", s.rightToLeft);
        setIntField(lp, "rightToTop", s.rightToTop);
        setIntField(lp, "rightToBottom", s.rightToBottom);
        setIntField(lp, "topToTop", s.topToTop);
        setIntField(lp, "topToBottom", s.topToBottom);
        setIntField(lp, "topToLeft", s.topToLeft);
        setIntField(lp, "topToRight", s.topToRight);
        setIntField(lp, "bottomToBottom", s.bottomToBottom);
        setIntField(lp, "bottomToTop", s.bottomToTop);
        setIntField(lp, "bottomToLeft", s.bottomToLeft);
        setIntField(lp, "bottomToRight", s.bottomToRight);
        setFloatField(lp, "horizontalWeight", s.horizontalWeight);
        setFloatField(lp, "verticalWeight", s.verticalWeight);
        setFloatField(lp, "horizontalBias", s.horizontalBias);
        setFloatField(lp, "verticalBias", s.verticalBias);
        resolveLp(view, lp);
        view.setLayoutParams(vglp);
    }

    private static boolean isConstraintLp(Object lp) {
        return lp != null && CLS_LP.equals(lp.getClass().getName());
    }

    // hdUi21SmoothHeight: cached LayoutParams fields (avoids Class.getField linear scan per call)
    private static final java.util.Map<String, Field> sLpFields = new java.util.HashMap<String, Field>();
    private static final java.util.Set<String> sLpFieldsMiss = new java.util.HashSet<String>();

    private static synchronized Field cachedLpField(Class<?> cls, String name) {
        String key = cls.getName() + "#" + name;
        if (sLpFieldsMiss.contains(key)) return null;
        Field f = sLpFields.get(key);
        if (f != null) return f;
        try {
            f = cls.getField(name);
            f.setAccessible(true);
            sLpFields.put(key, f);
            return f;
        } catch (Throwable t) {
            sLpFieldsMiss.add(key);
            return null;
        }
    }

    private static int getIntField(Object target, String name) {
        try {
            Field f = cachedLpField(target.getClass(), name);
            return f != null ? f.getInt(target) : UNSET;
        } catch (Throwable t) {
            return UNSET;
        }
    }

    private static float getFloatField(Object target, String name) {
        try {
            Field f = cachedLpField(target.getClass(), name);
            return f != null ? f.getFloat(target) : 0f;
        } catch (Throwable t) {
            return 0f;
        }
    }

    private static void setIntField(Object target, String name, int value) {
        try {
            Field f = cachedLpField(target.getClass(), name);
            if (f != null) f.setInt(target, value);
        } catch (Throwable ignored) {
        }
    }

    private static void setFloatField(Object target, String name, float value) {
        try {
            Field f = cachedLpField(target.getClass(), name);
            if (f != null) f.setFloat(target, value);
        } catch (Throwable ignored) {
        }
    }

    private static void resolveLp(View view, Object lp) {
        try {
            Method m = lp.getClass().getMethod("resolveLayoutDirection", int.class);
            int dir = view != null ? view.getLayoutDirection() : 0;
            m.invoke(lp, Integer.valueOf(dir));
        } catch (Throwable ignored) {
        }
    }

    // ------------------------------------------------------------------ hdUi38StoryMode bridges

    /** Story mode: hide the intro/comment panel and let the player fill the portrait screen. */
    public static void hdStoryApplyLayout(Activity activity, View coord, View content) {
        try {
            if (activity == null || coord == null) {
                return;
            }
            if (content != null && content.getVisibility() != View.GONE) {
                content.setVisibility(View.GONE);
            }
            sLastFsLpApply = 0L; // force applyFullscreenLp past its 120ms throttle (called by 350ms ticker)
            applyFullscreenLp(activity, coord, content);
        } catch (Throwable ignored) {
        }
    }

    /** Leave story mode and restore the normal portrait split layout. */
    public static void hdStoryRestorePortrait(Activity activity) {
        try {
            sLastInnerH = -1;
            sLastFsLpApply = 0L;
            apply(activity, true);
        } catch (Throwable ignored) {
        }
    }

    /** ConstraintLayout fill LayoutParams for story overlay / entry pill wrappers. */
    public static ViewGroup.LayoutParams hdStoryFillLp() {
        try {
            Class<?> lpCls = Class.forName(CLS_LP);
            Constructor<?> ctor = lpCls.getConstructor(int.class, int.class);
            Object lp = ctor.newInstance(Integer.valueOf(ViewGroup.LayoutParams.MATCH_PARENT), Integer.valueOf(ViewGroup.LayoutParams.MATCH_PARENT));
            return (ViewGroup.LayoutParams) lp;
        } catch (Throwable ignored) {
        }
        return new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
    }
}
