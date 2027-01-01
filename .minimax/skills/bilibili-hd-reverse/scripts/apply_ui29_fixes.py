#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui29: 设置页底部「退出登录」改为「切换登录」入口（多账号切换），退出登录移入切换弹窗。

背景：ui28 只在“我的”页侧栏加了「切换账号 ›」行；设置页（HdPreferenceFragment，main_preferences.xml）
底部仍是原生的退出登录 Preference：布局 bili_app_layout_preference_logout.xml 的 TextView 文案
= @string/pref_title_logout（退出登录），点击监听 lambda cz2/p0 -> HdPreferenceFragment.ko -> Qo
走青少年模式拦截 + 退出确认弹窗 + BiliAccounts.logoutByUser()。因此设置页看不到“切换登录”。

做法：
  1) res/values/strings.xml 增加 hd_pref_title_switch_login（切换登录）、hd_pref_title_account_category（账号）；
  2) bili_app_layout_preference_logout.xml 的文案改为 @string/hd_pref_title_switch_login；
  3) main_preferences.xml 该分类标题 pref_title_logout_category -> @string/hd_pref_title_account_category；
  4) cz2/p0.onPreferenceClick 的 invoke-static 目标从 HdPreferenceFragment.ko 改为
     HDAccountSwitchHelper.settingsClick(Object,Object,Object)Z —— 打开账号切换弹窗（HDAccountSwitchHelper
     弹窗内新增「退出当前账号」行，确认后调用 BiliAccounts.logoutByUser()，退出能力保留）。

幂等：字符串按名检测；布局/偏好 XML/smali 按标记检测；首次改动前备份到 work/orig_ui29_backup/。
"""
import io
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'work', 'apktool-out')
BACKUP = os.path.join(ROOT, 'work', 'orig_ui29_backup')
PREFIX = '[ui29] '

REL_STRINGS = 'res/values/strings.xml'
REL_LAYOUT = 'res/layout/bili_app_layout_preference_logout.xml'
REL_PREFS = 'res/xml/main_preferences.xml'
REL_LAMBDA = 'smali_classes16/cz2/p0.smali'
REL_PREF_FRAG = 'smali_classes16/tv/danmaku/bilibilihd/ui/main/preference/HdPreferenceFragment.smali'

OLD_PREF_VIEW = ('    invoke-direct {p0, p1}, Ltv/danmaku/bilibilihd/ui/main/preference/HdPreferenceFragment;'
                 '->Eo(Landroid/view/View;)V\n\n    .line 15')
NEW_PREF_VIEW = ('    invoke-direct {p0, p1}, Ltv/danmaku/bilibilihd/ui/main/preference/HdPreferenceFragment;'
                 '->Eo(Landroid/view/View;)V\n\n'
                 '    invoke-static {p1}, Ltv/danmaku/bilibilihd/ui/HDResponsiveUi;->applySettingsListInset(Landroid/view/View;)V\n\n'
                 '    .line 15')

NEW_STRINGS = [
    ('hd_pref_title_switch_login', '切换登录'),
    ('hd_pref_title_account_category', '账号'),
]

OLD_LAMBDA_CALL = ('    invoke-static {v0, v1, p1}, Ltv/danmaku/bilibilihd/ui/main/preference/'
                   'HdPreferenceFragment;->ko(Ltv/danmaku/bilibilihd/ui/main/preference/'
                   'HdPreferenceFragment;Landroid/app/Activity;Landroidx/preference/Preference;)Z')
NEW_LAMBDA_CALL = ('    invoke-static {v0, v1, p1}, Ltv/danmaku/bilibilihd/ui/HDAccountSwitchHelper;'
                   '->settingsClick(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Z')


def path(rel):
    return os.path.join(OUT, rel)


def backup(rel):
    src = path(rel)
    dst = os.path.join(BACKUP, rel)
    if not os.path.exists(dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)


def read(rel):
    return io.open(path(rel), encoding='utf-8').read()


def write(rel, text):
    io.open(path(rel), 'w', encoding='utf-8', newline='\n').write(text)


def patch_strings():
    rel = REL_STRINGS
    txt = read(rel)
    missing = [(k, v) for k, v in NEW_STRINGS if ('name="%s"' % k) not in txt]
    if not missing:
        print(PREFIX + 'SKIP strings already present')
        return
    anchor = '    <string name="pref_title_logout_category">退出登录</string>\n'
    if anchor not in txt:
        raise SystemExit(PREFIX + 'FAIL strings anchor pref_title_logout_category not found')
    ins = ''.join('    <string name="%s">%s</string>\n' % (k, v) for k, v in missing)
    backup(rel)
    txt = txt.replace(anchor, anchor + ins, 1)
    write(rel, txt)
    print(PREFIX + 'APPLIED strings ' + ', '.join(k for k, _ in missing))


def patch_text(rel, old, new, label, marker, count=1):
    txt = read(rel)
    if marker in txt:
        print(PREFIX + 'SKIP ' + label + ' already applied')
        return
    n = txt.count(old)
    if n != count:
        raise SystemExit('%sFAIL %s anchor count=%d (expected %d)' % (PREFIX, label, n, count))
    backup(rel)
    txt = txt.replace(old, new)
    if marker not in txt:
        raise SystemExit(PREFIX + 'FAIL marker missing after ' + label)
    write(rel, txt)
    print(PREFIX + 'APPLIED ' + label)


if __name__ == '__main__':
    patch_strings()
    patch_text(REL_LAYOUT,
               'android:text="@string/pref_title_logout"',
               'android:text="@string/hd_pref_title_switch_login"',
               'logout layout text -> switch login',
               '@string/hd_pref_title_switch_login')
    patch_text(REL_PREFS,
               'android:title="@string/pref_title_logout_category" android:key="@string/pref_key_logout_category"',
               'android:title="@string/hd_pref_title_account_category" android:key="@string/pref_key_logout_category"',
               'logout category title -> account',
               '@string/hd_pref_title_account_category')
    patch_text(REL_LAMBDA,
               OLD_LAMBDA_CALL,
               NEW_LAMBDA_CALL,
               'logout preference click -> account switch dialog',
               'HDAccountSwitchHelper;->settingsClick')
    patch_text(REL_PREF_FRAG,
               OLD_PREF_VIEW,
               NEW_PREF_VIEW,
               'settings list bottom inset (clear floating capsule)',
               'HDResponsiveUi;->applySettingsListInset')
