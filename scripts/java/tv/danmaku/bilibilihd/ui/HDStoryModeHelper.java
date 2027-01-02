package tv.danmaku.bilibilihd.ui;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.text.TextUtils;
import android.util.Log;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewTreeObserver;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.lang.ref.WeakReference;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.WeakHashMap;

/**
 * hdUi38StoryMode: vertical "story" mode for the HD video detail page on phones.
 *
 * The HD package ships the native story entry widget / StoryEntranceService but not the
 * destination page (bilibili://story/<avid> -> "Invalid target"), so tapping the entry does
 * nothing. This helper implements the missing mode on top of the existing
 * HDUnitedBizDetailsActivity / Theseus player:
 *
 *   - a small "竖屏模式" pill is attached to the player page in portrait;
 *   - entering the mode hides the intro/comment panel and expands the player to the full
 *     portrait screen (the native player keeps decoding / controls / danmaku intact);
 *   - vertical swipe up opens the next recommended video as a new detail page stacked on top
 *     (slide animation), swipe down finishes the current one (or exits the mode on the first);
 *   - the recommendation queue comes from the public related API and persists through a
 *     session-level seen set;
 *   - back (key / gesture) exits the whole story session back to the entry video's normal page.
 *
 * All app-internal access is reflective (helper dex is compiled against android.jar only).
 */
public final class HDStoryModeHelper {

    private static final String TAG = "ui38story";
    private static final int ID_COORD = 0x7f090978;
    private static final int ID_CONTENT = 0x7f090931;
    private static final int ID_APPBAR = 0x7f0901d9;
    private static final long PENDING_ADOPT_MS = 5000L;

    private static final class Item {
        String bvid;
        long aid;
        long cid;
        String title;
        String owner;
        long view;

        String key() {
            if (!TextUtils.isEmpty(bvid)) {
                return bvid;
            }
            return "av" + aid;
        }
    }

    private static final class State {
        final WeakReference<Activity> actRef;
        View overlay;
        TextView titleView;
        TextView ownerView;
        TextView hintView;
        View loadingView;
        TextView loadingText;
        String bvid;
        long aid;
        long cid;
        String title;
        String owner;
        long view;
        List<Item> related;
        int relatedCursor;
        boolean fetching;
        boolean pendingSwipeUp;
        boolean loadingShown;
        int savedSysUi;
        boolean sysUiHidden;
        int savedOrientation;
        boolean orientationLocked;
        ViewTreeObserver.OnGlobalLayoutListener guard;

        State(Activity a) {
            actRef = new WeakReference<Activity>(a);
        }
    }

    private static final WeakHashMap<Activity, State> sStates = new WeakHashMap<Activity, State>();
    private static final WeakHashMap<Activity, View> sEntries = new WeakHashMap<Activity, View>();
    private static final ArrayList<WeakReference<Activity>> sStack = new ArrayList<WeakReference<Activity>>();
    private static final Set<String> sSeen = new HashSet<String>();
    private static final Handler MAIN = new Handler(Looper.getMainLooper());

    private static boolean sPendingAdopt;
    private static WeakReference<Activity> sPendingFrom;
    private static long sPendingAdoptAt;

    // gesture state
    private static final ArrayList<MotionEvent> sHeld = new ArrayList<MotionEvent>();
    private static boolean sTracking;
    private static boolean sTriggered;
    private static boolean sDirectReplay;
    private static float sDownX;
    private static float sDownY;
    private static float sSlop;
    private static Activity sTrackedActivity;
    private static final Runnable sFlushRunnable = new Runnable() {
        @Override
        public void run() {
            try {
                flushHeldToApp();
            } catch (Throwable ignored) {
            }
        }
    };

    private static final Runnable sTicker = new Runnable() {
        @Override
        public void run() {
            try {
                if (sStates.isEmpty()) {
                    return;
                }
                ArrayList<Activity> acts = new ArrayList<Activity>(sStates.keySet());
                for (int i = 0; i < acts.size(); i++) {
                    Activity a = acts.get(i);
                    State st = sStates.get(a);
                    if (a == null || st == null) {
                        continue;
                    }
                    if (a.isFinishing() || a.isDestroyed()) {
                        sStates.remove(a);
                        continue;
                    }
                    if (!HDResponsiveUi.isActivityConfigPortrait(a)) {
                        continue;
                    }
                    applyStoryLayout(a, st);
                }
            } catch (Throwable ignored) {
            }
            if (!sStates.isEmpty()) {
                MAIN.postDelayed(this, 350L);
            }
        }
    };

    private HDStoryModeHelper() {
    }

    // ------------------------------------------------------------------ control-bar story icon

    /**
     * Called from HDPlayerPortraitHelper.apply() for the normal (non-story) portrait page.
     * Shows the story icon added to the native half-screen player control bar
     * (theseus_hd_controller_half_screen.xml) and hides it everywhere else.
     */
    public static void syncEntry(Activity activity, View coord) {
        try {
            if (activity == null || coord == null) {
                return;
            }
            if (sStates.containsKey(activity)) {
                setEntryVisible(activity, false);
                return;
            }
            final Activity act = activity;
            View entry = findEntryView(activity);
            if (entry == null) {
                // The player controller layout may be inflated slightly later than our apply().
                MAIN.postDelayed(new Runnable() {
                    @Override
                    public void run() {
                        try {
                            if (act != null && !act.isFinishing() && !sStates.containsKey(act)) {
                                View v = findEntryView(act);
                                if (v != null && v.getVisibility() != View.VISIBLE) {
                                    v.setVisibility(View.VISIBLE);
                                }
                            }
                        } catch (Throwable ignored) {
                        }
                    }
                }, 400L);
                return;
            }
            if (entry.getVisibility() != View.VISIBLE) {
                entry.setVisibility(View.VISIBLE);
            }
        } catch (Throwable t) {
            Log.w(TAG, "syncEntry failed: " + t);
        }
    }

