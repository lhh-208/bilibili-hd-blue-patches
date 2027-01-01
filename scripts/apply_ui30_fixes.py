#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui30: 深色模式默认跟随系统 + 开屏夜间背景。

一、默认跟随系统
背景：HD 的「深色设置」页（DarkModeSettingActivity）有「深色跟随系统」「深色模式」两个开关。
跟随系统状态原本存在 DistributionSettings.nightSettingsConfig.isNightFollowSystem：
  - 代码默认 false（settings2.a$d.g(Z)Z 未设置时回退到入参 false；settings2/a.e() 重置默认配置也写 false）；
  - 首次启动的迁移 migration/c$c.d() 在旧 SharedPreferences 键缺失时用默认 false 写入；
  - 更关键的是：联网后服务端下发的 distribution 配置会把 isNightFollowSystem 写回 false，
    即使代码默认改成 true，全新安装联网后「深色跟随系统」又变回关（模拟器实测）。
所以改为本地偏好决定（HDNightModeHelper：hd_night_mode_prefs / follow_system，未选择过默认 true）：
  1) MultipleThemeUtils.isNightFollowSystem(Context) 末尾改为调用 HDNightModeHelper.isFollowSystem(ctx)
     （忽略服务端/默认配置值；SDK<=26 仍返回 false 的分支保留）；
  2) 所有写跟随系统开关的调用点（MultipleThemeUtils.setNightFollowSystem）后面补一句
     HDNightModeHelper.rememberFollowSystem(ctx, value)：深色设置页两个开关、我的页小月亮、
     主题商店/自定义主题选择，共 6 处——用户显式操作仍能持久生效；
  3) 顺带把 settings2.a$d.g(Z)Z 的默认值与 migration/c$c.d() 的迁移默认值仍改为 true（兜底）。

二、开屏夜间背景
layerlist_splash.xml（HDSplash / AppTheme.Splash / AppTheme.HotSplash 的 windowBackground）
是白底 + 底部居中的 ic_logo_default，且没有 drawable-night 变体，夜间开屏仍纯白很亮。
新增 res/drawable-night/layerlist_splash.xml：同样的 layer-list，底色 #17181a（夜间 Wh0）。

