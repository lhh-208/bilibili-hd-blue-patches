package tv.danmaku.bilibilihd.ui;

import android.app.Activity;
import android.content.Context;
import android.media.AudioManager;
import android.util.Log;
import android.view.MotionEvent;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.TextView;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

/**
 * hdUi39Keys: Bluetooth / USB keyboard shortcuts for HD playback pages.
 *   F                -> toggle fullscreen (uses the player's own fullscreen widget click path)
 *   D                -> toggle danmaku    (uses the player's own danmaku toggle widget)
 *   DPAD_UP / DOWN   -> media volume up / down (system AudioManager, shows volume UI)
 *   DPAD_LEFT/RIGHT  -> seek -5s / +5s    (via IPlayerCoreService.getCurrentPosition/seekTo)
 *
 * Injected from Activity.dispatchKeyEvent so View focus traversal cannot eat DPAD keys first.
 * hdUi39MidSplit: seekBy() is also shared by HDIntroSwipeHelper for left-half swipe rewind.
 */
public final class HDKeyboardShortcutHelper {
    private static final String TAG = "HDKeys";
    private static final int KEYCODE_D = 32;
    private static final int KEYCODE_F = 34;
    private static final int SEEK_STEP_MS = 5000;
    private static final String CORE_IFACE = "tv.danmaku.biliplayerv2.service.IPlayerCoreService";
    private static final String CONTAINER_IFACE = "tv.danmaku.biliplayerv2.IPlayerContainer";

    private HDKeyboardShortcutHelper() {
    }

    public static boolean dispatchKeyEvent(Activity act, KeyEvent ev) {
        if (act == null || ev == null) return false;
        if (ev.getAction() != KeyEvent.ACTION_DOWN) return false;
        if (ev.isCtrlPressed() || ev.isAltPressed() || ev.isMetaPressed()) return false;
        if (isTyping(act)) return false;
        int code = ev.getKeyCode();
        if (code != KEYCODE_F && code != KEYCODE_D
                && code != KeyEvent.KEYCODE_DPAD_UP && code != KeyEvent.KEYCODE_DPAD_DOWN
                && code != KeyEvent.KEYCODE_DPAD_LEFT && code != KeyEvent.KEYCODE_DPAD_RIGHT) {
            return false;
        }
        boolean repeat = ev.getRepeatCount() > 0;
        switch (code) {
            case KEYCODE_F:
                return !repeat && toggleFullscreen(act);
            case KEYCODE_D:
                return !repeat && toggleDanmaku(act);
            case KeyEvent.KEYCODE_DPAD_UP:
                return adjustVolume(act, 1);
            case KeyEvent.KEYCODE_DPAD_DOWN:
                return adjustVolume(act, -1);
            case KeyEvent.KEYCODE_DPAD_LEFT:
                return seekBy(act, -SEEK_STEP_MS);
            case KeyEvent.KEYCODE_DPAD_RIGHT:
                return seekBy(act, SEEK_STEP_MS);
            default:
                return false;
        }
    }

    private static boolean isTyping(Activity act) {
        try {
            View focus = act.getCurrentFocus();
            if (focus instanceof EditText) return true;
            if (focus instanceof TextView && ((TextView) focus).getKeyListener() != null) return true;
        } catch (Throwable ignored) {
        }
        return false;
    }

