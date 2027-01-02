package tv.danmaku.bilibilihd.ui;

import android.app.Activity;
import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewParent;
import android.view.ViewTreeObserver;

import com.bilibili.ship.theseus.hd.detail.HDPanelAnimator;

import java.lang.ref.WeakReference;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.ArrayList;
import java.util.IdentityHashMap;
import java.util.Map;

/**
 * ui36: quality switch ("4K") in the landscape drawer pseudo-fullscreen state.
 *
 * Landscape half-screen shows the half-screen controller (theseus_hd_controller_half_screen.xml),
 * which has no quality switch. The native quality switch (TheseusPlayerQualitySwitchWidget, the
 * "4K" text button that opens the quality list) is only created for the landscape fullscreen
 * controller. When the user hides the intro panel with the side-swipe drawer, the video fills the
 * screen but the player ScreenState stays HALF_SCREEN, so the bottom bar has no quality switch.
 *
 * Fix: in landscape half-screen (with the intro panel expanded OR collapsed by the drawer), create
 * a fresh, fully injected TheseusPlayerQualitySwitchWidget through the native widget factory and
 * add it to the half-screen controller's right_bottom_widget_group (immediately left of the expand
 * / collapse button). Clicking it opens the same native quality list; its text follows the player
 * quality through the widget's own observers. When native fullscreen starts or the page turns
 * portrait, the widget is deactivated and removed again.
 *
 * A global layout watcher re-evaluates the half-screen state after layout passes, so the widget
 * follows native fullscreen enter/exit and activity/controller rebuilds even when no drawer
 * animation callback fires.
 *
 * The factory and widget classes are referenced by name only (reflection): this class lives in the
 * extra classesN.dex and only depends on the Android SDK at compile time.
 *
 * Marker: hdUi36DrawerQualitySwitch
 */
public final class HDDrawerQualityHelper {

    private static final String TAG = "hdUi36DrawerQuality";
    /** right_bottom_widget_group in theseus_hd_controller_half_screen.xml (Laq1/a;->z). */
    private static final int ID_RIGHT_BOTTOM_WIDGET_GROUP = 0x7f092e13;
    /** content_container of the HD player page (intro panel). */
    private static final int ID_CONTENT = 0x7f090931;
    private static final String CLS_QUALITY_KEY = "uh.a";
    private static final String CLS_QUALITY_WIDGET =
            "com.bilibili.ship.theseus.united.page.videoquality.TheseusPlayerQualitySwitchWidget";
    private static final String CLS_WIDGET_FACTORY = "com.bilibili.app.gemini.player.widget.a";
    private static final String CLS_HD_CONTROL_CONFIG =
            "com.bilibili.ship.theseus.hd.detail.player.HDGeminiControlConfigHelper";
    private static final String CLS_CONTAINER_TYPE = "tv.danmaku.biliplayerv2.ControlContainerType";
    private static final int MAX_DEPTH = 10;
    private static final int MAX_SCANNED = 60000;
    private static final Handler MAIN = new Handler(Looper.getMainLooper());

    private static WeakReference<Activity> sHostAct;
    private static WeakReference<View> sQualityView;
    private static Object sServiceInjector; // wz2.a bound to the drawer quality widget
    private static WeakReference<Activity> sFactoryAct;
    private static Object sFactory;
    private static WeakReference<Activity> sFailAct;
    private static long sLastFailAt;
    private static WeakReference<Activity> sWatchAct;
    private static ViewTreeObserver.OnGlobalLayoutListener sWatchListener;
    private static WeakReference<Activity> sRetryAct;
    private static int sRetryCount;
    private static final long[] RETRY_DELAYS = new long[] { 250L, 600L, 1200L, 2500L };

    private HDDrawerQualityHelper() {
    }