    public static void setEntryVisible(Activity activity, boolean visible) {
        try {
            View v = findEntryView(activity);
            if (v != null) {
                int want = visible ? View.VISIBLE : View.GONE;
                if (v.getVisibility() != want) {
                    v.setVisibility(want);
                }
            }
        } catch (Throwable ignored) {
        }
    }

    /** Called by HDStoryEntryView when the control-bar story icon is tapped. */
    public static void onEntryClicked(Context ctx) {
        try {
            Activity a = findActivity(ctx);
            if (a != null) {
                enterStoryMode(a);
            }
        } catch (Throwable ignored) {
        }
    }

    /** Whether the control-bar story icon should be shown for the context's activity. */
    static boolean isEntryEligible(Context ctx) {
        try {
            Activity a = findActivity(ctx);
            if (a == null || a.isFinishing()) {
                return false;
            }
            if (!a.getClass().getName().endsWith("HDUnitedBizDetailsActivity")) {
                return false;
            }
            if (sStates.containsKey(a)) {
                return false;
            }
            if (!hasStorySource(a)) {
                return false;
            }
            return HDResponsiveUi.isActivityConfigPortrait(a);
        } catch (Throwable t) {
            return false;
        }
    }

    private static View findEntryView(Activity activity) {
        if (activity == null) {
            return null;
        }
        View cached = sEntries.get(activity);
        if (cached != null && cached.getParent() != null) {
            return cached;
        }
        try {
            View decor = activity.getWindow() != null ? activity.getWindow().getDecorView() : null;
            View found = searchEntryView(decor);
            if (found != null) {
                sEntries.put(activity, found);
            }
            return found;
        } catch (Throwable ignored) {
            return null;
        }
    }

    private static View searchEntryView(View v) {
        if (v == null) {
            return null;
        }
        if (v instanceof HDStoryEntryView) {
            return v;
        }
        if (v instanceof ViewGroup) {
            ViewGroup g = (ViewGroup) v;
            for (int i = 0; i < g.getChildCount(); i++) {
                View r = searchEntryView(g.getChildAt(i));
                if (r != null) {
                    return r;
                }
            }
        }
        return null;
    }

    // ------------------------------------------------------------------ story session

    public static boolean isStoryActivity(Activity activity) {
        return activity != null && sStates.containsKey(activity);
    }

    private static void enterStoryMode(Activity activity) {
        if (activity == null || activity.isFinishing() || sStates.containsKey(activity)) {
            return;
        }
        sStack.clear();
        sSeen.clear();
        sPendingAdopt = false;
        sPendingFrom = null;
        State st = new State(activity);
        sStates.put(activity, st);
        sStack.add(new WeakReference<Activity>(activity));
        parseCurrent(activity, st);
        if (!TextUtils.isEmpty(keyOf(st))) {
            sSeen.add(keyOf(st));
        }
        Log.i(TAG, "enter story mode: bvid=" + st.bvid + " aid=" + st.aid);
        View coord = activity.findViewById(ID_COORD);
        if (coord == null) {
            sStates.remove(activity);
            sStack.clear();
            return;
        }
        ensureOverlay(activity, st, coord);
        applyStoryLayout(activity, st);
        hideSystemUi(activity, st);
        setEntryVisible(activity, false);
        startTicker();
        startFetch(activity, st);
    }

    /** Called from HDPlayerPortraitHelper.apply(portrait=true) before the normal split layout. */
    public static boolean onApplyStory(Activity activity, View coord, View content) {
        if (activity == null || coord == null || content == null) {
            return false;
        }
        try {
            State st = sStates.get(activity);
            if (st == null && sPendingAdopt && sPendingFrom != null && sPendingFrom.get() != activity
                    && System.currentTimeMillis() - sPendingAdoptAt < PENDING_ADOPT_MS) {
                sPendingAdopt = false;
                sPendingFrom = null;
                if (indexOf(activity) < 0) {
                    st = new State(activity);
                    sStates.put(activity, st);
                    sStack.add(new WeakReference<Activity>(activity));
                    parseCurrent(activity, st);
                    if (!TextUtils.isEmpty(keyOf(st))) {
                        sSeen.add(keyOf(st));
                    }
                    Log.i(TAG, "adopt next story activity: bvid=" + st.bvid + " aid=" + st.aid + " stack=" + sStack.size());
                    ensureOverlay(activity, st, coord);
                    startFetch(activity, st);
                }
            }
            if (st == null) {
                return false;
            }
            ensureOverlay(activity, st, coord);
            applyStoryLayout(activity, st);
            hideSystemUi(activity, st);
            setEntryVisible(activity, false);
            startTicker();
            return true;
        } catch (Throwable t) {
            Log.w(TAG, "onApplyStory failed: " + t);
            return false;
        }
    }

