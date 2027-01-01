package tv.danmaku.bilibilihd.ui;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.Application;
import android.content.Context;
import android.content.ContextWrapper;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.res.Configuration;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * ui28: multi-account switcher for the HD app.
 *
 * The bundled passport library (com.bilibili.lib.accounts.*) already stores every logged-in
 * account (fetchAvailableAccounts() -> mid list, tokens kept per mid, ACCOUNT_SWITCH topic) and
 * exposes the phone app's switch API (/x/passport-login/account/switch via
 * com.bilibili.lib.accounts.c.switchAccount), but the HD UI never exposes it. This helper adds a
 * "切换账号" row to the mine page (HdHomeUserCenterFragment) and a simple dialog listing saved
 * accounts (name + UID + current tag), tap to switch, plus "登录其他账号" which opens the
 * existing LoginActivityV2 to log in an additional account (the old account stays stored).
 *
 * All app types are accessed via reflection so this class only depends on the Android SDK.
 */
public final class HDAccountSwitchHelper {

    private static final int ID_MINE_RECYCLE = 0x7f091445;
    private static final String TAG_ROW = "hd_account_switch_row";
    private static final String CLS_ACCOUNTS = "com.bilibili.lib.accounts.BiliAccounts";
    private static final String CLS_REPO = "com.bilibili.lib.accounts.c";
    private static final String CLS_CONT = "kotlin.coroutines.Continuation";
    private static final String CLS_RESULT_KT = "kotlin.ResultKt";
    private static final String CLS_INTRINSICS_KT = "kotlin.coroutines.intrinsics.IntrinsicsKt";
    private static final String CLS_EMPTY_CTX = "kotlin.coroutines.EmptyCoroutineContext";
    private static final String CLS_LOGIN = "tv.danmaku.bili.ui.loginv2.LoginActivityV2";

    private static final Handler MAIN = new Handler(Looper.getMainLooper());

    private HDAccountSwitchHelper() {
    }