    /**
     * Brings the drawer quality switch in sync with the requested state. Safe to call repeatedly:
     * adds + activates the native widget once when `show` is true and the drawer pseudo fullscreen
     * is really active, removes + deactivates it otherwise.
     */
    public static void sync(Activity activity, boolean show) {
        try {
            if (activity == null) {
                return;
            }
            if (activity.isFinishing()) {
                cleanupForActivity(activity);
                return;
            }
            ensureWatcher(activity);
            boolean want = show
                    && isLandscapeHalfScreen(activity);
            ViewGroup group = (ViewGroup) activity.findViewById(ID_RIGHT_BOTTOM_WIDGET_GROUP);
            View existing = findExisting(activity, group);
            if (!want) {
                sRetryAct = null;
                sRetryCount = 0;
                if (existing != null) {
                    removeQuality(activity, existing);
                    dbg("drawer quality switch removed");
                } else if (!show) {
                    // Detached view from a previous controller layout: make sure its observers are gone.
                    releaseStale(activity);
                }
                return;
            }
            if (group == null) {
                return;
            }
            if (existing != null) {
                if (existing.getParent() == group && existing.getVisibility() == View.VISIBLE) {
                    return;
                }
                // Detached or hidden by a previous controller rebuild: recreate cleanly.
                removeQuality(activity, existing);
            }
            View quality = createQualityWidget(activity);
            if (quality == null) {
                dbg("drawer quality switch: native widget unavailable");
                scheduleRetry(activity);
                return;
            }
            sRetryAct = null;
            sRetryCount = 0;
            quality.setTag(TAG);
            group.addView(quality);
            // Native control container binds player services (@InjectPlayerService fields) through wz2.a
            // before activating a widget; without it mControlContainerService etc. stay null and
            // onWidgetActive() throws (no click listener, no quality text).
            sServiceInjector = injectPlayerServices(activity, quality);
            invokeNoArg(quality, "onWidgetActive");
            sQualityView = new WeakReference<View>(quality);
            sHostAct = new WeakReference<Activity>(activity);
            dbg("drawer quality switch added to half-screen bottom bar");
        } catch (Throwable t) {
            dbg("sync failed: " + t);
        }
    }

    /** The player's control setup may be built a few moments after the activity starts: retry briefly. */
    private static void scheduleRetry(final Activity activity) {
        if (sRetryAct == null || sRetryAct.get() != activity) {
            sRetryAct = new WeakReference<Activity>(activity);
            sRetryCount = 0;
        }
        if (sRetryCount >= RETRY_DELAYS.length) {
            return;
        }
        long delay = RETRY_DELAYS[sRetryCount++];
        final WeakReference<Activity> ref = new WeakReference<Activity>(activity);
        MAIN.postDelayed(new Runnable() {
            @Override
            public void run() {
                try {
                    Activity a = ref.get();
                    if (a != null && !a.isFinishing()) {
                        sync(a, true);
                    }
                } catch (Throwable ignored) {
                }
            }
        }, delay);
    }

    /**
     * Re-checks the real drawer state whenever the page lays out. This catches transitions that do
     * not pass through the drawer animator (native fullscreen exit briefly hides content_container
     * while the half-screen bar reactivates, then the intro panel is laid out again).
     */
    /** True in landscape while the player is not natively fullscreen (panel expanded or collapsed). */
    private static boolean isLandscapeHalfScreen(Activity activity) {
        try {
            return activity != null
                    && !HDResponsiveUi.isActivityConfigPortrait(activity)
                    && !HDPanelAnimator.isNativeFullscreen(activity);
        } catch (Throwable ignored) {
            return false;
        }
    }

    private static void ensureWatcher(final Activity activity) {
        if (sWatchAct != null && sWatchAct.get() == activity && sWatchListener != null) {
            return;
        }
        clearWatcher();
        if (activity.getWindow() == null) {
            return;
        }
        final View decor = activity.getWindow().getDecorView();
        if (decor == null) {
            return;
        }
        final WeakReference<Activity> actRef = new WeakReference<Activity>(activity);
        final ViewTreeObserver.OnGlobalLayoutListener listener = new ViewTreeObserver.OnGlobalLayoutListener() {
            @Override
            public void onGlobalLayout() {
                final Activity a = actRef.get();
                if (a == null || a.isFinishing() || a.getWindow() == null) {
                    return;
                }
                final boolean want = isLandscapeHalfScreen(a);
                final boolean present = findExisting(a, (ViewGroup) a.findViewById(ID_RIGHT_BOTTOM_WIDGET_GROUP)) != null;
                if (want == present) {
                    return;
                }
                // Defer the change out of the layout traversal.
                a.getWindow().getDecorView().post(new Runnable() {
                    @Override
                    public void run() {
                        try {
                            if (a.isFinishing()) {
                                return;
                            }
                            boolean w = isLandscapeHalfScreen(a);
                            boolean ex = findExisting(a, (ViewGroup) a.findViewById(ID_RIGHT_BOTTOM_WIDGET_GROUP)) != null;
                            if (w != ex) {
                                sync(a, w);
                            }
                        } catch (Throwable ignored) {
                        }
                    }
                });
            }
        };
        decor.getViewTreeObserver().addOnGlobalLayoutListener(listener);
        sWatchListener = listener;
        sWatchAct = actRef;
    }

