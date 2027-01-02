package tv.danmaku.bilibilihd.ui;

import android.content.Context;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.List;

/**
 * ui37: keep the native "专栏" (article/column, PageTypes.PAGE_COLUME = 6) tab in search results.
 *
 * The search response (/x/v2/search) currently ships a nav list without the type 6 entry, so the
 * result pager only shows 综合/番剧/直播/用户/影视 even though the app still has the complete native
 * column search implementation (SearchResultColumnFragment, bilibili://search-result/column,
 * PageTypes.PAGE_COLUME = 6, column/api/search/a->b). This helper re-adds the missing NavInfo entry
 * right before BiliMainSearchResultFragment.to() builds the tab pages; everything after that
 * (tab strip, fragment routing, column API, pagination) is the original native code path.
 *
 * Marker: hdUi37SearchColumnTab
 */
public final class HDSearchColumnTabHelper {

    private static final String CLS_NAV_INFO =
            "com.bilibili.search.api.SearchResultAll$NavInfo";
    private static final int TYPE_COLUMN = 6;
    private static final String STR_COLUMN = "search_result_tag_artical";
    private static final String DEFAULT_LABEL = "专栏";

    private HDSearchColumnTabHelper() {
    }

    /**
     * Ensures the nav list of `result` contains the 专栏 (type 6) entry. Idempotent; safe to call
     * repeatedly for the same response.
     */
    public static void ensureColumnTab(Object fragment, Object result) {
        try {
            if (result == null) {
                return;
            }
            Field navField = result.getClass().getField("nav");
            Object navObj = navField.get(result);
            if (!(navObj instanceof List)) {
                return;
            }
            List nav = (List) navObj;
            Class<?> navCls = Class.forName(CLS_NAV_INFO);
            Field typeField = navCls.getField("type");
            for (int i = 0; i < nav.size(); i++) {
                Object item = nav.get(i);
                if (item != null && typeField.getInt(item) == TYPE_COLUMN) {
                    return;
                }
            }
            Object info = navCls.newInstance();
            navCls.getField("name").set(info, resolveLabel(fragment));
            typeField.setInt(info, TYPE_COLUMN);
            navCls.getField("total").setInt(info, 0);
            navCls.getField("pages").setInt(info, 0);
            navCls.getField("show_more").setInt(info, 0);
            nav.add(info);
            dbg("added column tab (type=6) to search nav, size=" + nav.size());
        } catch (Throwable t) {
            dbg("ensureColumnTab failed: " + t);
        }
    }

    private static String resolveLabel(Object fragment) {
        try {
            Object ctx = fragment;
            if (!(ctx instanceof Context) && fragment != null) {
                Method m = fragment.getClass().getMethod("getContext");
                m.setAccessible(true);
                ctx = m.invoke(fragment);
            }
            if (ctx instanceof Context) {
                Context c = (Context) ctx;
                int id = c.getResources().getIdentifier(STR_COLUMN, "string", c.getPackageName());
                if (id != 0) {
                    String s = c.getString(id);
                    if (s != null && s.length() > 0) {
                        return s;
                    }
                }
            }
        } catch (Throwable ignored) {
        }
        return DEFAULT_LABEL;
    }

    private static void dbg(String msg) {
        try {
            HDResponsiveUi.dbg("[ui37] " + msg);
        } catch (Throwable ignored) {
        }
    }
}
