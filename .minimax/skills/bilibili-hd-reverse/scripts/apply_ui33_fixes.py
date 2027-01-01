#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui33: 横屏右滑收起简介卡片（抽屉进入「伪全屏」）后，右下角全屏按钮应显示「收起 / 切回半屏」图标，点击后恢复简介卡片。

背景 / 回归原因：
  - ui16 曾把面板切换委托给原生屏幕状态仓库 screenstate/d 的 e()（全屏）/ g()（半屏），
    原生状态变化会同时切换全屏/半屏控制条，右下角按钮即显示 bbplayer_fullscreen_half（收起）。
  - ui26 为恢复顺滑抽屉动画回退到 translationX-only 的 HDPanelAnimator（不再调 repo.e()/g()），
    但面板收起后 App 的 ScreenState 仍是「半屏」，半屏控制条里的 GeminiPlayerFullscreenWidget
    (id gemini_halfscreen_expand) 仍显示「进入全屏」图标，点击还会走原生全屏（repo.e()）而不是恢复面板。

修复（不调原生 repo，避免 300~400ms 主线程阻塞；不触发布局，只改图标与点击分发）：
  1) HDPlayerPortraitHelper.java（ui26 之后补丁，幂等）：
     - isDrawerPseudoFullscreen(activity)：横屏 + 非原生全屏(repo isFullscreen=false) + 简介面板被抽屉隐藏
       （content_container GONE；或抽屉正朝收起动画中）；
     - onDrawerFullscreenButtonClick(widget)：伪全屏时点击右下角按钮 = HDPanelAnimator.setCollapsed(false)
       把简介卡片滑回来，并消费该次点击（不进入原生全屏）；
     - onFullscreenWidgetIcon(widget)：伪全屏时把按钮图标换成 ic_player_fullscreen_switch_halfscreen
       (0x7f08103d，与原生全屏控制条右下角同款)；
     - onDrawerPanelState(activity, collapsed)：抽屉到达稳定态时刷新图标（收起→换收起图标；展开→反射调控件
       自带 b2() 按横/竖视频恢复原生展开图标）。
  2) HDPanelAnimator.java（ui26 之后补丁，幂等）：记录当前 Activity；新增 isCollapsingDrawer()；
     applyStable() 末尾回调 HDPlayerPortraitHelper.onDrawerPanelState(...)。
  3) GeminiPlayerFullscreenWidget.smali：
     - b2() 末尾（原生图标设置之后）调用 HDPlayerPortraitHelper.onFullscreenWidgetIcon(p0)（控件每次激活
       onWidgetActive 都会重走 b2()，保证控制条再次显示时图标仍是「收起」）；
     - onClick() 开头调用 HDPlayerPortraitHelper.onDrawerFullscreenButtonClick(p0)，返回 true 直接 return。

幂等：按标记 hdUi33DrawerFullscreenIcon 判断；首次运行备份到 work/orig_ui33_backup/。
注意：ui26 每次运行都会整文件重写 HDPanelAnimator.java / HDPlayerPortraitHelper.java（模板不含本补丁），
      因此本脚本必须在 reproduce_all.sh 的 ui26 之后执行（ui27 → … → ui33）。