    private static void clearWatcher() {
        ViewTreeObserver.OnGlobalLayoutListener l = sWatchListener;
        Activity a = sWatchAct != null ? sWatchAct.get() : null;
        sWatchListener = null;
        sWatchAct = null;
        if (l == null || a == null || a.getWindow() == null) {
            return;
        }
        try {
            View decor = a.getWindow().getDecorView();
            if (decor != null && decor.getViewTreeObserver().isAlive()) {
                decor.getViewTreeObserver().removeOnGlobalLayoutListener(l);
            }
        } catch (Throwable ignored) {
        }
    }

    private static void cleanupForActivity(Activity activity) {
        View existing = findExisting(activity, null);
        if (existing != null) {
            removeQuality(activity, existing);
        } else {
            releaseStale(activity);
        }
        if (sWatchAct != null && sWatchAct.get() == activity) {
            clearWatcher();
        }
    }

    private static View findExisting(Activity activity, ViewGroup group) {
        View tracked = sQualityView != null ? sQualityView.get() : null;
        Activity host = sHostAct != null ? sHostAct.get() : null;
        if (tracked != null && host == activity) {
            ViewParent p = tracked.getParent();
            if (p != null && (p == group || !(p instanceof ViewGroup) || group == null)) {
                return tracked;
            }
            if (p == null) {
                return tracked; // detached from a destroyed controller layout; caller cleans up
            }
        }
        if (group != null) {
            for (int i = 0; i < group.getChildCount(); i++) {
                View child = group.getChildAt(i);
                if (child != null && TAG.equals(child.getTag())) {
                    return child;
                }
            }
        }
        return null;
    }

    private static void removeQuality(Activity activity, View view) {
        try {
            invokeNoArg(view, "onWidgetInactive");
        } catch (Throwable ignored) {
        }
        unbindServiceInjector();
        try {
            ViewParent p = view.getParent();
            if (p instanceof ViewGroup) {
                ((ViewGroup) p).removeView(view);
            }
        } catch (Throwable ignored) {
        }
        View tracked = sQualityView != null ? sQualityView.get() : null;
        if (tracked == view || tracked == null || sHostAct == null || sHostAct.get() != activity) {
            sQualityView = null;
            sHostAct = null;
        }
    }

    private static Object injectPlayerServices(Activity activity, View widget) {
        try {
            // The live control container view holds the PlayerContainer in its field "a".
            View containerView = activity.findViewById(0x7f090959);
            Object playerContainer = containerView != null ? getFieldValue(containerView, "a") : null;
            if (playerContainer == null) {
                dbg("player container missing on control container view");
                return null;
            }
            Class<?> pcCls = Class.forName("tv.danmaku.biliplayerv2.PlayerContainer");
            Class<?> injCls = Class.forName("wz2.a");
            Object inj = injCls.newInstance();
            Method bind = injCls.getMethod("b", Object.class, pcCls);
            bind.setAccessible(true);
            bind.invoke(inj, widget, playerContainer);
            return inj;
        } catch (Throwable t) {
            dbg("inject player services failed: " + t);
            return null;
        }
    }

    private static void unbindServiceInjector() {
        Object inj = sServiceInjector;
        sServiceInjector = null;
        if (inj == null) {
            return;
        }
        try {
            Method unbind = inj.getClass().getMethod("c");
            unbind.setAccessible(true);
            unbind.invoke(inj);
        } catch (Throwable ignored) {
        }
    }

    private static void releaseStale(Activity activity) {
        View tracked = sQualityView != null ? sQualityView.get() : null;
        if (tracked != null && sHostAct != null && sHostAct.get() == activity && tracked.getParent() == null) {
            try {
                invokeNoArg(tracked, "onWidgetInactive");
            } catch (Throwable ignored) {
            }
            unbindServiceInjector();
            sQualityView = null;
            sHostAct = null;
        }
    }

