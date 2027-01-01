package tv.danmaku.bilibilihd.ui;

import android.content.Context;
import android.content.SharedPreferences;

/**
 * ui30: make the app's dark mode follow the system by default.
 *
 * The stock app keeps the "深色跟随系统" switch in DistributionSettings
 * (nightSettingsConfig.isNightFollowSystem). Its code default is false, it is also pushed back
 * as false by the online distribution config, so a fresh install ends up with follow-system off.
 *
 * This helper keeps the switch state in a local SharedPreferences file instead:
 *  - no explicit user choice yet -> true (follow system);
 *  - every write of MultipleThemeUtils.setNightFollowSystem(ctx, value) (the dark-mode settings
 *    page switches and the theme-store / mine moon-icon toggles) is mirrored here through
 *    rememberFollowSystem(), so an explicit user choice still sticks.
 */
public final class HDNightModeHelper {

    private static final String PREF = "hd_night_mode_prefs";
    private static final String KEY_FOLLOW_SYSTEM = "follow_system";

    private HDNightModeHelper() {
    }

    /** True unless the user explicitly turned "深色跟随系统" off. */
    public static boolean isFollowSystem(Context ctx) {
        try {
            SharedPreferences sp = ctx.getApplicationContext()
                    .getSharedPreferences(PREF, Context.MODE_PRIVATE);
            return sp.getBoolean(KEY_FOLLOW_SYSTEM, true);
        } catch (Throwable ignored) {
            return true;
        }
    }

    /** Mirrors an explicit follow-system write (settings switches / theme toggles) into local prefs. */
    public static void rememberFollowSystem(Context ctx, boolean value) {
        try {
            SharedPreferences sp = ctx.getApplicationContext()
                    .getSharedPreferences(PREF, Context.MODE_PRIVATE);
            sp.edit().putBoolean(KEY_FOLLOW_SYSTEM, value).apply();
            HDResponsiveUi.dbg("night follow system -> " + value);
        } catch (Throwable ignored) {
        }
    }
}