"""
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'work', 'apktool-out')
BACKUP = os.path.join(ROOT, 'work', 'orig_ui33_backup')
PREFIX = '[ui33] '
MARK = 'hdUi33DrawerFullscreenIcon'

HELPER_REL = 'scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java'
PANEL_REL = 'scripts/java/com/bilibili/ship/theseus/hd/detail/HDPanelAnimator.java'
WIDGET_REL = 'smali_classes23/com/bilibili/app/gemini/player/widget/story/GeminiPlayerFullscreenWidget.smali'


def backup(path, name):
    dst = os.path.join(BACKUP, name)
    if not os.path.exists(dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(path, dst)


def patch_text(path, name, pairs, label, backup_name=None):
    if not os.path.exists(path):
        raise SystemExit(PREFIX + 'FAIL missing ' + path)
    txt = open(path, encoding='utf-8').read()
    if MARK in txt:
        print(PREFIX + 'SKIP ' + label + ' already applied')
        return
    for aname, old, new in pairs:
        n = txt.count(old)
        if n != 1:
            raise SystemExit('%sFAIL %s anchor %s count=%d (expected 1)' % (PREFIX, label, aname, n))
        txt = txt.replace(old, new, 1)
    if MARK not in txt:
        raise SystemExit(PREFIX + 'FAIL marker missing after ' + label)
    backup(path, backup_name or os.path.basename(path))
    open(path, 'w', encoding='utf-8', newline='\n').write(txt)
    print(PREFIX + 'APPLIED ' + label)


# ------------------------------------------------------------------ 1. HDPlayerPortraitHelper.java
HELPER_ANCHOR = '''    private static Activity findActivity(Context ctx) {'''

HELPER_BLOCK = '''    // ---- hdUi33DrawerFullscreenIcon: 抽屉收起简介卡片后的「伪全屏」按钮/图标同步 ----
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
            if (a == null || !isDrawerPseudoFullscreen(a)) {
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
            if (activity == null || isActivityPortraitLocal(activity)) {
                return;
            }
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

    private static Activity findActivity(Context ctx) {'''

# ------------------------------------------------------------------ 2. HDPanelAnimator.java
PANEL_SETCOL_OLD = '''    public static void setCollapsed(Activity activity, boolean collapse) {
        if (activity == null) {
            return;
        }'''
PANEL_SETCOL_NEW = '''    private static WeakReference<Activity> sDrawerAct; // hdUi33DrawerFullscreenIcon: activity for button icon sync

    public static void setCollapsed(Activity activity, boolean collapse) {
        if (activity == null) {
            return;
        }
        sDrawerAct = new WeakReference<Activity>(activity);'''

PANEL_RUN_OLD = '''    private static void cancelRunning() {'''
PANEL_RUN_NEW = '''    /** hdUi33DrawerFullscreenIcon: true while the drawer is animating towards the collapsed state. */
    public static boolean isCollapsingDrawer() {
        return sAnimator != null && sTargetCollapsed;
    }

    private static void cancelRunning() {'''

PANEL_STABLE_OLD = '''        resolveLp(coord, lp);
        coord.setLayoutParams(lp);
        coord.requestLayout();
        content.requestLayout();
    }'''
PANEL_STABLE_NEW = '''        resolveLp(coord, lp);
        coord.setLayoutParams(lp);
        coord.requestLayout();
        content.requestLayout();
        // hdUi33DrawerFullscreenIcon: keep the bottom-right fullscreen button in sync with the drawer state
        try {
            Activity act = sDrawerAct != null ? sDrawerAct.get() : null;
            if (act != null) {
                tv.danmaku.bilibilihd.ui.HDPlayerPortraitHelper.onDrawerPanelState(act, collapse);
            }
        } catch (Throwable ignored) {
        }
    }'''

# ------------------------------------------------------------------ 3. GeminiPlayerFullscreenWidget.smali
WIDGET_B2_OLD = '''    .line 61
    .line 62
    invoke-direct {p0}, Lcom/bilibili/app/gemini/player/widget/story/GeminiPlayerFullscreenWidget;->X1()V

    .line 63
    .line 64
    .line 65
    :cond_4
    return-void
.end method'''
WIDGET_B2_NEW = '''    .line 61
    .line 62
    invoke-direct {p0}, Lcom/bilibili/app/gemini/player/widget/story/GeminiPlayerFullscreenWidget;->X1()V

    .line 63
    .line 64
    .line 65
    :cond_4
    # hdUi33DrawerFullscreenIcon: 抽屉收起（伪全屏）时右下角按钮改显「切回半屏/收起」图标

    invoke-static {p0}, Ltv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper;->onFullscreenWidgetIcon(Landroid/view/View;)V

    return-void
.end method'''

WIDGET_CLICK_OLD = '''.method public onClick(Landroid/view/View;)V
    .locals 8
    .param p1    # Landroid/view/View;
        .annotation build Lorg/jetbrains/annotations/Nullable;
        .end annotation
    .end param

    .line 1
    invoke-direct {p0}, Lcom/bilibili/app/gemini/player/widget/story/GeminiPlayerFullscreenWidget;->Z1()Z'''
WIDGET_CLICK_NEW = '''.method public onClick(Landroid/view/View;)V
    .locals 8
    .param p1    # Landroid/view/View;
        .annotation build Lorg/jetbrains/annotations/Nullable;
        .end annotation
    .end param

    # hdUi33DrawerFullscreenIcon: 抽屉收起（伪全屏）时点击右下角按钮 = 收起/恢复简介卡片，不进入原生全屏

    invoke-static {p0}, Ltv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper;->onDrawerFullscreenButtonClick(Landroid/view/View;)Z

    move-result v0

    if-eqz v0, :cond_ui33_fc_continue

    return-void

    :cond_ui33_fc_continue

    .line 1
    invoke-direct {p0}, Lcom/bilibili/app/gemini/player/widget/story/GeminiPlayerFullscreenWidget;->Z1()Z'''


def main():
    patch_text(
        os.path.join(ROOT, HELPER_REL),
        'HDPlayerPortraitHelper.java',
        [('findActivity', HELPER_ANCHOR, HELPER_BLOCK)],
        'player helper drawer pseudo-fullscreen icon + click',
    )
    patch_text(
        os.path.join(ROOT, PANEL_REL),
        'HDPanelAnimator.java',
        [
            ('setCollapsed head', PANEL_SETCOL_OLD, PANEL_SETCOL_NEW),
            ('cancelRunning', PANEL_RUN_OLD, PANEL_RUN_NEW),
            ('applyStable tail', PANEL_STABLE_OLD, PANEL_STABLE_NEW),
        ],
        'panel animator syncs button icon on stable state',
    )
    patch_text(
        os.path.join(OUT, WIDGET_REL),
        'GeminiPlayerFullscreenWidget.smali',
        [
            ('b2 tail', WIDGET_B2_OLD, WIDGET_B2_NEW),
            ('onClick head', WIDGET_CLICK_OLD, WIDGET_CLICK_NEW),
        ],
        'fullscreen widget icon + click hooks',
        backup_name='GeminiPlayerFullscreenWidget.smali',
    )


if __name__ == '__main__':
    main()