    private static View createQualityWidget(Activity activity) {
        Object factory = findFactory(activity);
        if (factory == null) {
            return null;
        }
        try {
            // The UGC widget injector map keys the native quality switch creator under "uh.a"
            // (the base fullscreen widget list asks for uh.a and receives TheseusPlayerQualitySwitchWidget).
            Class<?> keyCls = Class.forName(CLS_QUALITY_KEY);
            Class<?> typeCls = Class.forName(CLS_CONTAINER_TYPE);
            Object halfScreen = null;
            Object[] constants = typeCls.getEnumConstants();
            if (constants != null) {
                for (int i = 0; i < constants.length; i++) {
                    if (constants[i] != null && "HALF_SCREEN".equals(constants[i].toString())) {
                        halfScreen = constants[i];
                        break;
                    }
                }
            }
            if (halfScreen == null) {
                return null;
            }
            Method create = factory.getClass().getMethod("a", Class.class, typeCls);
            create.setAccessible(true);
            Object widget = create.invoke(factory, keyCls, halfScreen);
            if (!(widget instanceof View)) {
                dbg("native quality widget missing, result=" + (widget == null ? "null" : widget.getClass().getName()));
                return null;
            }
            String cn = widget.getClass().getName();
            if (!CLS_QUALITY_WIDGET.equals(cn)) {
                dbg("unexpected native widget class=" + cn);
                return null;
            }
            return (View) widget;
        } catch (Throwable t) {
            dbg("create native quality widget failed: " + t);
            return null;
        }
    }

    private static void invokeNoArg(View view, String name) {
        try {
            Method m = view.getClass().getMethod(name);
            m.setAccessible(true);
            m.invoke(view);
        } catch (Throwable t) {
            Throwable cause = t;
            if (t instanceof java.lang.reflect.InvocationTargetException && t.getCause() != null) {
                cause = t.getCause();
            }
            dbg("invoke " + name + " failed: " + cause);
        }
    }

    // ---------------------------------------------------------------- native widget factory lookup

    private static Object findFactory(Activity activity) {
        if (sFactory != null && sFactoryAct != null && sFactoryAct.get() == activity) {
            return sFactory;
        }
        long now = SystemClock.uptimeMillis();
        if (sFailAct != null && sFailAct.get() == activity && now - sLastFailAt < 150L) {
            return null;
        }
        ArrayList<Object> roots = new ArrayList<Object>();
        roots.add(activity);
        try {
            View expand = activity.findViewById(0x7f0912be); // gemini_halfscreen_expand widget
            if (expand != null) {
                roots.add(expand);
            }
            View decor = activity.getWindow() != null ? activity.getWindow().getDecorView() : null;
            if (decor != null) {
                roots.add(decor);
            }
        } catch (Throwable ignored) {
        }
        Object found = null;
        try {
            found = bfsFind(roots);
        } catch (Throwable ignored) {
        }
        if (found != null) {
            sFactory = found;
            sFactoryAct = new WeakReference<Activity>(activity);
            return found;
        }
        sFailAct = new WeakReference<Activity>(activity);
        sLastFailAt = SystemClock.uptimeMillis();
        dbg("widget factory not found");
        return null;
    }

