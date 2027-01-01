package tv.danmaku.bilibilihd.ui;

import android.app.Activity;
import android.content.Context;
import android.content.res.Configuration;
import android.os.Handler;
import android.os.Looper;
import android.util.DisplayMetrics;
import android.util.Log;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewParent;
import android.widget.TextView;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;
import java.util.WeakHashMap;

/**
 * In-place responsive layout adaptation for the HD app.
 *
 * Rotation must not recreate activities (that reloads all content), so every page is adapted by
 * updating the already-inflated views: paddings, grid spans, card widths, sidebar width. The player
 * page delegates to HDPlayerPortraitHelper for the portrait split layout.
 */
public final class HDResponsiveUi {

    // ---- view ids (public.xml, stable across apktool rebuilds) ----
    static final int ID_DY_LIST = 0x7f090dbd;
    static final int ID_UP_LIST = 0x7f093d4d;
    static final int ID_RIGHT_LINE = 0x7f092e25;
    static final int ID_EXPAND_SEARCH = 0x7f091019;
    static final int ID_MINE_CONTENT = 0x7f09143b;
    static final int ID_MINE_SIDEBAR = 0x7f09143c;
    static final int ID_PREF_RECYCLER = 0x7f092d3a; // @id/recycler_view inside PreferenceFragmentCompat (hdUi29)

    private HDResponsiveUi() {
    }

    // ------------------------------------------------------------------ entry points

    /** Fill the web fragment root with the theme page background so the old page does not show through. */
    /**
     * Tablet WebView user agents omit the "Mobile" token, so several Bilibili H5 pages take the
     * desktop branch and redirect to their PC version (the customer-service page bounces between
     * /h5/customer-service and /v/customer-service, which shows up as constant flicker). Restore
     * the phone-style token so H5 pages render their intended mobile layout.
     */
    public static String withMobileUa(String ua) {
        if (ua == null || ua.length() == 0) {
            return ua;
        }
        try {
            if (ua.contains("Mobile")) {
                return ua;
            }
            return ua + " Mobile";
        } catch (Throwable ignored) {
            return ua;
        }
    }

    /** Diagnostic logging, silent unless {@code setprop log.tag.ui4dbg DEBUG} is set. */
    public static void dbg(String msg) {
        try {
            if (Log.isLoggable("ui4dbg", Log.DEBUG)) {
                Log.d("ui4dbg", msg);
            }
        } catch (Throwable ignored) {
        }
    }

    public static void dbg2(String tag, Object who) {
        try {
            if (Log.isLoggable("ui4dbg", Log.DEBUG)) {
                Log.d("ui4dbg", tag + " " + (who == null ? "null" : (who.getClass().getName() + "@" + Integer.toHexString(System.identityHashCode(who)))));
            }
        } catch (Throwable ignored) {
        }
    }

    public static void dbgObj(Object o) {
        try {
            if (Log.isLoggable("ui4dbg", Log.DEBUG)) {
                Log.d("ui4dbg", "obj " + String.valueOf(o));
            }
        } catch (Throwable ignored) {
        }
    }

