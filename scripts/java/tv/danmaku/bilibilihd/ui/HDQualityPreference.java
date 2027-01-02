package tv.danmaku.bilibilihd.ui;

/**
 * ui35 - remember the quality the user picked last time.
 *
 * The app stores the manual quality choice in the player setting service
 * (pref_player_mediaSource_quality_wifi_key) and turns the automatic quality
 * switch off.  The app classes are not on the helper build classpath, so the
 * player setting helper is reached through reflection.
 */
public final class HDQualityPreference {
    private HDQualityPreference() {}

    private static final String HELPER = "com.bilibili.playerbizcommon.utils.PlayerSettingHelper";

    /** The quality the user picked explicitly, or 0 when there is none. */
    public static int explicitQuality() {
        try {
            Class<?> c = Class.forName(HELPER);
            boolean auto = (Boolean) c.getMethod("isQualityAutoSwitch").invoke(null);
            if (auto) {
                return 0;
            }
            Object instance = c.getField("INSTANCE").get(null);
            int saved = (Integer) c.getMethod("getSettingsQuality").invoke(instance);
            return saved > 0 ? saved : 0;
        } catch (Throwable t) {
            return 0;
        }
    }

    /**
     * Keeps the per item "running quality" from capping the initial quality when the
     * user made an explicit choice; otherwise the original value is returned.
     */
    public static int applyInitialCap(int itemQuality) {
        return explicitQuality() > 0 ? Integer.MAX_VALUE : itemQuality;
    }
}