    private static void applyStoryLayout(final Activity activity, State st) {
        try {
            View coord = activity.findViewById(ID_COORD);
            View content = activity.findViewById(ID_CONTENT);
            if (coord == null) {
                return;
            }
            lockStoryOrientation(activity, st);
            View appbar = coord.findViewById(ID_APPBAR);
            if (appbar != null && appbar.getVisibility() != View.GONE) {
                appbar.setVisibility(View.GONE);
            }
            // hdUi38StoryMode: tell the native screen-state repo we are in fullscreen so the player
            // recomputes its video viewport for the full portrait screen (otherwise it keeps the old
            // 16:9 half-screen viewport and letterboxes the video inside it).
            if (!com.bilibili.ship.theseus.hd.detail.HDPanelAnimator.isNativeFullscreen(activity)) {
                boolean ok = com.bilibili.ship.theseus.hd.detail.HDPanelAnimator.hdStorySetScreenState(activity, true);
                Log.i(TAG, "story layout: request native fullscreen ok=" + ok);
            }
            HDPlayerPortraitHelper.hdStoryApplyLayout(activity, coord, content);
            if (st.guard == null && coord instanceof ViewGroup) {
                st.guard = new ViewTreeObserver.OnGlobalLayoutListener() {
                    @Override
                    public void onGlobalLayout() {
                        try {
                            State cur = sStates.get(activity);
                            if (cur != null && !activity.isFinishing()) {
                                View c = activity.findViewById(ID_COORD);
                                View ct = activity.findViewById(ID_CONTENT);
                                if (c != null) {
                                    HDPlayerPortraitHelper.hdStoryApplyLayout(activity, c, ct);
                                }
                            }
                        } catch (Throwable ignored) {
                        }
                    }
                };
                try {
                    coord.getViewTreeObserver().addOnGlobalLayoutListener(st.guard);
                } catch (Throwable ignored) {
                }
            }
        } catch (Throwable t) {
            Log.w(TAG, "applyStoryLayout failed: " + t);
        }
    }

    private static void startTicker() {
        try {
            MAIN.removeCallbacks(sTicker);
            MAIN.postDelayed(sTicker, 350L);
        } catch (Throwable ignored) {
        }
    }

    private static void exitStoryMode(Activity activity) {
        if (activity == null) {
            return;
        }
        State st = sStates.remove(activity);
        if (st == null) {
            return;
        }
        Log.i(TAG, "exit story mode");
        removeOverlay(activity, st);
        restoreSystemUi(activity, st);
        restoreStoryOrientation(activity, st);
        try {
            com.bilibili.ship.theseus.hd.detail.HDPanelAnimator.hdStorySetScreenState(activity, false);
        } catch (Throwable ignored) {
        }
        View coord = activity.findViewById(ID_COORD);
        if (coord != null) {
            View appbar = coord.findViewById(ID_APPBAR);
            if (appbar != null && appbar.getVisibility() != View.VISIBLE) {
                appbar.setVisibility(View.VISIBLE);
            }
        }
        try {
            HDPlayerPortraitHelper.hdStoryRestorePortrait(activity);
        } catch (Throwable t) {
            Log.w(TAG, "restore portrait failed: " + t);
        }
    }

    private static void exitStorySession(Activity activity) {
        ArrayList<Activity> finishList = new ArrayList<Activity>();
        for (int i = sStack.size() - 1; i >= 1; i--) {
            Activity a = sStack.get(i).get();
            if (a != null && !a.isFinishing()) {
                finishList.add(a);
            }
        }
        Activity entry = sStack.isEmpty() ? null : sStack.get(0).get();
        sStack.clear();
        sPendingAdopt = false;
        sPendingFrom = null;
        for (int i = 0; i < finishList.size(); i++) {
            Activity a = finishList.get(i);
            State st = sStates.remove(a);
            if (st != null) {
                removeOverlay(a, st);
                restoreSystemUi(a, st);
                restoreStoryOrientation(a, st);
            }
            try {
                a.finish();
                a.overridePendingTransition(0, 0);
            } catch (Throwable ignored) {
            }
        }
        if (entry != null && !entry.isFinishing()) {
            exitStoryMode(entry);
        } else {
            exitStoryMode(activity);
        }
    }

    private static void removeOverlay(Activity activity, State st) {
        try {
            if (st.guard != null) {
                View coord = activity.findViewById(ID_COORD);
                if (coord != null) {
                    ViewTreeObserver vto = coord.getViewTreeObserver();
                    if (vto != null && vto.isAlive()) {
                        vto.removeOnGlobalLayoutListener(st.guard);
                    }
                }
                st.guard = null;
            }
        } catch (Throwable ignored) {
        }
        try {
            View ov = st.overlay;
            if (ov != null && ov.getParent() instanceof ViewGroup) {
                ((ViewGroup) ov.getParent()).removeView(ov);
            }
        } catch (Throwable ignored) {
        }
        st.overlay = null;
        st.titleView = null;
        st.ownerView = null;
        st.hintView = null;
        st.loadingView = null;
        st.loadingText = null;
    }

    // ------------------------------------------------------------------ back / swipe navigation

    /** Hooked at the top of HDUnitedBizDetailsActivity.onBackPressed(). */
    public static boolean onBackPressed(Activity activity) {
        try {
            if (!isStoryActivity(activity)) {
                return false;
            }
            Log.i(TAG, "back pressed in story mode -> exit session");
            exitStorySession(activity);
            return true;
        } catch (Throwable t) {
            Log.w(TAG, "onBackPressed failed: " + t);
            return false;
        }
    }