    public static void applyOpaqueBackground(View root) {
        if (root == null) {
            return;
        }
        Context ctx = root.getContext();
        boolean night = false;
        if (ctx != null) {
            night = (ctx.getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                    == Configuration.UI_MODE_NIGHT_YES;
        }
        root.setBackgroundColor(night ? 0xFF0A0B0C : 0xFFFFFFFF);
    }

    /** hdUi29: give the settings list bottom room so its last row ("切换登录") clears the floating capsule. */
    public static void applySettingsListInset(View root) {
        try {
            if (root == null) {
                return;
            }
            View list = root.findViewById(ID_PREF_RECYCLER);
            if (list == null) {
                return;
            }
            int pad = Math.round(80f * root.getResources().getDisplayMetrics().density);
            if (list.getPaddingBottom() != pad) {
                list.setPadding(list.getPaddingLeft(), list.getPaddingTop(), list.getPaddingRight(), pad);
                if (list instanceof ViewGroup) {
                    ((ViewGroup) list).setClipToPadding(false);
                }
            }
        } catch (Throwable ignored) {
        }
    }

    public static void onActivityCreated(Activity activity) {
        schedule(activity, 0L);
    }

    private static long sLastOrientChangeMs = 0L; // hdUi24OrientSync
    private static boolean sLastKnownOrientPortrait = false;
    private static boolean sHasKnownOrient = false;
    public static void onConfigChanged(Activity activity) {
        noteOrientationConfig(activity);
        schedule(activity, 0L);
        schedule(activity, 160L);
    }

    private static void noteOrientationConfig(Activity activity) {
        try {
            if (activity == null) return;
            Configuration cfg = activity.getResources().getConfiguration();
            if (cfg != null && (cfg.orientation == Configuration.ORIENTATION_PORTRAIT || cfg.orientation == Configuration.ORIENTATION_LANDSCAPE)) {
                boolean p = cfg.orientation == Configuration.ORIENTATION_PORTRAIT;
                if (!sHasKnownOrient || p != sLastKnownOrientPortrait) {
                    sLastOrientChangeMs = android.os.SystemClock.uptimeMillis();
                    sLastKnownOrientPortrait = p;
                    sHasKnownOrient = true;
                    dbg("orient state change -> portrait=" + p);
                }
            }
        } catch (Throwable ignored) {
        }
    }

    /** True while a gyroscope/config orientation change is still settling (500ms cooldown). */
    public static boolean isInOrientationTransition() {
        return sLastOrientChangeMs > 0L && (android.os.SystemClock.uptimeMillis() - sLastOrientChangeMs) < 500L;
    }

    /** Consistent per-activity portrait flag (not lagging global Resources.getSystem()). */
    public static boolean isActivityConfigPortrait(Activity activity) {
        try {
            if (activity != null) {
                Configuration cfg = activity.getResources().getConfiguration();
                if (cfg != null && (cfg.orientation == Configuration.ORIENTATION_PORTRAIT || cfg.orientation == Configuration.ORIENTATION_LANDSCAPE)) {
                    return cfg.orientation == Configuration.ORIENTATION_PORTRAIT;
                }
            }
        } catch (Throwable ignored) {
        }
        return isPortrait();
    }

    private static void schedule(final Activity activity, long delay) {
        if (activity == null) {
            return;
        }
        Handler handler = new Handler(Looper.getMainLooper());
        Runnable r = new Runnable() {
            @Override
            public void run() {
                applyNow(activity);
            }
        };
        if (delay <= 0L) {
            handler.post(r);
        } else {
            handler.postDelayed(r, delay);
        }
    }

    public static boolean isPortrait() {
        Configuration cfg = android.content.res.Resources.getSystem().getConfiguration();
        return cfg != null && cfg.orientation == Configuration.ORIENTATION_PORTRAIT;
    }

    private static boolean isActivityPortrait(Activity activity) {
        try {
            Configuration cfg = activity.getResources().getConfiguration();
            if (cfg != null) {
                return cfg.orientation == Configuration.ORIENTATION_PORTRAIT;
            }
        } catch (Throwable ignored) {
        }
        return isPortrait();
    }

    public static void applyNow(Activity activity) {
        if (activity == null || activity.isFinishing()) {
            return;
        }
        noteOrientationConfig(activity);
        boolean portrait = isActivityPortrait(activity);
        try {
            applyDynamic(activity, portrait);
        } catch (Throwable ignored) {
        }
        try {
            applyHomeAndMine(activity, portrait);
        } catch (Throwable ignored) {
        }
        try {
            HDPlayerPortraitHelper.apply(activity, portrait);
        } catch (Throwable ignored) {
        }
    }

    // ------------------------------------------------------------------ dynamic home tab (portrait proportions)

    private static final WeakHashMap<View, Boolean> DYN_BOUND = new WeakHashMap<View, Boolean>();

    private static boolean isContextPortrait(Context context) {
        try {
            if (context != null) {
                Configuration cfg = context.getResources().getConfiguration();
                if (cfg != null) {
                    return cfg.orientation == Configuration.ORIENTATION_PORTRAIT;
                }
            }
        } catch (Throwable ignored) {
        }
        return isPortrait();
    }

    /** Called from DynamicHomeTabFragment.bp(...). Decides from the view's own context, not Resources.getSystem(). */
    public static int dynamicPad(Context context) {
        return dynamicPadFor(context, isContextPortrait(context));
    }

    public static int dynamicSide(Context context) {
        return dynamicSideFor(context, isContextPortrait(context));
    }

    public static int dynamicLeftGap(Context context) {
        return dynamicLeftGapFor(context, isContextPortrait(context));
    }

    private static int dynamicPadFor(Context context, boolean portrait) {
        if (portrait) {
            return dp(context, 24);
        }
        return (int) (screenLongSide(context) * 0.17d);
    }

    private static int dynamicSideFor(Context context, boolean portrait) {
        if (portrait) {
            return dp(context, 150);
        }
        return (int) (screenLongSide(context) * 0.164d);
    }

    private static int dynamicLeftGapFor(Context context, boolean portrait) {
        if (portrait) {
            return 0;
        }
        return (int) (screenLongSide(context) * 0.17d);
    }

    /**
     * Called once per created dynamic page root. The page layout parameters are computed once when
     * the view is inflated, so a page created while the resources still describe the other
     * orientation kept its stale proportions forever. Re-apply after every layout using the view's
     * real width and height instead of trusting configuration flags.
     */
    public static void bindDynamic(final View root, final Context context) {
        if (root == null) {
            return;
        }
        try {
            synchronized (DYN_BOUND) {
                if (DYN_BOUND.containsKey(root)) {
                    return;
                }
                DYN_BOUND.put(root, Boolean.TRUE);
            }
            root.addOnLayoutChangeListener(new View.OnLayoutChangeListener() {
                @Override
                public void onLayoutChange(View v, int left, int top, int right, int bottom,
                                           int oldLeft, int oldTop, int oldRight, int oldBottom) {
                    int w = right - left;
                    int h = bottom - top;
                    if (w <= 0 || h <= 0) {
                        return;
                    }
                    try {
                        applyDynamicRoot(v, w, h);
                    } catch (Throwable ignored) {
                    }
                }
            });
            applyDynamicRoot(root, root.getWidth(), root.getHeight());
        } catch (Throwable ignored) {
        }
    }

    private static void applyDynamicRoot(View root, int w, int h) {
        if (root == null) {
            return;
        }
        View dyList = root.findViewById(ID_DY_LIST);
        if (dyList == null && root.getId() == ID_DY_LIST) {
            dyList = root;
        }
        if (dyList == null) {
            return;
        }
        boolean portrait = (w > 0 && h > 0 && w != h) ? (h > w) : isContextPortrait(dyList.getContext());
        applyDynamicViews(dyList, root.findViewById(ID_UP_LIST), root.findViewById(ID_RIGHT_LINE), portrait);
    }

    private static void applyDynamic(Activity activity, boolean portrait) {
        View dyList = activity.findViewById(ID_DY_LIST);
        if (dyList == null) {
            return;
        }
        int w = dyList.getWidth();
        int h = dyList.getHeight();
        boolean p = (w > 0 && h > 0 && w != h) ? (h > w) : portrait;
        applyDynamicViews(dyList, activity.findViewById(ID_UP_LIST), activity.findViewById(ID_RIGHT_LINE), p);
    }

    private static void applyDynamicViews(View dyList, View upList, View rightLine, boolean portrait) {
        Context ctx = dyList.getContext();
        int pad = dynamicPadFor(ctx, portrait);
        int side = dynamicSideFor(ctx, portrait);
        int leftGap = dynamicLeftGapFor(ctx, portrait);
        int top = dyList.getPaddingTop();
        int bottom = dyList.getPaddingBottom();
        int wantLeft = leftGap + side + 1;
        boolean changed = false;
        if (dyList.getPaddingLeft() != wantLeft || dyList.getPaddingRight() != pad) {
            dyList.setPadding(wantLeft, top, pad, bottom);
            changed = true;
        }
        if (dyList instanceof ViewGroup) {
            ViewGroup vg = (ViewGroup) dyList;
            if (vg.isVerticalScrollBarEnabled()) {
                vg.setVerticalScrollBarEnabled(false);
            }
            vg.setHorizontalScrollBarEnabled(false);
        }
        if (upList != null) {
            ViewGroup.LayoutParams lp = upList.getLayoutParams();
            if (lp != null) {
                boolean lpChanged = false;
                if (lp.width != side) {
                    lp.width = side;
                    lpChanged = true;
                }
                if (lp instanceof ViewGroup.MarginLayoutParams) {
                    ViewGroup.MarginLayoutParams mlp = (ViewGroup.MarginLayoutParams) lp;
                    if (mlp.leftMargin != leftGap) {
                        mlp.leftMargin = leftGap;
                        lpChanged = true;
                    }
                }
                if (lpChanged) {
                    upList.setLayoutParams(lp);
                    changed = true;
                }
            }
            if (upList instanceof ViewGroup) {
                ((ViewGroup) upList).setVerticalScrollBarEnabled(false);
            }
        }
        if (rightLine != null) {
            ViewGroup.LayoutParams lp = rightLine.getLayoutParams();
            if (lp instanceof ViewGroup.MarginLayoutParams) {
                ViewGroup.MarginLayoutParams mlp = (ViewGroup.MarginLayoutParams) lp;
                if (mlp.rightMargin != pad - 1) {
                    mlp.rightMargin = pad - 1;
                    rightLine.setLayoutParams(mlp);
                    changed = true;
                }
            }
        }
        if (changed) {
            dyList.requestLayout();
        }
        dbg("dyn portrait=" + portrait + " pad=" + pad + " side=" + side + " gap=" + leftGap + " changed=" + changed);
    }

    // ------------------------------------------------------------------ home (grid spans / search width) & mine (sidebar)

    /**
     * hdUi32MinePadPx: expanded-sidebar content left padding, matching
     * HDUiOrientationHelper.mineContentPadDp (portrait 244dp = 12 + 220 + 12; landscape 324dp = 12 + 300 + 12).
     * Computed from the view's current configuration every time, so rotating never reuses a stale pad.
     */
    public static int minePadPx(Context context) {
        if (context == null) {
            return 0;
        }
        float density = context.getResources().getDisplayMetrics().density;
        boolean portrait = isContextPortrait(context);
        return Math.round(density * (portrait ? 244f : 324f));
    }

    private static void applyHomeAndMine(Activity activity, boolean portrait) {
        float density = activity.getResources().getDisplayMetrics().density;
        View search = activity.findViewById(ID_EXPAND_SEARCH);
        if (search != null) {
            int w = Math.round(density * (portrait ? 120f : 210f));
            ViewGroup.LayoutParams lp = search.getLayoutParams();
            if (lp != null && lp.width != w) {
                lp.width = w;
                search.setLayoutParams(lp);
            }
        }
        View sidebar = activity.findViewById(ID_MINE_SIDEBAR);
        View content = activity.findViewById(ID_MINE_CONTENT);
        if (sidebar != null) {
            int w = Math.round(density * (portrait ? 220f : 300f));
            ViewGroup.LayoutParams lp = sidebar.getLayoutParams();
            TextView toggle = findMineToggle(sidebar);
            boolean collapsed = isMineSidebarCollapsed(sidebar, toggle);
            if (lp != null && lp.width != w) {
                lp.width = w;
                sidebar.setLayoutParams(lp);
            }
            if (collapsed) {
                applyMineCollapsedOffsets(sidebar, toggle, w);
            } else {
                if (sidebar.getTranslationX() != 0f) {
                    sidebar.setTranslationX(0f);
                }
                if (toggle != null && toggle.getTranslationX() != 0f) {
                    toggle.setTranslationX(0f);
                }
                if (content != null) {
                    int newTarget = minePadPx(activity); // hdUi32MinePadPx: 244dp portrait / 324dp landscape
                    if (content.getPaddingLeft() != newTarget) {
                        content.setPadding(newTarget, content.getPaddingTop(),
                                content.getPaddingRight(), content.getPaddingBottom());
                        content.requestLayout();
                    }
                }
            }
        }
        updateGrids(activity.getWindow().getDecorView(), portrait);
    }

    private static TextView findMineToggle(View sidebar) {
        if (!(sidebar.getParent() instanceof ViewGroup)) {
            return null;
        }
        ViewGroup group = (ViewGroup) sidebar.getParent();
        if (group.getChildCount() <= 2) {
            return null;
        }
        View child = group.getChildAt(2);
        return child instanceof TextView ? (TextView) child : null;
    }

    private static boolean isMineSidebarCollapsed(View sidebar, TextView toggle) {
        if (toggle != null) {
            CharSequence text = toggle.getText();
            if (text != null) {
                String s = text.toString();
                if ("\u5c55\u5f00".equals(s)) {
                    return true;
                }
                if ("\u6536\u8d77".equals(s)) {
                    return false;
                }
            }
        }
        return sidebar.getTranslationX() < -1f;
    }

    /**
     * When collapsed and rotating, applyHomeAndMine changes the sidebar width (220dp <-> 300dp),
     * so the slide-out translationX computed once by HdMineSidebarController must be recomputed;
     * otherwise part of the card stays on screen after rotation.
     */
    private static void applyMineCollapsedOffsets(final View sidebar, final TextView toggle, int targetWidth) {
        ViewGroup.LayoutParams rawLp = sidebar.getLayoutParams();
        int leftMargin = sidebar.getLeft();
        int btnMargin = 0;
        if (rawLp instanceof ViewGroup.MarginLayoutParams) {
            leftMargin = ((ViewGroup.MarginLayoutParams) rawLp).leftMargin;
        }
        if (toggle != null && toggle.getLayoutParams() instanceof ViewGroup.MarginLayoutParams) {
            btnMargin = ((ViewGroup.MarginLayoutParams) toggle.getLayoutParams()).leftMargin;
        }
        sidebar.setTranslationX(-(leftMargin + targetWidth + 24f));
        if (toggle != null) {
            float estLeft = leftMargin + targetWidth + btnMargin;
            toggle.setTranslationX(-Math.max(0f, estLeft - 8f));
        }
        sidebar.addOnLayoutChangeListener(new View.OnLayoutChangeListener() {
            @Override
            public void onLayoutChange(View v, int l, int t, int r, int b, int ol, int ot, int or, int ob) {
                v.removeOnLayoutChangeListener(this);
                refineMineCollapsed(v);
            }
        });
        sidebar.postDelayed(new Runnable() {
            @Override
            public void run() {
                refineMineCollapsed(sidebar);
            }
        }, 350L);
    }

    private static void refineMineCollapsed(View sidebar) {
        try {
            if (sidebar.getVisibility() != View.VISIBLE) {
                return;
            }
            TextView toggle = findMineToggle(sidebar);
            if (!isMineSidebarCollapsed(sidebar, toggle)) {
                return;
            }
            int width = sidebar.getWidth();
            if (width <= 0) {
                return;
            }
            float targetSb = -(sidebar.getLeft() + width + 24f);
            if (Math.abs(sidebar.getTranslationX() - targetSb) > 1.5f) {
                sidebar.setTranslationX(targetSb);
            }
            if (toggle != null) {
                float targetBtn = -Math.max(0f, toggle.getLeft() - 8f);
                if (Math.abs(toggle.getTranslationX() - targetBtn) > 1.5f) {
                    toggle.setTranslationX(targetBtn);
                }
            }
        } catch (Throwable ignored) {
        }
    }

    private static final String CLS_SAFE_GRID = "com.bilibili.app.comm.list.widget.recyclerview.SafeGridLayoutManager";
    private static final String CLS_OVERSCROLL_GRID = "com.bilibili.ogv.operation.legacy.OverScrollGridLayoutManager";
    private static final String CLS_GRID = "androidx.recyclerview.widget.GridLayoutManager";

    private static void updateGrids(View view, boolean portrait) {
        if (view == null) {
            return;
        }
        if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) view;
            if (isRecyclerView(group)) {
                adaptRecyclerView(group, portrait);
            }
            int n = group.getChildCount();
            for (int i = 0; i < n; i++) {
                updateGrids(group.getChildAt(i), portrait);
            }
        }
    }

    private static boolean isRecyclerView(View v) {
        Class<?> c = v.getClass();
        while (c != null) {
            String name = c.getName();
            if ("androidx.recyclerview.widget.RecyclerView".equals(name)) {
                return true;
            }
            c = c.getSuperclass();
        }
        return false;
    }

    private static void adaptRecyclerView(ViewGroup recyclerView, boolean portrait) {
        try {
            Object lm = invoke(recyclerView, "getLayoutManager");
            if (lm == null) {
                return;
            }
            String lmName = lm.getClass().getName();
            GridRule rule = ruleFor(lmName);
            if (rule == null) {
                return;
            }
            int span = ((Integer) invoke(lm, "getSpanCount")).intValue();
            int target = span;
            if (portrait) {
                if (span == rule.landSpan) {
                    target = rule.portSpan;
                }
            } else {
                if (span == rule.portSpan) {
                    target = rule.landSpan;
                }
            }
            if (target == span) {
                return;
            }
            // Update any integer field inside the span size lookup that stores the old span count.
            Object lookup = invoke(lm, "getSpanSizeLookup");
            if (lookup != null) {
                Field[] fields = lookup.getClass().getDeclaredFields();
                for (Field f : fields) {
                    if (f.getType() == int.class) {
                        try {
                            f.setAccessible(true);
                            if (f.getInt(lookup) == span) {
                                f.setInt(lookup, target);
                            }
                        } catch (Throwable ignored) {
                        }
                    }
                }
                tryInvoke(lookup, "invalidateSpanIndexCache");
                tryInvoke(lookup, "invalidateSpanGroupIndexCache");
            }
            invokeWithInt(lm, "setSpanCount", target);
            fixGridChildWidths(recyclerView, lm, target);
            recyclerView.requestLayout();
        } catch (Throwable ignored) {
        }
    }

    private static final class GridRule {
        final int landSpan;
        final int portSpan;

        GridRule(int landSpan, int portSpan) {
            this.landSpan = landSpan;
            this.portSpan = portSpan;
        }
    }

    private static GridRule ruleFor(String lmName) {
        if (CLS_SAFE_GRID.equals(lmName)) {
            return new GridRule(4, 3);
        }
        if (CLS_OVERSCROLL_GRID.equals(lmName)) {
            return new GridRule(12, 6);
        }
        if (CLS_GRID.equals(lmName)) {
            return new GridRule(4, 3);
        }
        return null;
    }

    /** Recompute fixed-width card children after a span change so cards fill the new columns evenly. */
    private static void fixGridChildWidths(ViewGroup recyclerView, Object lm, int newSpan) {
        try {
            int childCount = recyclerView.getChildCount();
            if (childCount < 2) {
                return;
            }
            int rvW = recyclerView.getWidth();
            if (rvW <= 0) {
                return;
            }
            int padL = recyclerView.getPaddingLeft();
            int padR = recyclerView.getPaddingRight();
            // find a card child (fixed width smaller than the content width)
            View card = null;
            for (int i = 0; i < childCount; i++) {
                View c = recyclerView.getChildAt(i);
                ViewGroup.LayoutParams lp = c.getLayoutParams();
                if (lp != null && lp.width > 0 && lp.width < (rvW - padL - padR) * 0.96f) {
                    card = c;
                    break;
                }
            }
            if (card == null) {
                return;
            }
            int oldW = card.getLayoutParams().width;
            int top = card.getTop();
            List<View> row = new ArrayList<View>();
            for (int i = 0; i < childCount; i++) {
                View c = recyclerView.getChildAt(i);
                ViewGroup.LayoutParams lp = c.getLayoutParams();
                if (c.getTop() == top && lp != null && lp.width > 0) {
                    row.add(c);
                }
            }
            if (row.size() < 2) {
                return;
            }
            // sort by left
            for (int i = 0; i < row.size(); i++) {
                for (int j = i + 1; j < row.size(); j++) {
                    if (row.get(j).getLeft() < row.get(i).getLeft()) {
                        View t = row.get(i);
                        row.set(i, row.get(j));
                        row.set(j, t);
                    }
                }
            }
            int gap = row.get(1).getLeft() - row.get(0).getRight();
            if (gap < 0) {
                gap = 0;
            }
            int cols = row.size();
            if (newSpan > 0 && newSpan < cols) {
                cols = newSpan;
            }
            int newW = (rvW - padL - padR - gap * (cols - 1)) / cols;
            if (newW <= 0 || newW == oldW) {
                return;
            }
            for (int i = 0; i < childCount; i++) {
                View c = recyclerView.getChildAt(i);
                ViewGroup.LayoutParams lp = c.getLayoutParams();
                if (lp != null && lp.width == oldW) {
                    lp.width = newW;
                    c.setLayoutParams(lp);
                }
            }
        } catch (Throwable ignored) {
        }
    }

    // ------------------------------------------------------------------ reflection helpers

    private static Object invoke(Object target, String method) throws Exception {
        Method m = target.getClass().getMethod(method);
        m.setAccessible(true);
        return m.invoke(target);
    }

    private static Object invokeWithInt(Object target, String method, int arg) throws Exception {
        Method m = target.getClass().getMethod(method, int.class);
        m.setAccessible(true);
        return m.invoke(target, Integer.valueOf(arg));
    }

    private static void tryInvoke(Object target, String method) {
        try {
            Method m = target.getClass().getMethod(method);
            m.setAccessible(true);
            m.invoke(target);
        } catch (Throwable ignored) {
        }
    }

    static int dp(Context context, float value) {
        if (context == null) {
            return (int) value;
        }
        DisplayMetrics dm = context.getResources().getDisplayMetrics();
        return Math.round(dm.density * value);
    }

    private static int screenWidth(Context context) {
        if (context == null) {
            return 0;
        }
        return context.getResources().getDisplayMetrics().widthPixels;
    }

    private static int screenLongSide(Context context) {
        if (context == null) {
            return 0;
        }
        DisplayMetrics dm = context.getResources().getDisplayMetrics();
        int w = dm.widthPixels;
        int h = dm.heightPixels;
        return w > h ? w : h;
    }
}