幂等：每处按新片段/标记检测；首次改动前备份到 work/orig_ui30_backup/。
"""
import io
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'work', 'apktool-out')
BACKUP = os.path.join(ROOT, 'work', 'orig_ui30_backup')
PREFIX = '[ui30] '

REL_PREF = 'smali_classes23/com/bilibili/app/preferences/settings2/a$d.smali'
REL_MIG = 'smali_classes23/com/bilibili/app/comm/list/common/migration/c$c.smali'
REL_THEME = 'smali_classes7/com/bilibili/lib/ui/util/MultipleThemeUtils.smali'
REL_MAIN = 'smali_classes16/tv/danmaku/bili/MainActivityV2.smali'
REL_MINE = 'smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/HdHomeUserCenterFragment.smali'
REL_COMMON = 'smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/common/HdCommonBaseFragment.smali'
REL_STORE = 'smali_classes16/tv/danmaku/bili/ui/theme/ThemeStoreActivity$l.smali'
REL_DARK = 'smali_classes23/com/bilibili/app/preferences/activity/DarkModeSettingActivity.smali'
REL_SPLASH_NIGHT = 'res/drawable-night/layerlist_splash.xml'

# 开屏页根布局（MainActivityV2 冷启动时显示的 SplashModDownloadFragment 等）背景写死 @color/white，
# 夜间仍是纯白；统一改用 @color/Wh0（日间 #ffffffff / 夜间 #17181a）。
SPLASH_MARK = 'hdUi30NightSplashBg'
SPLASH_LAYOUTS = [
    'res/layout/bili_layout_fragment_splash_mod_download.xml',   # SplashModDownloadFragment：2233 插画 + 底部 logo
    'res/layout/bili_app_fragment_splash.xml',                   # SplashContainerView 根容器
    'res/layout/bili_app_layout_brand_splash_fragment.xml',      # 品牌开屏
    'res/layout/bili_app_fragment_user_splash.xml',              # 用户开屏
    'res/layout/splash_fragment_event_splash.xml',               # 活动开屏
]

HELPER = 'Ltv/danmaku/bilibilihd/ui/HDNightModeHelper;'

# 1) a$d.g(Z)Z: 未显式设置时默认 true
PREF_OLD = """.method public g(Z)Z
    .locals 2

    .line 1
    iget-object v0, p0, Lcom/bilibili/app/preferences/settings2/a$d;->c:Lcom/bilibili/lib/device/settings/generated/api/DistributionSettings;"""
PREF_NEW = """.method public g(Z)Z
    .locals 2

    const/4 p1, 0x1

    # hdUi30DefaultFollowSystem: 未显式设置时默认跟随系统（显式 false / 服务端配置仍优先）

    .line 1
    iget-object v0, p0, Lcom/bilibili/app/preferences/settings2/a$d;->c:Lcom/bilibili/lib/device/settings/generated/api/DistributionSettings;"""

# 2) migration c$c.d(): 旧键缺失时迁移默认 true
MIG_OLD = """    const/4 v4, 0x0

    .line 56
    invoke-interface {v1, v2, v4}, Landroid/content/SharedPreferences;->getBoolean(Ljava/lang/String;Z)Z"""
MIG_NEW = """    const/4 v4, 0x1

    # hdUi30DefaultFollowSystem: 旧键缺失时迁移默认值改为跟随系统

    .line 56
    invoke-interface {v1, v2, v4}, Landroid/content/SharedPreferences;->getBoolean(Ljava/lang/String;Z)Z"""

# 3) MultipleThemeUtils.isNightFollowSystem: 走本地偏好
THEME_OLD = """    .line 9
    :cond_0
    sget-object v0, Lcom/bilibili/lib/blrouter/BLRouter;->INSTANCE:Lcom/bilibili/lib/blrouter/BLRouter;

    .line 10
    .line 11
    const-class v1, Ly71/b;

    .line 12
    .line 13
    const-string v3, "default"

    .line 14
    .line 15
    invoke-virtual {v0, v1, v3}, Lcom/bilibili/lib/blrouter/BLRouter;->get(Ljava/lang/Class;Ljava/lang/String;)Ljava/lang/Object;

    .line 16
    .line 17
    .line 18
    move-result-object v0

    .line 19
    check-cast v0, Ly71/b;

    .line 20
    .line 21
    invoke-interface {v0}, Ly71/b;->a()Ly71/a;

    .line 22
    .line 23
    .line 24
    move-result-object v0

    .line 25
    invoke-interface {v0, p0}, Ly71/a;->b(Landroid/content/Context;)Ly71/a$b;

    .line 26
    .line 27
    .line 28
    move-result-object p0

    .line 29
    invoke-interface {p0, v2}, Ly71/a$b;->g(Z)Z

    .line 30
    .line 31
    .line 32
    move-result p0

    .line 33
    return p0
.end method"""
THEME_NEW = """    .line 9
    :cond_0
    # hdUi30LocalFollowSystem: 跟随系统改由本地偏好决定（默认 true；用户在深色设置/主题切换里显式关闭才为 false；忽略服务端下发值）
    invoke-static {p0}, Ltv/danmaku/bilibilihd/ui/HDNightModeHelper;->isFollowSystem(Landroid/content/Context;)Z

    .line 10
    .line 11
    move-result p0

    .line 33
    return p0
.end method"""

SET_CALL = '    invoke-static {%s}, Lcom/bilibili/lib/ui/util/MultipleThemeUtils;->setNightFollowSystem(Landroid/content/Context;Z)V'

# (rel, regs, marker-tag)
REMEMBER_SITES = [
    (REL_MAIN, 'p0, v2', 'Main'),
    (REL_MINE, 'p1, v0', 'Mine'),
    (REL_COMMON, 'p1, v0', 'Common'),
    (REL_STORE, 'p1, v0', 'ThemeStore'),
    (REL_DARK, 'p0, p1', 'DarkSetting1'),
    (REL_DARK, 'p0, v2', 'DarkSetting2'),
]

NIGHT_SPLASH = """<?xml version="1.0" encoding="utf-8"?>
<layer-list
  xmlns:android="http://schemas.android.com/apk/res/android">
    <item>
        <color android:color="#17181a" />
    </item>
    <item android:bottom="16.0dp">
        <bitmap android:gravity="center|bottom" android:src="@drawable/ic_logo_default" />
    </item>