    /** Hooked from HdHomeUserCenterFragment.onViewCreated(fragment, view). */
    public static void attach(Object fragment, View root) {
        try {
            if (root == null) {
                return;
            }
            Activity act = findActivity(root.getContext());
            if (act == null || act.isFinishing()) {
                return;
            }
            if (root.findViewWithTag(TAG_ROW) != null) {
                return;
            }
            View recycle = root.findViewById(ID_MINE_RECYCLE);
            if (recycle == null || !(recycle.getParent() instanceof ViewGroup)) {
                return;
            }
            ViewGroup parent = (ViewGroup) recycle.getParent();
            if (!(parent instanceof LinearLayout)) {
                return;
            }
            final Activity activity = act;
            boolean hdNight = false;
            try {
                int hdUiMode = activity.getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK;
                hdNight = (hdUiMode == Configuration.UI_MODE_NIGHT_YES);
            } catch (Throwable ignored) {
            }
            TextView row = buildRow(activity, "切换账号  ›", hdNight ? 0xFFEEF3FA : 0xFF212121);
            row.setTag(TAG_ROW);
            row.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    try {
                        showDialog(activity);
                    } catch (Throwable t) {
                        toast(activity, "打开切换账号失败: " + t);
                    }
                }
            });
            int idx = parent.indexOfChild(recycle);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            if (idx >= 0) {
                parent.addView(row, idx, lp);
            } else {
                parent.addView(row, lp);
            }
        } catch (Throwable t) {
            HDResponsiveUi.dbg("account switch attach failed: " + t);
        }
    }

    /**
     * Hooked from the settings page's bottom account item (formerly "退出登录"):
     * opens the same account switch dialog instead of logging out directly.
     */
    public static boolean settingsClick(Object fragment, Object activity, Object pref) {
        try {
            Activity act = null;
            if (activity instanceof Activity) {
                act = (Activity) activity;
            } else if (activity instanceof Context) {
                act = findActivity((Context) activity);
            }
            if (act != null && !act.isFinishing()) {
                showDialog(act);
            }
        } catch (Throwable t) {
            HDResponsiveUi.dbg("account switch from settings failed: " + t);
        }
        return true;
    }

    // ------------------------------------------------------------------ dialog

    private static void showDialog(final Activity act) {
        final List<Long> mids = fetchMids(act);
        final long current = currentMid(act);
        HDResponsiveUi.dbg("account switch dialog mids=" + mids + " current=" + current);

        final LinearLayout box = new LinearLayout(act);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = dp(act, 8);
        box.setPadding(pad, pad, pad, pad);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(0xFFFFFFFF);
        bg.setCornerRadius(dp(act, 14));
        box.setBackground(bg);

        TextView title = new TextView(act);
        title.setText("切换账号");
        title.setTextSize(17f);
        title.setTextColor(0xFF212121);
        title.setPadding(dp(act, 16), dp(act, 12), dp(act, 16), dp(act, 6));
        box.addView(title);

        TextView hint = new TextView(act);
        hint.setText("点右侧「切换」切换账号，或点下方登录新账号");
        hint.setTextSize(12f);
        hint.setTextColor(0xFF999999);
        hint.setPadding(dp(act, 16), 0, dp(act, 16), dp(act, 8));
        box.addView(hint);

        final Map<Long, TextView> rows = new LinkedHashMap<Long, TextView>();
        if (mids.isEmpty()) {
            TextView empty = new TextView(act);
            empty.setText("暂无已保存的账号，请先登录");
            empty.setTextSize(14f);
            empty.setTextColor(0xFF888888);
            empty.setPadding(dp(act, 16), dp(act, 10), dp(act, 16), dp(act, 10));
            box.addView(empty);
        }
        final AlertDialog dialog = new AlertDialog.Builder(act).setView(box).create();
        for (int i = 0; i < mids.size(); i++) {
            final long mid = mids.get(i).longValue();
            final boolean isCurrent = (mid == current);
            final TextView label = new TextView(act);
            label.setText(accountLabel(mid, null));
            label.setTextSize(15f);
            label.setTextColor(0xFF212121);
            label.setSingleLine(true);
            label.setEllipsize(android.text.TextUtils.TruncateAt.END);
            rows.put(Long.valueOf(mid), label);

            LinearLayout rowBox = new LinearLayout(act);
            rowBox.setOrientation(LinearLayout.HORIZONTAL);
            rowBox.setGravity(Gravity.CENTER_VERTICAL);
            rowBox.setPadding(dp(act, 16), dp(act, 8), dp(act, 12), dp(act, 8));
            rowBox.addView(label, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

            TextView action = new TextView(act);
            action.setTextSize(14f);
            action.setGravity(Gravity.CENTER);
            action.setPadding(dp(act, 14), dp(act, 6), dp(act, 14), dp(act, 6));
            if (isCurrent) {
                action.setText("当前");
                action.setTextColor(0xFF999999);
                GradientDrawable g = new GradientDrawable();
                g.setColor(0xFFF2F2F2);
                g.setCornerRadius(dp(act, 14));
                action.setBackground(g);
            } else {
                action.setText("切换");
                action.setTextColor(0xFF00A1D6);
                GradientDrawable g = new GradientDrawable();
                g.setColor(0xFFE6F7FD);
                g.setCornerRadius(dp(act, 14));
                action.setBackground(g);
                action.setClickable(true);
                action.setFocusable(true);
                final String labelText = accountLabel(mid, null);
                View.OnClickListener doSwitch = new View.OnClickListener() {
                    @Override
                    public void onClick(View v) {
                        try {
                            dialog.dismiss();
                        } catch (Throwable ignored) {
                        }
                        switchAccount(act, mid, labelText);
                    }
                };
                action.setOnClickListener(doSwitch);
                rowBox.setOnClickListener(doSwitch);
                rowBox.setClickable(true);
                int sbg = selectableBackground(act);
                if (sbg != 0) {
                    rowBox.setBackgroundResource(sbg);
                }
            }
            rowBox.addView(action, new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
            box.addView(rowBox);
        }

        final TextView add = buildRow(act, "＋ 登录其他账号", 0xFF00A1D6);
        add.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                try {
                    dialog.dismiss();
                } catch (Throwable ignored) {
                }
                launchLogin(act);
            }
        });
        box.addView(add);

        final TextView logoutRow = buildRow(act, "退出当前账号", 0xFF999999);
        logoutRow.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                try {
                    dialog.dismiss();
                } catch (Throwable ignored) {
                }
                confirmLogout(act);
            }
        });
        box.addView(logoutRow);

        dialog.show();

        // Fetch nicknames of saved accounts asynchronously (network); update labels in place.
        if (!mids.isEmpty()) {
            final List<Long> midsCopy = new ArrayList<Long>(mids);
            Thread t = new Thread(new Runnable() {
                @Override
                public void run() {
                    final Map<Long, String> names = fetchNames(act, midsCopy);
                    if (names == null || names.isEmpty()) {
                        return;
                    }
                    MAIN.post(new Runnable() {
                        @Override
                        public void run() {
                            for (Map.Entry<Long, TextView> e : rows.entrySet()) {
                                String name = names.get(e.getKey());
                                if (name != null && name.length() > 0) {
                                    e.getValue().setText(accountLabel(e.getKey().longValue(), name));
                                }
                            }
                        }
                    });
                }
            }, "hd-acc-info");
            t.start();
        }
    }

    // ------------------------------------------------------------------ logout

    private static boolean isLogin(Context ctx) {
        try {
            Object acc = accounts(ctx);
            Object v = acc.getClass().getMethod("isLogin").invoke(acc);
            return (v instanceof Boolean) && ((Boolean) v).booleanValue();
        } catch (Throwable ignored) {
        }
        return false;
    }

    private static void confirmLogout(final Activity act) {
        if (!isLogin(act)) {
            toast(act, "当前未登录");
            return;
        }
        new AlertDialog.Builder(act)
                .setTitle("退出登录")
                .setMessage("确定要退出当前账号吗？")
                .setNegativeButton("取消", null)
                .setPositiveButton("退出登录", new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface d, int which) {
                        doLogout(act);
                    }
                })
                .show();
    }

    private static void doLogout(final Activity act) {
        try {
            Object acc = accounts(act);
            acc.getClass().getMethod("logoutByUser").invoke(acc);
            toast(act, "已退出登录");
            HDResponsiveUi.dbg("account logout ok");
        } catch (Throwable t) {
            Throwable c = (t instanceof InvocationTargetException && ((InvocationTargetException) t).getCause() != null)
                    ? ((InvocationTargetException) t).getCause() : t;
            toast(act, "退出登录失败：" + c);
            HDResponsiveUi.dbg("account logout failed " + c);
        }
    }

    private static TextView buildRow(Context ctx, String text, int color) {
        TextView row = new TextView(ctx);
        row.setText(text);
        row.setTextSize(15f);
        row.setTextColor(color);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setSingleLine(true);
        row.setClickable(true);
        row.setFocusable(true);
        int h = dp(ctx, 18);
        int v = dp(ctx, 14);
        row.setPadding(h, v, h, v);
        int sbg = selectableBackground(ctx);
        if (sbg != 0) {
            row.setBackgroundResource(sbg);
        }
        return row;
    }

    private static int selectableBackground(Context ctx) {
        try {
            TypedValue tv = new TypedValue();
            if (ctx.getTheme().resolveAttribute(android.R.attr.selectableItemBackground, tv, true)
                    && tv.resourceId != 0) {
                return tv.resourceId;
            }
        } catch (Throwable ignored) {
        }
        return 0;
    }

    private static String accountLabel(long mid, String name) {
        if (name != null && name.length() > 0) {
            return name + "（UID " + mid + "）";
        }
        return "UID " + mid;
    }

    // ------------------------------------------------------------------ account data (reflection)

    private static Object accounts(Context ctx) throws Exception {
        Class<?> cls = Class.forName(CLS_ACCOUNTS);
        return cls.getMethod("get", Context.class).invoke(null, ctx);
    }

    private static List<Long> fetchMids(Context ctx) {
        List<Long> out = new ArrayList<Long>();
        try {
            Object acc = accounts(ctx);
            Object v = acc.getClass().getMethod("fetchAvailableAccounts").invoke(acc);
            if (v instanceof List) {
                for (Object o : (List<?>) v) {
                    if (o instanceof Long) {
                        out.add((Long) o);
                    }
                }
            }
        } catch (Throwable t) {
            HDResponsiveUi.dbg("fetchAvailableAccounts failed: " + t);
        }
        return out;
    }

    private static long currentMid(Context ctx) {
        try {
            Object acc = accounts(ctx);
            Object v = acc.getClass().getMethod("mid").invoke(acc);
            if (v instanceof Long) {
                return ((Long) v).longValue();
            }
        } catch (Throwable ignored) {
        }
        return -1L;
    }

    private static Map<Long, String> fetchNames(Context ctx, List<Long> mids) {
        Map<Long, String> out = new LinkedHashMap<Long, String>();
        try {
            Object acc = accounts(ctx);
            Object res = acc.getClass().getMethod("requestAccountInfos", List.class)
                    .invoke(acc, new ArrayList<Long>(mids));
            if (res == null) {
                return out;
            }
            Object infos = res.getClass().getMethod("getInfos").invoke(res);
            if (!(infos instanceof List)) {
                return out;
            }
            for (Object item : (List<?>) infos) {
                if (item == null) {
                    continue;
                }
                try {
                    Object midObj = item.getClass().getMethod("getMid").invoke(item);
                    Object nameObj = item.getClass().getMethod("getName").invoke(item);
                    if (midObj instanceof Long && nameObj instanceof String) {
                        out.put((Long) midObj, (String) nameObj);
                    }
                } catch (Throwable ignored) {
                }
            }
        } catch (Throwable t) {
            HDResponsiveUi.dbg("requestAccountInfos failed: " + t);
        }
        return out;
    }

    // ------------------------------------------------------------------ switch / login

    private static void switchAccount(final Activity act, final long mid, final String label) {
        toast(act, "正在切换账号…");
        try {
            Context appCtx = act.getApplicationContext();
            if (!(appCtx instanceof Application)) {
                onSwitchDone(act, label, false, "no application context");
                return;
            }
            final ClassLoader cl = act.getClassLoader();
            Class<?> repoCls = Class.forName(CLS_REPO, false, cl);
            final Object repo = repoCls.getConstructor(Application.class).newInstance((Application) appCtx);
            final Method sw = repoCls.getMethod("switchAccount", long.class, String.class, String.class,
                    String.class, String.class, Class.forName(CLS_CONT, false, cl));
            final Object emptyCtx = Class.forName(CLS_EMPTY_CTX, false, cl).getField("INSTANCE").get(null);
            final Class<?> contIface = Class.forName(CLS_CONT, false, cl);
            Object cont = Proxy.newProxyInstance(cl, new Class<?>[] { contIface }, new InvocationHandler() {
                @Override
                public Object invoke(Object proxy, Method method, Object[] args) {
                    String name = method.getName();
                    if ("getContext".equals(name)) {
                        return emptyCtx;
                    }
                    if ("resumeWith".equals(name)) {
                        Object result = (args != null && args.length > 0) ? args[0] : null;
                        boolean ok = true;
                        String err = null;
                        try {
                            Class<?> rk = Class.forName(CLS_RESULT_KT, false, cl);
                            rk.getMethod("throwOnFailure", Object.class).invoke(null, result);
                        } catch (InvocationTargetException ite) {
                            ok = false;
                            Throwable c = ite.getCause() != null ? ite.getCause() : ite;
                            err = c.getClass().getSimpleName() + ": " + c.getMessage();
                        } catch (Throwable t) {
                            ok = false;
                            err = String.valueOf(t);
                        }
                        final boolean fok = ok;
                        final String ferr = err;
                        MAIN.post(new Runnable() {
                            @Override
                            public void run() {
                                onSwitchDone(act, label, fok, ferr);
                            }
                        });
                        return null;
                    }
                    if ("toString".equals(name)) {
                        return "HDAccountSwitchContinuation";
                    }
                    if ("hashCode".equals(name)) {
                        return Integer.valueOf(System.identityHashCode(proxy));
                    }
                    if ("equals".equals(name)) {
                        return Boolean.valueOf(args != null && args.length > 0 && args[0] == proxy);
                    }
                    return null;
                }
            });
            Object ret;
            try {
                ret = sw.invoke(repo, Long.valueOf(mid), "", "", "", "", cont);
            } catch (InvocationTargetException ite) {
                Throwable c = ite.getCause() != null ? ite.getCause() : ite;
                onSwitchDone(act, label, false, c.getClass().getSimpleName() + ": " + c.getMessage());
                return;
            }
            Object suspended = Class.forName(CLS_INTRINSICS_KT, false, cl)
                    .getMethod("getCOROUTINE_SUSPENDED").invoke(null);
            if (ret != suspended) {
                // completed synchronously (no resumeWith call)
                onSwitchDone(act, label, true, null);
            }
        } catch (Throwable t) {
            onSwitchDone(act, label, false, String.valueOf(t));
        }
    }

    private static void onSwitchDone(Activity act, String label, boolean ok, String err) {
        try {
            Context ctx = act != null ? act.getApplicationContext() : null;
            if (ctx == null && act != null) {
                ctx = act;
            }
            if (ok) {
                toast(ctx, "已切换账号" + (label != null ? "：" + label : ""));
                HDResponsiveUi.dbg("account switch ok " + label);
            } else {
                toast(ctx, "切换失败" + (err != null && err.length() > 0 ? "：" + err : ""));
                HDResponsiveUi.dbg("account switch failed " + err);
            }
        } catch (Throwable ignored) {
        }
    }

    private static void launchLogin(Activity act) {
        // Launch login the same way the mine page's own login button does:
        // BLRouter.routeTo(RouteRequest("activity://main/login/") { scene=main, key_prompt_scene=... }, activity).
        try {
            final ClassLoader cl = act.getClassLoader();
            final Class<?> builderCls = Class.forName("com.bilibili.lib.blrouter.RouteRequest$Builder", false, cl);
            final Object builder = builderCls.getConstructor(String.class).newInstance("activity://main/login/");
            final Class<?> fn1 = Class.forName("kotlin.jvm.functions.Function1", false, cl);
            final Object unit = Class.forName("kotlin.Unit", false, cl).getField("INSTANCE").get(null);
            Object extrasFn = Proxy.newProxyInstance(cl, new Class<?>[] { fn1 }, new InvocationHandler() {
                @Override
                public Object invoke(Object proxy, Method method, Object[] args) {
                    String name = method.getName();
                    if ("invoke".equals(name) && args != null && args.length >= 1 && args[0] != null) {
                        try {
                            Object bundle = args[0];
                            Class<?> mbl = Class.forName("com.bilibili.lib.blrouter.MutableBundleLike", false, cl);
                            Method put = mbl.getMethod("put", String.class, String.class);
                            put.invoke(bundle, "scene", "main");
                            put.invoke(bundle, "key_prompt_scene", "main.my-information.my-login.0.click");
                        } catch (Throwable t) {
                            HDResponsiveUi.dbg("login extras put failed: " + t);
                        }
                        return unit;
                    }
                    if ("toString".equals(name)) {
                        return "hd-login-extras";
                    }
                    if ("hashCode".equals(name)) {
                        return Integer.valueOf(System.identityHashCode(proxy));
                    }
                    if ("equals".equals(name)) {
                        return Boolean.valueOf(args != null && args.length > 0 && args[0] == proxy);
                    }
                    return null;
                }
            });
            builderCls.getMethod("extras", fn1).invoke(builder, extrasFn);
            Object req = builderCls.getMethod("build").invoke(builder);
            Class<?> reqCls = Class.forName("com.bilibili.lib.blrouter.RouteRequest", false, cl);
            Class<?> routerCls = Class.forName("com.bilibili.lib.blrouter.BLRouter", false, cl);
            Method routeTo = null;
            Method[] ms = routerCls.getMethods();
            for (int i = 0; i < ms.length; i++) {
                Method m = ms[i];
                if ("routeTo".equals(m.getName()) && m.getParameterTypes().length == 2
                        && m.getParameterTypes()[0] == reqCls && m.getParameterTypes()[1] == Context.class) {
                    routeTo = m;
                    break;
                }
            }
            if (routeTo != null) {
                Object resp = routeTo.invoke(null, req, act);
                HDResponsiveUi.dbg("login route resp=" + resp);
                return;
            }
        } catch (Throwable t) {
            HDResponsiveUi.dbg("login route failed, fallback: " + t);
        }
        try {
            Intent it = new Intent();
            it.setClassName(act, CLS_LOGIN);
            act.startActivity(it);
        } catch (Throwable t) {
            toast(act, "无法打开登录页: " + t);
        }
    }

    // ------------------------------------------------------------------ utils

    private static Activity findActivity(Context ctx) {
        while (ctx != null) {
            if (ctx instanceof Activity) {
                return (Activity) ctx;
            }
            if (ctx instanceof ContextWrapper) {
                ctx = ((ContextWrapper) ctx).getBaseContext();
            } else {
                return null;
            }
        }
        return null;
    }

    private static int dp(Context ctx, int v) {
        try {
            return Math.round(v * ctx.getResources().getDisplayMetrics().density);
        } catch (Throwable ignored) {
            return v;
        }
    }

    private static void toast(Context ctx, String msg) {
        try {
            if (ctx != null) {
                Toast.makeText(ctx, msg, Toast.LENGTH_SHORT).show();
            }
        } catch (Throwable ignored) {
        }
    }
}
