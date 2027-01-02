#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui36: 横屏半屏（简介展开 / 抽屉收起伪全屏）底部控制条加上清晰度切换入口。

现象：横屏播放页只有点右下角全屏 icon 进入原生全屏后，底部控制条才有清晰度控件（TheseusPlayerQualitySwitchWidget，
显示 4K/1080P，点击弹出原生清晰度列表）；横屏正常半屏以及右滑收起简介卡片的「伪全屏」底部都只有倍速控件，没有清晰度入口。

实现：
  1) 新增 Java helper scripts/java/tv/danmaku/bilibilihd/ui/HDDrawerQualityHelper.java（编译进 classes25.dex）：
     - 通过运行时 BFS 找到 Theseus 统一播放器的 widget 工厂（com.bilibili.app.gemini.player.widget.a 且其内部
       builder 为 ControlContainerSetup$b；页面里另一个 oldway builder 对 uh.a 返回 null，必须按 builder 过滤）；
     - 调用 factory.a(Class.forName("uh.a"), ControlContainerType.HALF_SCREEN) 创建原生 TheseusPlayerQualitySwitchWidget；
     - 从 ControlContainer 视图（0x7f090959）字段 a 取 PlayerContainer，用 wz2.a.b(widget, playerContainer) 注入
       @InjectPlayerService 字段（等价于原生控件激活前注入），再调用 onWidgetActive()；
     - 插入半屏控制条 right_bottom_widget_group（0x7f092e13，倍速右侧 / 全屏按钮左侧）；
     - 全局布局监听按「横屏 && 非原生全屏」同步控件增减，覆盖简介展开、抽屉收起伪全屏、退出原生全屏、旋转等状态；
     - 玩家控制组件晚于 Activity 启动创建时做几次短延迟重试（250/600/1200/2500ms）。
  2) HDPlayerPortraitHelper.java 三个已有 hook 调用 HDDrawerQualityHelper.sync(...)：
     - onFullscreenWidgetIcon -> sync(a, true)（helper 内部排除竖屏/原生全屏）；
     - onDrawerPanelState -> 竖屏 sync(false)，横屏 sync(true)；
     - onScreenStateFullscreen(true) -> sync(false)（原生全屏由原生全屏控制条的清晰度控件接管）。

幂等：按标记 hdUi36DrawerQualitySwitch 检测；首次修改前备份到 work/orig_ui36_backup/。
注意：ui26 会整文件重写 HDPlayerPortraitHelper.java、ui33 会加入抽屉伪全屏 hook，因此本脚本必须在 ui33/ui34 之后执行。
"""
import io
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HELPER_REL = 'scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java'
QUALITY_REL = 'scripts/java/tv/danmaku/bilibilihd/ui/HDDrawerQualityHelper.java'
HELPER = os.path.join(ROOT, HELPER_REL)
QUALITY = os.path.join(ROOT, QUALITY_REL)
BACKUP = os.path.join(ROOT, 'work', 'orig_ui36_backup')
MARK = 'hdUi36DrawerQualitySwitch'
PREFIX = '[ui36] '

OLD_FULLSCREEN = '''        if (fullscreen) {
            sPanelRevealPending = false;
            return;
        }'''

NEW_FULLSCREEN = '''        if (fullscreen) {
            sPanelRevealPending = false;
            // hdUi36DrawerQualitySwitch: native fullscreen has its own quality switch; drop our drawer one
            Activity fsAct = sPlayerActivity != null ? sPlayerActivity.get() : null;
            if (fsAct == null && sActivity != null) {
                fsAct = sActivity.get();
            }
            HDDrawerQualityHelper.sync(fsAct, false);
            return;
        }'''

OLD_ICON = '''    public static void onFullscreenWidgetIcon(View widget) {
        try {
            if (widget == null || !(widget instanceof android.widget.ImageView)) {
                return;
            }
            Activity a = findActivity(widget.getContext());
            if (a == null || !isDrawerPseudoFullscreen(a)) {
                return;
            }
            android.graphics.drawable.Drawable d = a.getDrawable(DRAWABLE_FULLSCREEN_SWITCH_HALF);'''

NEW_ICON = '''    public static void onFullscreenWidgetIcon(View widget) {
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
            android.graphics.drawable.Drawable d = a.getDrawable(DRAWABLE_FULLSCREEN_SWITCH_HALF);'''

OLD_PANEL = '''    public static void onDrawerPanelState(Activity activity, boolean collapsed) {
        try {
            if (activity == null || isActivityPortraitLocal(activity)) {
                return;
            }
            View w = activity.findViewById(ID_HALFSCREEN_EXPAND);'''

NEW_PANEL = '''    public static void onDrawerPanelState(Activity activity, boolean collapsed) {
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
            View w = activity.findViewById(ID_HALFSCREEN_EXPAND);'''


def main():
    if not os.path.exists(QUALITY):
        raise SystemExit(PREFIX + 'FAIL missing ' + QUALITY_REL)
    qtxt = io.open(QUALITY, encoding='utf-8').read()
    if MARK not in qtxt:
        raise SystemExit(PREFIX + 'FAIL ' + QUALITY_REL + ' missing marker ' + MARK)
    if not os.path.exists(HELPER):
        raise SystemExit(PREFIX + 'FAIL missing ' + HELPER_REL)
    txt = io.open(HELPER, encoding='utf-8').read()
    if MARK in txt:
        print(PREFIX + 'SKIP half-screen quality switch hooks already applied')
        return
    for name, old, new in (
        ('onScreenStateFullscreen', OLD_FULLSCREEN, NEW_FULLSCREEN),
        ('onFullscreenWidgetIcon', OLD_ICON, NEW_ICON),
        ('onDrawerPanelState', OLD_PANEL, NEW_PANEL),
    ):
        n = txt.count(old)
        if n != 1:
            raise SystemExit('%sFAIL anchor %s count=%d (expected 1)' % (PREFIX, name, n))
        txt = txt.replace(old, new, 1)
    if MARK not in txt:
        raise SystemExit(PREFIX + 'FAIL marker missing after patch')
    if not os.path.exists(os.path.join(BACKUP, 'HDPlayerPortraitHelper.java')):
        os.makedirs(BACKUP, exist_ok=True)
        shutil.copy2(HELPER, os.path.join(BACKUP, 'HDPlayerPortraitHelper.java'))
    io.open(HELPER, 'w', encoding='utf-8', newline='\n').write(txt)
    print(PREFIX + 'APPLIED landscape half-screen quality switch hooks (HDDrawerQualityHelper)')


if __name__ == '__main__':
    main()