    private static boolean toggleFullscreen(final Activity act) {
        List<View> views = collectViews(act);
        // enter: halfscreen expand; exit: fullscreen "half"/shrink button
        View enter = findVisibleIdLike(views, new String[]{"halfscreen_expand", "fullscreen_expand"});
        View exit = findVisibleIdLike(views, new String[]{"fullscreen_half", "fullscreen_shrink"});
        Log.i(TAG, "F enter=" + (enter != null) + " exit=" + (exit != null));
        if (enter != null) return performClick(enter);
        if (exit != null) return performClick(exit);
        // control bar auto-hidden -> wake it, then click after it appears
        return wakeThen(act, 400, new java.lang.Runnable() {
            public void run() {
                List<View> vs = collectViews(act);
                View enter2 = findVisibleIdLike(vs, new String[]{"halfscreen_expand", "fullscreen_expand"});
                View exit2 = findVisibleIdLike(vs, new String[]{"fullscreen_half", "fullscreen_shrink"});
                Log.i(TAG, "F wake enter=" + (enter2 != null) + " exit=" + (exit2 != null));
                if (enter2 != null) performClick(enter2);
                else if (exit2 != null) performClick(exit2);
            }
        });
    }

    private static boolean toggleDanmaku(final Activity act) {
        List<View> views = collectViews(act);
        View dm = findVisibleIdLike(views, new String[]{"dmswitch", "danmaku_toggle"});
        if (dm != null) {
            Log.i(TAG, "D visible");
            return performClick(dm);
        }
        // wake control bar first; in fullscreen the switch exists hidden, in half-screen
        // it is only inflated after the controls wake up
        return wakeThen(act, 400, new java.lang.Runnable() {
            public void run() {
                List<View> vs = collectViews(act);
                View dm2 = findVisibleIdLike(vs, new String[]{"dmswitch", "danmaku_toggle"});
                if (dm2 == null) dm2 = findAnyIdLike(vs, new String[]{"dmswitch", "danmaku_toggle"});
                Log.i(TAG, "D wake found=" + (dm2 != null));
                if (dm2 != null) performClick(dm2);
            }
        });
    }

    // Taps the video area center to bring up the auto-hidden control bar, then runs
    // the follow-up action on the UI thread once the controls are visible.
    private static boolean wakeThen(final Activity act, long delayMs, final Runnable action) {
        try {
            List<View> views = collectViews(act);
            View video = findAnyIdLike(views, new String[]{"video_container", "video_area_float_layer", "control_container", "video_area"});
            if (video == null) return false;
            final View target = video;
            long now = android.os.SystemClock.uptimeMillis();
            float x = video.getWidth() / 2f;
            float y = video.getHeight() / 2f;
            MotionEvent down = MotionEvent.obtain(now, now, MotionEvent.ACTION_DOWN, x, y, 0);
            target.dispatchTouchEvent(down);
            down.recycle();
            MotionEvent up = MotionEvent.obtain(now, now + 60, MotionEvent.ACTION_UP, x, y, 0);
            target.dispatchTouchEvent(up);
            up.recycle();
            target.postDelayed(action, delayMs);
            Log.i(TAG, "woke controls at " + x + "," + y);
            return true;
        } catch (Throwable t) {
            Log.i(TAG, "wake failed " + t);
            return false;
        }
    }

    private static boolean performClick(View v) {
        try {
            boolean r = v.performClick();
            if (r) return true;
            // some player widgets register touch listeners instead of OnClickListener;
            // dispatch a real tap (DOWN+UP) at the view center as a fallback.
            long now = android.os.SystemClock.uptimeMillis();
            int[] loc = new int[2];
            v.getLocationOnScreen(loc);
            float x = loc[0] + v.getWidth() / 2f;
            float y = loc[1] + v.getHeight() / 2f;
            MotionEvent down = MotionEvent.obtain(now, now, MotionEvent.ACTION_DOWN, x, y, 0);
            v.dispatchTouchEvent(down);
            down.recycle();
            MotionEvent up = MotionEvent.obtain(now, now + 80, MotionEvent.ACTION_UP, x, y, 0);
            v.dispatchTouchEvent(up);
            up.recycle();
            android.util.Log.i(TAG, "click fallback touch at " + x + "," + y);
            return true;
        } catch (Throwable ignored) {
            return false;
        }
    }

