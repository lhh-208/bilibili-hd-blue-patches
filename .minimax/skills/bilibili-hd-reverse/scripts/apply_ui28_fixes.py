#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui28: 多账号切换功能入口（“我的”页添加“切换账号”行，弹出账号列表可切换/登录其他账号）。

背景：HD 包内的账号库（com.bilibili.lib.accounts.*）本身已支持多账号存储与切换：
  - BiliAccounts.fetchAvailableAccounts() 返回已保存账号的 mid 列表（本地存储）；
  - BiliAccounts.requestAccountInfos(List<mid>) 取昵称等展示信息；
  - com.bilibili.lib.accounts.c.switchAccount(mid, fromSpmID, extend, loginSessionID, ?, Continuation)
    -> /x/passport-login/account/switch，切完写回当前 token 并通知 ACCOUNT_SWITCH；
但 HD 的“我的”页/登录页没有任何账号切换入口。

做法：
  新增 Java helper tv.danmaku.bilibilihd.ui.HDAccountSwitchHelper（只用 Android SDK + 反射），
  在 HdHomeUserCenterFragment.onViewCreated 里调用 attach() 往“我的”页菜单列表上方插入
  “切换账号”行；点击弹自定义对话框：列出已保存账号（UID/昵称 + 当前标记），点其它账号调用库内
  switchAccount 切换并提示结果；“＋ 登录其他账号”打开现有 LoginActivityV2（登录后旧账号仍保留
  在账号库中，可随时切回）。

幂等：HdHomeUserCenterFragment.smali 出现 HDAccountSwitchHelper 标记即跳过；
首次运行备份原文件到 work/orig_ui28_backup/。
"""
import io
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'work', 'apktool-out')
BACKUP = os.path.join(ROOT, 'work', 'orig_ui28_backup')
PREFIX = '[ui28] '
MARK = 'HDAccountSwitchHelper'

REL = 'smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/HdHomeUserCenterFragment.smali'
p = os.path.join(OUT, REL)

OLD = '''    .line 1
    invoke-super {p0, p1, p2}, Lcom/bilibili/lib/ui/BaseFragment;->onViewCreated(Landroid/view/View;Landroid/os/Bundle;)V

    .line 2
    .line 3
    .line 4
    invoke-static {}, Lg91/a;->a()Lg91/a;'''

NEW = '''    .line 1
    invoke-super {p0, p1, p2}, Lcom/bilibili/lib/ui/BaseFragment;->onViewCreated(Landroid/view/View;Landroid/os/Bundle;)V

    invoke-static {p0, p1}, Ltv/danmaku/bilibilihd/ui/HDAccountSwitchHelper;->attach(Ljava/lang/Object;Landroid/view/View;)V

    .line 2
    .line 3
    .line 4
    invoke-static {}, Lg91/a;->a()Lg91/a;'''

if not os.path.exists(p):
    raise SystemExit(PREFIX + 'FAIL missing ' + REL)

txt = io.open(p, encoding='utf-8').read()
if MARK in txt:
    print(PREFIX + 'SKIP account switcher entry already hooked')
    sys.exit(0)

n = txt.count(OLD)
if n != 1:
    raise SystemExit('%sFAIL anchor count=%d (expected 1)' % (PREFIX, n))

backup = os.path.join(BACKUP, REL)
if not os.path.exists(backup):
    os.makedirs(os.path.dirname(backup), exist_ok=True)
    shutil.copy2(p, backup)

txt = txt.replace(OLD, NEW, 1)
assert txt.count(MARK) == 1
io.open(p, 'w', encoding='utf-8', newline='\n').write(txt)
print(PREFIX + 'APPLIED mine page account switch entry hooked')