    private static void goPrevious(Activity activity) {
        int idx = indexOf(activity);
        if (idx <= 0) {
            // first video: leave story mode back to the normal portrait detail page
            exitStorySession(activity);
            return;
        }
        State st = sStates.remove(activity);
        if (st != null) {
            removeOverlay(activity, st);
            restoreSystemUi(activity, st);
            restoreStoryOrientation(activity, st);
        }
        sStack.remove(idx);
        Log.i(TAG, "swipe down -> previous (stack=" + sStack.size() + ")");
        try {
            activity.finish();
            int in = animId(activity, "hd_story_in_top");
            int out = animId(activity, "hd_story_out_bottom");
            if (in != 0 && out != 0) {
                activity.overridePendingTransition(in, out);
            }
        } catch (Throwable ignored) {
        }
    }

    private static void goNext(final Activity activity) {
        final State st = sStates.get(activity);
        if (st == null) {
            return;
        }
        Item next = pickNext(st);
        if (next != null) {
            openItem(activity, st, next);
            return;
        }
        if (st.related == null) {
            if (!st.fetching) {
                startFetch(activity, st);
            }
            st.pendingSwipeUp = true;
            showLoading(st, true);
            Log.i(TAG, "swipe up -> waiting for related list");
        } else {
            toast(activity, "没有更多推荐视频了");
        }
    }

    private static Item pickNext(State st) {
        if (st.related == null) {
            return null;
        }
        for (int i = st.relatedCursor; i < st.related.size(); i++) {
            Item it = st.related.get(i);
            if (it == null || TextUtils.isEmpty(it.bvid)) {
                continue;
            }
            String k = it.key();
            if (sSeen.contains(k)) {
                continue;
            }
            st.relatedCursor = i + 1;
            return it;
        }
        return null;
    }

    private static void openItem(final Activity activity, State st, Item item) {
        if (item == null || TextUtils.isEmpty(item.bvid)) {
            return;
        }
        sSeen.add(item.key());
        sPendingAdopt = true;
        sPendingFrom = new WeakReference<Activity>(activity);
        sPendingAdoptAt = System.currentTimeMillis();
        Log.i(TAG, "open next: " + item.bvid + " title=" + item.title);
        try {
            Intent intent = new Intent(Intent.ACTION_VIEW, Uri.parse("bilibili://video/" + item.bvid));
            activity.startActivity(intent);
            int in = animId(activity, "hd_story_in_bottom");
            int out = animId(activity, "hd_story_out_top");
            if (in != 0 && out != 0) {
                activity.overridePendingTransition(in, out);
            }
        } catch (Throwable t) {
            sPendingAdopt = false;
            sPendingFrom = null;
            Log.w(TAG, "open next failed: " + t);
            toast(activity, "打开下一个视频失败");
        }
    }

    // ------------------------------------------------------------------ gesture handling

    /** Hooked at the top of HDUnitedBizDetailsActivity.dispatchTouchEvent(). */
    public static boolean onTouch(Activity activity, MotionEvent ev) {
        try {
            return handleTouch(activity, ev);
        } catch (Throwable t) {
            return false;
        }
    }

