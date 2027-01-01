#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui28: 多账号切换功能（“我的”页添加“切换账号”行，弹出账号列表可切换/登录其他账号）。

背景：HD 包内的账号库（com.bilibili.lib.accounts.*）本身已支持多账号存储与切换：
  - BiliAccounts.fetchAvailableAccounts() 返回已保存账号的 mid 列表；
  - BiliAccounts.requestAccountInfos(List<mid>) 取昵称等展示信息；
  - com.bilibili.lib.accounts.c.switchAccount(mid, fromSpmID, extend, loginSessionID, ?, Continuation)
    -> /x/passport-login/account/switch，切完写回当前 token 并通知 ACCOUNT_SWITCH；
但 HD 的“我的”页没有任何账号切换入口，且已登录时登录页被两处 isLogin 守卫拦住：
  - 路由拦截器 LoginActivityV2$c.intercept 在 isLogin 时 Toast+返回 already logged；
  - LoginActivityV2.onCreate 在 isLogin 时 Toast+finish()。

做法：
  1) 新增 Java helper tv.danmaku.bilibilihd.ui.HDAccountSwitchHelper（只用 Android SDK + 反射）：
     attach() 往“我的”页菜单列表上方插入“切换账号”行；点击弹对话框：列出已保存账号
     （UID/昵称 + 当前标记），点其它账号调用库内 switchAccount 切换；“＋ 登录其他账号”按原生
     BLRouter 路由 activity://main/login/（scene=main, key_prompt_scene=...）打开登录页。
  2) 放行已登录状态下的登录页：上面两处 isLogin 判断后插入 const/4 0 强制走未登录分支。
     不影响未登录用户（本来 isLogin 就是 false），也不影响其它业务。

幂等：三处各有标记（HDAccountSwitchHelper / hdUi28AllowLoginWhileLoggedIn）；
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

REL_FRAG = 'smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/HdHomeUserCenterFragment.smali'
REL_INTERCEPTOR = 'smali_classes16/tv/danmaku/bili/ui/loginv2/LoginActivityV2$c.smali'
REL_LOGIN_ACT = 'smali_classes16/tv/danmaku/bili/ui/loginv2/LoginActivityV2.smali'

OLD_FRAG = '''    .line 1
    invoke-super {p0, p1, p2}, Lcom/bilibili/lib/ui/BaseFragment;->onViewCreated(Landroid/view/View;Landroid/os/Bundle;)V

    .line 2
    .line 3
    .line 4
    invoke-static {}, Lg91/a;->a()Lg91/a;'''
NEW_FRAG = '''    .line 1
    invoke-super {p0, p1, p2}, Lcom/bilibili/lib/ui/BaseFragment;->onViewCreated(Landroid/view/View;Landroid/os/Bundle;)V

    invoke-static {p0, p1}, Ltv/danmaku/bilibilihd/ui/HDAccountSwitchHelper;->attach(Ljava/lang/Object;Landroid/view/View;)V

    .line 2
    .line 3
    .line 4
    invoke-static {}, Lg91/a;->a()Lg91/a;'''

OLD_INT = '''    invoke-virtual {v1}, Lcom/bilibili/lib/accounts/BiliAccounts;->isLogin()Z

    .line 10
    .line 11
    .line 12
    move-result v1

    .line 13
    if-eqz v1, :cond_0'''
NEW_INT = '''    invoke-virtual {v1}, Lcom/bilibili/lib/accounts/BiliAccounts;->isLogin()Z

    .line 10
    .line 11
    .line 12
    move-result v1

    const/4 v1, 0x0

    # hdUi28AllowLogin - bypass already-logged guard for add-account flow

    .line 13
    if-eqz v1, :cond_0'''

OLD_ACT = '''    invoke-virtual {v0}, Lcom/bilibili/lib/accounts/BiliAccounts;->isLogin()Z

    .line 9
    .line 10
    .line 11
    move-result v0

    .line 12
    if-eqz v0, :cond_0'''
NEW_ACT = '''    invoke-virtual {v0}, Lcom/bilibili/lib/accounts/BiliAccounts;->isLogin()Z

    .line 9
    .line 10
    .line 11
    move-result v0

    const/4 v0, 0x0

    # hdUi28AllowLogin - bypass already-logged guard for add-account flow

    .line 12
    if-eqz v0, :cond_0'''


def patch(rel, name, old, new, marker):
    p = os.path.join(OUT, rel)
    if not os.path.exists(p):
        raise SystemExit(PREFIX + 'FAIL missing ' + rel)
    txt = io.open(p, encoding='utf-8').read()
    if marker in txt:
        print(PREFIX + 'SKIP ' + name + ' already applied')
        return
    n = txt.count(old)
    if n != 1:
        raise SystemExit('%sFAIL %s anchor count=%d (expected 1)' % (PREFIX, name, n))
    backup = os.path.join(BACKUP, rel)
    if not os.path.exists(backup):
        os.makedirs(os.path.dirname(backup), exist_ok=True)
        shutil.copy2(p, backup)
    txt = txt.replace(old, new, 1)
    if marker not in txt:
        raise SystemExit(PREFIX + 'FAIL marker not present after patch: ' + name)
    io.open(p, 'w', encoding='utf-8', newline='\n').write(txt)
    print(PREFIX + 'APPLIED ' + name)


if __name__ == '__main__':
    patch(REL_FRAG, 'mine page account switch entry', OLD_FRAG, NEW_FRAG, 'HDAccountSwitchHelper')
    patch(REL_INTERCEPTOR, 'route interceptor allow login while logged in', OLD_INT, NEW_INT, 'hdUi28AllowLogin')
    patch(REL_LOGIN_ACT, 'LoginActivityV2 allow while logged in', OLD_ACT, NEW_ACT, 'hdUi28AllowLogin')