    private static View findVisibleIdLike(List<View> views, String[] keys) {
        for (int i = 0; i < views.size(); i++) {
            View v = views.get(i);
            String name = entryName(v);
            if (name != null && v.isShown()) {
                for (int j = 0; j < keys.length; j++) {
                    if (name.contains(keys[j])) return v;
                }
            }
        }
        return null;
    }

    private static View findAnyIdLike(List<View> views, String[] keys) {
        for (int i = 0; i < views.size(); i++) {
            View v = views.get(i);
            String name = entryName(v);
            if (name != null) {
                for (int j = 0; j < keys.length; j++) {
                    if (name.contains(keys[j])) return v;
                }
            }
        }
        return null;
    }

    private static boolean adjustVolume(Activity act, int direction) {
        // hdUi36VolHud: prefer the player's own gesture-volume HUD (center overlay),
        // matching what a right-half vertical swipe does; fall back to system volume UI.
        if (gestureHudVolume(act, direction)) return true;
        try {
            AudioManager am = (AudioManager) act.getSystemService(Context.AUDIO_SERVICE);
            if (am == null) return false;
            am.adjustSuggestedStreamVolume(
                    direction > 0 ? AudioManager.ADJUST_RAISE : AudioManager.ADJUST_LOWER,
                    AudioManager.USE_DEFAULT_STREAM_TYPE,
                    AudioManager.FLAG_SHOW_UI);
            return true;
        } catch (Throwable ignored) {
            return false;
        }
    }

    // Drives com.bilibili.playerbizcommon.gesture.g0 (the vertical-swipe volume
    // controller). Field/method names are the obfuscated ones present in this build:
    //   e:int = stream type, k:int = pending level, h:int = max level, g() = apply+HUD.
    private static boolean gestureHudVolume(Activity act, int direction) {
        try {
            List<View> views = collectViews(act);
            View hud = null;
            for (int i = 0; i < views.size(); i++) {
                View v = views.get(i);
                if ("com.bilibili.playerbizcommon.gesture.b0".equals(v.getClass().getName())) {
                    hud = v;
                    break;
                }
            }
            if (hud == null) return false;
            Object ctrl = null;
            Method[] hudMs = hud.getClass().getDeclaredMethods();
            for (int i = 0; i < hudMs.length; i++) {
                if (hudMs[i].getName().startsWith("getMVolumeController")
                        && hudMs[i].getParameterTypes().length == 0) {
                    ctrl = hudMs[i].invoke(hud);
                    break;
                }
            }
            if (ctrl == null) return false;
            Field streamF = null, curF = null, maxF = null;
            Field[] fs = ctrl.getClass().getDeclaredFields();
            for (int i = 0; i < fs.length; i++) {
                Field f = fs[i];
                String n = f.getName();
                if (n.equals("e")) streamF = f;
                else if (n.equals("k")) curF = f;
                else if (n.equals("h")) maxF = f;
            }
            if (streamF == null || curF == null) return false;
            streamF.setAccessible(true);
            curF.setAccessible(true);
            int stream = streamF.getInt(ctrl);
            AudioManager am = (AudioManager) act.getSystemService(Context.AUDIO_SERVICE);
            if (am == null) return false;
            int max = am.getStreamMaxVolume(stream);
            if (max <= 0 && maxF != null) {
                maxF.setAccessible(true);
                max = maxF.getInt(ctrl);
            }
            if (max <= 0) return false;
            int cur = am.getStreamVolume(stream);
            if (cur > max) cur = max;
            int target = cur + (direction > 0 ? 1 : -1);
            if (target < 0) target = 0;
            if (target > max) target = max;
            curF.setInt(ctrl, target);
            Method[] cms = ctrl.getClass().getDeclaredMethods();
            for (int i = 0; i < cms.length; i++) {
                Method m = cms[i];
                if (m.getName().equals("g") && m.getParameterTypes().length == 0
                        && boolean.class.equals(m.getReturnType())) {
                    m.setAccessible(true);
                    m.invoke(ctrl);
                    return true; // consumed even at the limit so DPAD cannot move focus
                }
            }
            return false;
        } catch (Throwable ignored) {
            return false;
        }
    }