    private static Object bfsFind(ArrayList<Object> roots) {
        ArrayList<Object> queue = new ArrayList<Object>();
        ArrayList<Integer> depths = new ArrayList<Integer>();
        IdentityHashMap<Object, Boolean> seen = new IdentityHashMap<Object, Boolean>();
        for (int i = 0; i < roots.size(); i++) {
            Object r = roots.get(i);
            if (r != null && !seen.containsKey(r)) {
                queue.add(r);
                depths.add(0);
                seen.put(r, Boolean.TRUE);
            }
        }
        int scanned = 0;
        for (int i = 0; i < queue.size() && scanned < MAX_SCANNED; i++) {
            Object obj = queue.get(i);
            int depth = depths.get(i);
            if (obj == null || depth > MAX_DEPTH) {
                continue;
            }
            scanned++;
            String cn = obj.getClass().getName();
            if (CLS_WIDGET_FACTORY.equals(cn) && isUsableFactory(obj)) {
                return obj;
            }
            if (CLS_HD_CONTROL_CONFIG.equals(cn)) {
                Object f = getFieldValue(obj, "c");
                if (isUsableFactory(f)) {
                    return f;
                }
            }
            if (cn.startsWith("com.bilibili.ship.theseus.hd.detail.player.HDTheseusControlContainerConfigProvider")) {
                Object helper = resolveProviderHelper(obj);
                if (helper != null) {
                    Object f = getFieldValue(helper, "c");
                    if (isUsableFactory(f)) {
                        return f;
                    }
                }
            }
            if (cn.startsWith("android.") || cn.startsWith("androidx.") || cn.startsWith("java.")
                    || cn.startsWith("javax.") || cn.startsWith("dalvik.")
                    || cn.startsWith("libcore.") || cn.startsWith("org.jetbrains.")) {
                continue;
            }
            if (obj instanceof Map) {
                try {
                    for (Object v : ((Map<?, ?>) obj).values()) {
                        enqueue(queue, depths, seen, v, depth + 1);
                    }
                } catch (Throwable ignored) {
                }
                continue;
            }
            if (obj instanceof Iterable) {
                try {
                    int n = 0;
                    for (Object v : (Iterable<?>) obj) {
                        enqueue(queue, depths, seen, v, depth + 1);
                        if (++n >= 32) {
                            break;
                        }
                    }
                } catch (Throwable ignored) {
                }
                continue;
            }
            if (obj.getClass().isArray()) {
                try {
                    int len = java.lang.reflect.Array.getLength(obj);
                    for (int k = 0; k < Math.min(len, 32); k++) {
                        enqueue(queue, depths, seen, java.lang.reflect.Array.get(obj, k), depth + 1);
                    }
                } catch (Throwable ignored) {
                }
                continue;
            }
            Class<?> cls = obj.getClass();
            int levels = 0;
            while (cls != null && cls != Object.class && levels < 8) {
                String ccn = cls.getName();
                if (ccn.startsWith("android.") || ccn.startsWith("androidx.") || ccn.startsWith("java.")) {
                    break;
                }
                Field[] fs = cls.getDeclaredFields();
                for (int k = 0; k < fs.length; k++) {
                    Field f = fs[k];
                    try {
                        if (Modifier.isStatic(f.getModifiers())) {
                            continue;
                        }
                        f.setAccessible(true);
                        enqueue(queue, depths, seen, f.get(obj), depth + 1);
                    } catch (Throwable ignored) {
                    }
                }
                cls = cls.getSuperclass();
                levels++;
            }
        }
        return null;
    }

    /**
     * The page object graph can hold more than one com.bilibili.app.gemini.player.widget.a instance.
     * Only the Theseus united control container builder (ControlContainerSetup$b) knows the "uh.a"
     * quality switch key; other builders delegate to an empty map and return null.
     */
    private static boolean isUsableFactory(Object factory) {
        try {
            if (factory == null || !CLS_WIDGET_FACTORY.equals(factory.getClass().getName())) {
                return false;
            }
            Object builder = getFieldValue(factory, "a");
            if (builder == null) {
                return false;
            }
            return builder.getClass().getName()
                    .startsWith("com.bilibili.ship.theseus.united.player.controlcontainer.");
        } catch (Throwable ignored) {
            return false;
        }
    }

    private static Object resolveProviderHelper(Object provider) {
        try {
            Object lazy = getFieldValue(provider, "b");
            if (lazy == null) {
                return null;
            }
            Method gv = lazy.getClass().getMethod("getValue");
            gv.setAccessible(true);
            return gv.invoke(lazy);
        } catch (Throwable t) {
            return null;
        }
    }

    private static Object getFieldValue(Object target, String name) {
        Class<?> cls = target.getClass();
        while (cls != null && cls != Object.class) {
            try {
                Field f = cls.getDeclaredField(name);
                f.setAccessible(true);
                return f.get(target);
            } catch (NoSuchFieldException e) {
                cls = cls.getSuperclass();
            } catch (Throwable ignored) {
                return null;
            }
        }
        return null;
    }

    private static void enqueue(ArrayList<Object> queue, ArrayList<Integer> depths,
            IdentityHashMap<Object, Boolean> seen, Object v, int d) {
        if (v == null || seen.containsKey(v)) {
            return;
        }
        Class<?> c = v.getClass();
        if (c.isPrimitive() || v instanceof String || v instanceof Number || v instanceof Boolean
                || v instanceof Character || v instanceof Class || v instanceof Method
                || v instanceof Field || v instanceof Context) {
            return;
        }
        seen.put(v, Boolean.TRUE);
        queue.add(v);
        depths.add(d);
    }

    private static void dbg(String msg) {
        try {
            HDResponsiveUi.dbg("[ui36] " + msg);
        } catch (Throwable ignored) {
        }
    }
}