    private static boolean handleTouch(Activity activity, MotionEvent ev) {
        if (sDirectReplay) {
            return false;
        }
        if (activity == null || ev == null || !isStoryActivity(activity)) {
            return false;
        }
        int action = ev.getActionMasked();
        if (action == MotionEvent.ACTION_DOWN) {
            cancelFlush();
            discardHeld();
            sTriggered = false;
            sTracking = true;
            sTrackedActivity = activity;
            sDownX = ev.getX();
            sDownY = ev.getY();
            float density = 1f;
            try {
                density = activity.getResources().getDisplayMetrics().density;
            } catch (Throwable ignored) {
            }
            sSlop = 46f * density;
            addHeld(ev);
            try {
                MAIN.postDelayed(sFlushRunnable, 140L);
            } catch (Throwable ignored) {
            }
            return true;
        }
        if (!sTracking) {
            return false;
        }
        if (sTriggered) {
            if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
                resetGesture();
            }
            return true;
        }
        if (action == MotionEvent.ACTION_MOVE) {
            if (ev.getPointerCount() > 1) {
                startReplay(ev);
                return true;
            }
            float dx = ev.getX() - sDownX;
            float dy = ev.getY() - sDownY;
            float adx = Math.abs(dx);
            float ady = Math.abs(dy);
            if (ady > sSlop && ady > adx * 1.2f) {
                sTriggered = true;
                cancelFlush();
                discardHeld();
                Activity act = sTrackedActivity != null ? sTrackedActivity : activity;
                if (dy < 0f) {
                    goNext(act);
                } else {
                    goPrevious(act);
                }
                return true;
            }
            if (adx > sSlop || (ady > sSlop && ady <= adx * 1.2f)) {
                // horizontal / diagonal gesture belongs to the player (seek etc.): replay
                startReplay(ev);
                return true;
            }
            addHeld(ev);
            return true;
        }
        if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
            if (sTracking && !sTriggered) {
                // plain tap: hand the held DOWN/MOVE/UP back to the app (controls toggle)
                sTracking = false;
                cancelFlush();
                startReplay(ev);
                return true;
            }
            resetGesture();
            return true;
        }
        return true;
    }

    private static void resetGesture() {
        sTracking = false;
        sTriggered = false;
        cancelFlush();
        discardHeld();
    }

    private static void addHeld(MotionEvent ev) {
        if (ev == null) {
            return;
        }
        try {
            MotionEvent copy = MotionEvent.obtain(ev);
            if (copy != null) {
                sHeld.add(copy);
            }
        } catch (Throwable ignored) {
        }
    }

    private static void discardHeld() {
        for (int i = sHeld.size() - 1; i >= 0; i--) {
            try {
                sHeld.remove(i).recycle();
            } catch (Throwable ignored) {
            }
        }
        sHeld.clear();
    }

    private static void cancelFlush() {
        try {
            MAIN.removeCallbacks(sFlushRunnable);
        } catch (Throwable ignored) {
        }
    }

    private static void startReplay(MotionEvent ev) {
        addHeld(ev);
        sTracking = false;
        cancelFlush();
        replayHeldNow();
    }

    private static void flushHeldToApp() {
        if (!sTracking || sTriggered) {
            return;
        }
        sTracking = false;
        cancelFlush();
        replayHeldNow();
    }

    private static void replayHeldNow() {
        Activity act = sTrackedActivity;
        ArrayList<MotionEvent> copy = new ArrayList<MotionEvent>(sHeld);
        sHeld.clear();
        if (act == null) {
            for (int i = 0; i < copy.size(); i++) {
                try {
                    copy.get(i).recycle();
                } catch (Throwable ignored) {
                }
            }
            return;
        }
        sDirectReplay = true;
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
            sDirectReplay = false;
        }
    }

    // ------------------------------------------------------------------ overlay UI

    private static void ensureOverlay(final Activity activity, final State st, View coord) {
        if (st.overlay != null || !(coord instanceof ViewGroup)) {
            return;
        }
        try {
            FrameLayout root = new FrameLayout(activity);
            root.setClickable(false);
            root.setFocusable(false);
            // Native HDPlayingAreaCompoundServiceImpl raises video_area elevation to 100f when the
            // screen state switches to fullscreen; keep the story overlay above it so it is not
            // drawn underneath the video surface hole-punch.
            root.setElevation(200f);

            TextView back = new TextView(activity);
            back.setText("←");
            back.setTextColor(Color.WHITE);
            back.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20f);
            back.setGravity(Gravity.CENTER);
            back.setIncludeFontPadding(false);
            back.setBackground(roundBg(0x73000000, 20f, activity));
            back.setClickable(true);
            back.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    exitStorySession(activity);
                }
            });
            FrameLayout.LayoutParams blp = new FrameLayout.LayoutParams(dp(activity, 40f), dp(activity, 40f),
                    Gravity.TOP | Gravity.START);
            blp.setMargins(dp(activity, 12f), dp(activity, 36f), 0, 0);
            root.addView(back, blp);

            TextView mode = new TextView(activity);
            mode.setText("竖屏模式");
            mode.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12f);
            mode.setTextColor(0xE6FFFFFF);
            mode.setGravity(Gravity.CENTER);
            mode.setIncludeFontPadding(false);
            mode.setPadding(dp(activity, 10f), dp(activity, 5f), dp(activity, 10f), dp(activity, 5f));
            mode.setBackground(roundBg(0x4D000000, 13f, activity));
            FrameLayout.LayoutParams mlp = new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT,
                    Gravity.TOP | Gravity.START);
            mlp.setMargins(dp(activity, 60f), dp(activity, 43f), 0, 0);
            root.addView(mode, mlp);

            LinearLayout info = new LinearLayout(activity);
            info.setOrientation(LinearLayout.VERTICAL);
            info.setClickable(false);
            info.setFocusable(false);
            info.setBackground(roundBg(0x4D000000, 10f, activity));
            info.setPadding(dp(activity, 10f), dp(activity, 9f), dp(activity, 10f), dp(activity, 9f));
            TextView title = new TextView(activity);
            title.setTextColor(Color.WHITE);
            title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16f);
            title.setTypeface(Typeface.DEFAULT_BOLD);
            title.setMaxLines(2);
            title.setEllipsize(TextUtils.TruncateAt.END);
            title.setLineSpacing(0f, 1.15f);
            title.setShadowLayer(4f, 0f, 1f, 0xB3000000);
            info.addView(title, new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
            TextView owner = new TextView(activity);
            owner.setTextColor(0xCCFFFFFF);
            owner.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12f);
            owner.setMaxLines(1);
            owner.setEllipsize(TextUtils.TruncateAt.END);
            owner.setShadowLayer(3f, 0f, 1f, 0x99000000);
            LinearLayout.LayoutParams olp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            olp.topMargin = dp(activity, 6f);
            info.addView(owner, olp);
            FrameLayout.LayoutParams ilp = new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT,
                    Gravity.BOTTOM | Gravity.START);
            ilp.setMargins(dp(activity, 16f), 0, dp(activity, 16f), dp(activity, 108f));
            root.addView(info, ilp);

            final TextView hint = new TextView(activity);
            hint.setText("上滑看下一个 · 下滑看上一个");
            hint.setTextColor(0xE6FFFFFF);
            hint.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12f);
            hint.setGravity(Gravity.CENTER);
            hint.setIncludeFontPadding(false);
            hint.setPadding(dp(activity, 13f), dp(activity, 6f), dp(activity, 13f), dp(activity, 6f));
            hint.setBackground(roundBg(0x66000000, 14f, activity));
            FrameLayout.LayoutParams hlp = new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT,
                    Gravity.TOP | Gravity.CENTER_HORIZONTAL);
            hlp.topMargin = dp(activity, 92f);
            root.addView(hint, hlp);

            FrameLayout loading = new FrameLayout(activity);
            loading.setClickable(true);
            loading.setVisibility(View.GONE);
            LinearLayout box = new LinearLayout(activity);
            box.setOrientation(LinearLayout.VERTICAL);
            box.setGravity(Gravity.CENTER);
            box.setBackground(roundBg(0x99000000, 12f, activity));
            box.setPadding(dp(activity, 22f), dp(activity, 18f), dp(activity, 22f), dp(activity, 18f));
            ProgressBar pb = new ProgressBar(activity);
            pb.setIndeterminate(true);
            LinearLayout.LayoutParams pblp = new LinearLayout.LayoutParams(dp(activity, 28f), dp(activity, 28f));
            box.addView(pb, pblp);
            TextView lt = new TextView(activity);
            lt.setText("加载中…");
            lt.setTextColor(0xE6FFFFFF);
            lt.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12f);
            lt.setGravity(Gravity.CENTER);
            LinearLayout.LayoutParams ltlp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            ltlp.topMargin = dp(activity, 8f);
            box.addView(lt, ltlp);
            loading.addView(box, new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER));
            root.addView(loading, new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

            ViewGroup.LayoutParams fill = HDPlayerPortraitHelper.hdStoryFillLp();
            if (fill == null) {
                fill = new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
            }
            ((ViewGroup) coord).addView(root, fill);
            st.overlay = root;
            st.titleView = title;
            st.ownerView = owner;
            st.hintView = hint;
            st.loadingView = loading;
            st.loadingText = lt;
            updateHead(st);
            MAIN.postDelayed(new Runnable() {
                @Override
                public void run() {
                    try {
                        if (st.hintView != null && st.hintView.getVisibility() == View.VISIBLE) {
                            st.hintView.setVisibility(View.GONE);
                        }
                    } catch (Throwable ignored) {
                    }
                }
            }, 5000L);
        } catch (Throwable t) {
            Log.w(TAG, "ensureOverlay failed: " + t);
        }
    }

    private static void updateHead(State st) {
        try {
            if (st.titleView != null) {
                st.titleView.setText(TextUtils.isEmpty(st.title) ? "" : st.title);
            }
            if (st.ownerView != null) {
                StringBuilder sb = new StringBuilder();
                if (!TextUtils.isEmpty(st.owner)) {
                    sb.append(st.owner);
                }
                if (st.view > 0) {
                    if (sb.length() > 0) {
                        sb.append(" · ");
                    }
                    sb.append(formatCount(st.view)).append("播放");
                }
                st.ownerView.setText(sb.toString());
            }
        } catch (Throwable ignored) {
        }
    }

    private static void showLoading(State st, boolean show) {
        try {
            if (st.loadingView == null) {
                return;
            }
            st.loadingShown = show;
            int want = show ? View.VISIBLE : View.GONE;
            if (st.loadingView.getVisibility() != want) {
                st.loadingView.setVisibility(want);
            }
        } catch (Throwable ignored) {
        }
    }

    // ------------------------------------------------------------------ system UI

    private static void hideSystemUi(Activity activity, State st) {
        try {
            if (st.sysUiHidden) {
                return;
            }
            View decor = activity.getWindow().getDecorView();
            st.savedSysUi = decor.getSystemUiVisibility();
            int flags = View.SYSTEM_UI_FLAG_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                    | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY;
            decor.setSystemUiVisibility(st.savedSysUi | flags);
            st.sysUiHidden = true;
        } catch (Throwable ignored) {
        }
    }

    private static void restoreSystemUi(Activity activity, State st) {
        try {
            if (!st.sysUiHidden) {
                return;
            }
            View decor = activity.getWindow().getDecorView();
            decor.setSystemUiVisibility(st.savedSysUi);
            st.sysUiHidden = false;
        } catch (Throwable ignored) {
        }
    }

    // ------------------------------------------------------------------ orientation lock

    /**
     * hdUi38StoryMode: lock the story pages to portrait so the gyroscope / auto-rotate can never
     * turn the full-screen player into landscape while in story mode.
     */
    private static void lockStoryOrientation(Activity activity, State st) {
        try {
            if (activity == null || st == null) {
                return;
            }
            if (!st.orientationLocked) {
                st.savedOrientation = activity.getRequestedOrientation();
                st.orientationLocked = true;
            }
            if (activity.getRequestedOrientation() != ActivityInfo.SCREEN_ORIENTATION_PORTRAIT) {
                activity.setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_PORTRAIT);
                Log.i(TAG, "lock portrait orientation (saved=" + st.savedOrientation + ")");
            }
        } catch (Throwable ignored) {
        }
    }

    private static void restoreStoryOrientation(Activity activity, State st) {
        try {
            if (activity == null || st == null || !st.orientationLocked) {
                return;
            }
            st.orientationLocked = false;
            activity.setRequestedOrientation(st.savedOrientation);
            Log.i(TAG, "restore orientation -> " + st.savedOrientation);
        } catch (Throwable ignored) {
        }
    }

    // ------------------------------------------------------------------ data / network

    /**
     * Only UGC video pages (bilibili://video/BV... or aid in the intent URI) support story mode;
     * bangumi / mall pages share HDUnitedBizDetailsActivity but have no related-video queue.
     */
    private static boolean hasStorySource(Activity a) {
        try {
            Intent intent = a.getIntent();
            Uri uri = intent != null ? intent.getData() : null;
            if (uri == null) {
                return false;
            }
            String s = uri.toString();
            if (s.contains("goto=bangumi") || s.contains("episode_id=") || s.contains("season_id=")) {
                return false;
            }
            String bvid = uri.getQueryParameter("bvid");
            if (!TextUtils.isEmpty(bvid) && bvid.startsWith("BV")) {
                return true;
            }
            if (parseLong(uri.getQueryParameter("aid")) > 0) {
                return true;
            }
            String last = uri.getLastPathSegment();
            if (!TextUtils.isEmpty(last)) {
                if (last.startsWith("BV")) {
                    return true;
                }
                if (parseLong(last) > 0) {
                    return true;
                }
            }
            int i = s.indexOf("BV");
            if (i > 0) {
                int j = i;
                while (j < s.length() && Character.isLetterOrDigit(s.charAt(j))) {
                    j++;
                }
                if (j - i >= 10) {
                    return true;
                }
            }
        } catch (Throwable ignored) {
        }
        return false;
    }

    private static void parseCurrent(Activity activity, State st) {
        try {
            Intent intent = activity.getIntent();
            Uri uri = intent != null ? intent.getData() : null;
            if (uri == null) {
                return;
            }
            st.bvid = uri.getQueryParameter("bvid");
            st.aid = parseLong(uri.getQueryParameter("aid"));
            st.cid = parseLong(uri.getQueryParameter("cid"));
            String last = uri.getLastPathSegment();
            if (!TextUtils.isEmpty(last)) {
                if (last.startsWith("BV")) {
                    if (TextUtils.isEmpty(st.bvid)) {
                        st.bvid = last;
                    }
                } else if (st.aid <= 0) {
                    st.aid = parseLong(last);
                }
            }
            if (TextUtils.isEmpty(st.bvid) && st.aid <= 0) {
                String s = uri.toString();
                int i = s.indexOf("BV");
                if (i > 0) {
                    int j = i;
                    while (j < s.length() && (Character.isLetterOrDigit(s.charAt(j)))) {
                        j++;
                    }
                    st.bvid = s.substring(i, j);
                }
            }
        } catch (Throwable ignored) {
        }
    }

    private static long parseLong(String s) {
        if (TextUtils.isEmpty(s)) {
            return 0L;
        }
        try {
            return Long.parseLong(s.trim());
        } catch (Throwable ignored) {
            return 0L;
        }
    }

    private static String keyOf(State st) {
        if (!TextUtils.isEmpty(st.bvid)) {
            return st.bvid;
        }
        return st.aid > 0 ? ("av" + st.aid) : "";
    }

    private static void startFetch(final Activity activity, final State st) {
        if (st.fetching) {
            return;
        }
        st.fetching = true;
        final String bvid0 = st.bvid;
        final long aid0 = st.aid;
        new Thread(new Runnable() {
            @Override
            public void run() {
                Item cur = null;
                List<Item> rel = null;
                try {
                    if (TextUtils.isEmpty(bvid0) && aid0 > 0) {
                        cur = fetchView(0L, null, aid0);
                    }
                    String bvid = !TextUtils.isEmpty(bvid0) ? bvid0 : (cur != null ? cur.bvid : null);
                    long aid = aid0 > 0 ? aid0 : (cur != null ? cur.aid : 0L);
                    if (cur == null && !TextUtils.isEmpty(bvid)) {
                        cur = fetchView(0L, bvid, aid);
                    }
                    if (!TextUtils.isEmpty(bvid)) {
                        rel = fetchRelated(bvid, aid);
                    } else if (aid > 0) {
                        rel = fetchRelated(null, aid);
                    }
                } catch (Throwable t) {
                    Log.w(TAG, "fetch failed: " + t);
                }
                final Item fcur = cur;
                final List<Item> frel = rel;
                MAIN.post(new Runnable() {
                    @Override
                    public void run() {
                        st.fetching = false;
                        if (st.actRef.get() != activity || sStates.get(activity) != st) {
                            return;
                        }
                        if (fcur != null) {
                            st.bvid = fcur.bvid;
                            st.aid = fcur.aid;
                            st.cid = fcur.cid;
                            st.title = fcur.title;
                            st.owner = fcur.owner;
                            st.view = fcur.view;
                            updateHead(st);
                        }
                        if (frel != null) {
                            st.related = frel;
                            st.relatedCursor = 0;
                            Log.i(TAG, "related loaded: size=" + frel.size() + " for " + st.bvid);
                        } else {
                            Log.w(TAG, "related load failed for " + st.bvid);
                        }
                        showLoading(st, false);
                        if (st.pendingSwipeUp) {
                            st.pendingSwipeUp = false;
                            Item next = pickNext(st);
                            if (next != null) {
                                openItem(activity, st, next);
                            } else if (frel == null) {
                                toast(activity, "加载推荐视频失败，请检查网络");
                            } else {
                                toast(activity, "没有更多推荐视频了");
                            }
                        }
                    }
                });
            }
        }, "hd-story-fetch").start();
    }

    private static Item fetchView(long unusedAid, String bvid, long aid) {
        try {
            String url = "https://api.bilibili.com/x/web-interface/view?";
            if (!TextUtils.isEmpty(bvid)) {
                url += "bvid=" + bvid;
            } else if (aid > 0) {
                url += "aid=" + aid;
            } else {
                return null;
            }
            JSONObject root = httpGetJson(url);
            if (root == null || root.optInt("code", -1) != 0) {
                return null;
            }
            JSONObject data = root.optJSONObject("data");
            return data != null ? parseItem(data) : null;
        } catch (Throwable ignored) {
            return null;
        }
    }

    private static List<Item> fetchRelated(String bvid, long aid) {
        try {
            String url = "https://api.bilibili.com/x/web-interface/archive/related?";
            if (!TextUtils.isEmpty(bvid)) {
                url += "bvid=" + bvid;
            } else if (aid > 0) {
                url += "aid=" + aid;
            } else {
                return null;
            }
            JSONObject root = httpGetJson(url);
            if (root == null || root.optInt("code", -1) != 0) {
                return null;
            }
            JSONArray arr = root.optJSONArray("data");
            if (arr == null) {
                return null;
            }
            ArrayList<Item> out = new ArrayList<Item>();
            for (int i = 0; i < arr.length(); i++) {
                JSONObject o = arr.optJSONObject(i);
                Item it = o != null ? parseItem(o) : null;
                if (it != null && !TextUtils.isEmpty(it.bvid) && it.cid > 0 && !isDeadTitle(it.title)) {
                    out.add(it);
                }
            }
            return out;
        } catch (Throwable ignored) {
            return null;
        }
    }

    private static boolean isDeadTitle(String title) {
        if (TextUtils.isEmpty(title)) {
            return false;
        }
        return title.contains("已失效") || title.contains("视频已失效") || title.contains("稿件不可见");
    }

    private static Item parseItem(JSONObject o) {
        try {
            Item it = new Item();
            it.bvid = o.optString("bvid", null);
            it.aid = o.optLong("aid", 0L);
            it.cid = o.optLong("cid", 0L);
            it.title = o.optString("title", "");
            JSONObject owner = o.optJSONObject("owner");
            it.owner = owner != null ? owner.optString("name", "") : "";
            JSONObject stat = o.optJSONObject("stat");
            if (stat != null) {
                it.view = stat.optLong("view", 0L);
            }
            return it;
        } catch (Throwable ignored) {
            return null;
        }
    }

    private static JSONObject httpGetJson(String url) {
        HttpURLConnection conn = null;
        BufferedReader br = null;
        try {
            URL u = new URL(url);
            conn = (HttpURLConnection) u.openConnection();
            conn.setConnectTimeout(6000);
            conn.setReadTimeout(7000);
            conn.setRequestMethod("GET");
            conn.setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36");
            conn.setRequestProperty("Referer", "https://www.bilibili.com/");
            conn.setRequestProperty("Accept", "application/json, text/plain, */*");
            int code = conn.getResponseCode();
            if (code < 200 || code >= 300) {
                return null;
            }
            InputStream in = conn.getInputStream();
            br = new BufferedReader(new InputStreamReader(in, "UTF-8"));
            StringBuilder sb = new StringBuilder();
            String line;
            while ((line = br.readLine()) != null) {
                sb.append(line);
            }
            return new JSONObject(sb.toString());
        } catch (Throwable t) {
            Log.w(TAG, "http failed: " + t);
            return null;
        } finally {
            try {
                if (br != null) br.close();
            } catch (Throwable ignored) {
            }
            try {
                if (conn != null) conn.disconnect();
            } catch (Throwable ignored) {
            }
        }
    }

    // ------------------------------------------------------------------ small utils

    private static int indexOf(Activity activity) {
        for (int i = sStack.size() - 1; i >= 0; i--) {
            Activity a = sStack.get(i).get();
            if (a == null || a.isFinishing() || a.isDestroyed()) {
                sStack.remove(i);
                continue;
            }
            if (a == activity) {
                return i;
            }
        }
        return -1;
    }

    private static Activity findActivity(Context ctx) {
        Context c = ctx;
        while (c != null) {
            if (c instanceof Activity) {
                return (Activity) c;
            }
            if (!(c instanceof android.content.ContextWrapper)) {
                break;
            }
            c = ((android.content.ContextWrapper) c).getBaseContext();
        }
        return null;
    }

    private static int dp(Context c, float v) {
        return Math.round(v * c.getResources().getDisplayMetrics().density);
    }

    private static GradientDrawable roundBg(int color, float radiusDp, Context c) {
        GradientDrawable g = new GradientDrawable();
        g.setShape(GradientDrawable.RECTANGLE);
        g.setColor(color);
        g.setCornerRadius(dp(c, radiusDp));
        return g;
    }

    private static int animId(Context c, String name) {
        try {
            return c.getResources().getIdentifier(name, "anim", c.getPackageName());
        } catch (Throwable ignored) {
            return 0;
        }
    }

    private static void toast(Activity a, String msg) {
        try {
            Toast.makeText(a, msg, Toast.LENGTH_SHORT).show();
        } catch (Throwable ignored) {
        }
    }

    private static String formatCount(long n) {
        if (n >= 100000000L) {
            return String.format("%.1f亿", n / 100000000f);
        }
        if (n >= 10000L) {
            return String.format("%.1f万", n / 10000f);
        }
        return String.valueOf(n);
    }
}