</layer-list>
"""


def read(rel):
    return io.open(os.path.join(OUT, rel), encoding='utf-8').read()


def backup(rel):
    src = os.path.join(OUT, rel)
    dst = os.path.join(BACKUP, rel)
    if os.path.exists(src) and not os.path.exists(dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)


def patch(rel, old, new, label):
    p = os.path.join(OUT, rel)
    if not os.path.exists(p):
        raise SystemExit(PREFIX + 'FAIL missing ' + rel)
    txt = io.open(p, encoding='utf-8').read()
    if new in txt:
        print(PREFIX + 'SKIP ' + label + ' already applied')
        return
    n = txt.count(old)
    if n != 1:
        raise SystemExit('%sFAIL %s anchor count=%d (expected 1)' % (PREFIX, label, n))
    backup(rel)
    txt = txt.replace(old, new, 1)
    if new not in txt:
        raise SystemExit(PREFIX + 'FAIL verify failed for ' + label)
    io.open(p, 'w', encoding='utf-8', newline='\n').write(txt)
    print(PREFIX + 'APPLIED ' + label)


def remember_sites():
    for rel, regs, tag in REMEMBER_SITES:
        old = SET_CALL % regs
        new = (old + '\n\n'
               '    invoke-static {%s}, Ltv/danmaku/bilibilihd/ui/HDNightModeHelper;->rememberFollowSystem(Landroid/content/Context;Z)V'
               '\n\n'
               '    # hdUi30Remember%s: 显式选择同步写入本地偏好' % (regs, tag))
        patch(rel, old, new, 'remember follow-system [%s] (%s)' % (regs, tag))


def night_splash():
    p = os.path.join(OUT, REL_SPLASH_NIGHT)
    if os.path.exists(p) and io.open(p, encoding='utf-8').read() == NIGHT_SPLASH:
        print(PREFIX + 'SKIP night splash drawable already present')
        return
    os.makedirs(os.path.dirname(p), exist_ok=True)
    io.open(p, 'w', encoding='utf-8', newline='\n').write(NIGHT_SPLASH)
    print(PREFIX + 'APPLIED night splash drawable (' + REL_SPLASH_NIGHT + ', #17181a)')


def splash_pages():
    for rel in SPLASH_LAYOUTS:
        p = os.path.join(OUT, rel)
        if not os.path.exists(p):
            raise SystemExit(PREFIX + 'FAIL missing ' + rel)
        txt = io.open(p, encoding='utf-8').read()
        if SPLASH_MARK in txt:
            print(PREFIX + 'SKIP splash page already night-aware: ' + rel)
            continue
        old = 'android:background="@color/white"'
        n = txt.count(old)
        if n != 1:
            raise SystemExit('%sFAIL %s background anchor count=%d (expected 1)' % (PREFIX, rel, n))
        backup(rel)
        txt = txt.replace(old, 'android:background="@color/Wh0"', 1)
        first, sep, rest = txt.partition('\n')
        txt = first + sep + '<!-- ' + SPLASH_MARK + ': 开屏背景改用 Wh0（日间 #ffffffff / 夜间 #17181a） -->\n' + rest
        io.open(p, 'w', encoding='utf-8', newline='\n').write(txt)
        print(PREFIX + 'APPLIED splash page bg @color/white -> @color/Wh0: ' + rel)


if __name__ == '__main__':
    patch(REL_PREF, PREF_OLD, PREF_NEW, 'night follow-system default true (a$d.g)')
    patch(REL_MIG, MIG_OLD, MIG_NEW, 'night follow-system migration default true (c$c.d)')
    patch(REL_THEME, THEME_OLD, THEME_NEW, 'isNightFollowSystem -> local prefs (default follow system)')
    remember_sites()
    night_splash()
    splash_pages()