    public static boolean seekBy(Activity act, int deltaMs) {
        Object core = null;
        try {
            List<View> views = collectViews(act);
            core = findCoreInViews(views);
            if (core == null) core = findCoreInActivity(act);
            if (core == null) return false;
            Method curM = core.getClass().getMethod("getCurrentPosition");
            Method durM = core.getClass().getMethod("getDuration");
            Method seekM = core.getClass().getMethod("seekTo", int.class);
            int cur = ((Integer) curM.invoke(core)).intValue();
            int dur = ((Integer) durM.invoke(core)).intValue();
            int target = cur + deltaMs;
            if (target < 0) target = 0;
            if (dur > 0 && target > dur) target = dur;
            seekM.invoke(core, Integer.valueOf(target));
            return true;
        } catch (Throwable ignored) {
            return false;
        }
    }

    private static Object findCoreInViews(List<View> views) {
        for (int i = 0; i < views.size(); i++) {
            Object found = findFieldOfType(views.get(i), CORE_IFACE);
            if (found != null) return found;
        }
        return null;
    }

    private static Object findCoreInActivity(Activity act) {
        Object found = findFieldOfType(act, CORE_IFACE);
        if (found != null) return found;
        Object container = findFieldOfType(act, CONTAINER_IFACE);
        if (container != null) {
            try {
                Method m = container.getClass().getMethod("getPlayerCoreService");
                return m.invoke(container);
            } catch (Throwable ignored) {
            }
        }
        return null;
    }

    private static Object findFieldOfType(Object obj, String typeName) {
        if (obj == null) return null;
        Class<?> c = obj.getClass();
        while (c != null && c != Object.class) {
            Field[] fields = c.getDeclaredFields();
            for (int i = 0; i < fields.length; i++) {
                Field f = fields[i];
                if (typeName.equals(f.getType().getName())) {
                    try {
                        f.setAccessible(true);
                        Object v = f.get(obj);
                        if (v != null) return v;
                    } catch (Throwable ignored) {
                    }
                }
            }
            c = c.getSuperclass();
        }
        return null;
    }

    private static List<View> collectViews(Activity act) {
        List<View> out = new ArrayList<View>();
        try {
            View decor = act.getWindow().getDecorView();
            if (decor != null) walk(decor, out);
        } catch (Throwable ignored) {
        }
        return out;
    }

    private static void walk(View v, List<View> out) {
        if (v == null) return;
        out.add(v);
        if (v instanceof ViewGroup) {
            ViewGroup g = (ViewGroup) v;
            for (int i = 0; i < g.getChildCount(); i++) {
                walk(g.getChildAt(i), out);
            }
        }
    }

    private static String entryName(View v) {
        try {
            int id = v.getId();
            if (id <= 0) return null;
            return v.getResources().getResourceEntryName(id);
        } catch (Throwable ignored) {
            return null;
        }
    }

    private static boolean matches(View v, String[] ids, String[] classes) {
        String name = entryName(v);
        if (name != null && ids != null) {
            for (int i = 0; i < ids.length; i++) {
                if (name.equals(ids[i])) return true;
            }
        }
        String cn = v.getClass().getSimpleName();
        if (classes != null) {
            for (int i = 0; i < classes.length; i++) {
                if (cn.equals(classes[i])) return true;
            }
        }
        return false;
    }

    private static View findVisible(List<View> views, String[] ids, String[] classes) {
        for (int i = 0; i < views.size(); i++) {
            View v = views.get(i);
            if (matches(v, ids, classes) && v.isShown()) return v;
        }
        return null;
    }

    private static View findAny(List<View> views, String[] ids, String[] classes) {
        for (int i = 0; i < views.size(); i++) {
            View v = views.get(i);
            if (matches(v, ids, classes)) return v;
        }
        return null;
    }
}
