#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ui10 fix（在 v9 / ui2–ui9 之后最后执行）：「我的」页左侧栏收起后，切出页面再次进入时默认展开。

行为约定：
  - 在当前「我的」页面内点收起按钮或左滑收起：正常收起并保持收起。
  - 切到底部其它页再切回（hide/show、ViewPager setUserVisibleHint、或 Fragment 重新 onResume）：
    只要当前处于收起状态就自动展开一次（恢复卡片位置、按钮文案「收起」与右侧内容左边距）。

实现要点：
  - 新增公开方法 hdUi10ExpandIfCollapsed() 在 HdMineSidebarController 自身类内访问私有字段 c/b，
    避免跨类读私有字段触发 ART IllegalAccessError；且「只展开、绝不在已展开时触发 onClick」，重复调用安全。
  - HdMineFragment 持有控制器引用 hdUi10SidebarCtrl，在 onResume / onHiddenChanged(false) /
    setUserVisibleHint(true) 三处生命周期回调进入 hdUi10ResetSidebarOnEnter()，并带 !isHidden() 判断。
幂等：通过标记字符串 hdUi10ExpandIfCollapsed / hdUi10ResetSidebarOnEnter 检测跳过；首次运行备份原文件到 work/orig_ui10_backup/。
"""
import os, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else os.path.join(ROOT, "work", "apktool-out")
BACKUP = os.path.join(ROOT, "work", "orig_ui10_backup")
MARK_CTRL = "hdUi10ExpandIfCollapsed"
MARK_FRAG = "hdUi10ResetSidebarOnEnter"

CTRL_REL = "smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController.smali"
FRAG_REL = "smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/HdMineFragment.smali"
CTRL_CLS = "Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;"
FRAG_CLS = "Ltv/danmaku/bilibilihd/ui/main/mine/HdMineFragment;"
BASE_CLS = "Lcom/bilibili/lib/ui/BaseFragment;"
FRAGMENT_CLS = "Landroidx/fragment/app/Fragment;"

def read(rel):
    p = os.path.join(OUT, rel)
    with open(p, encoding="utf-8") as f:
        return p, f.read()

def backup_once(rel, p):
    dst = os.path.join(BACKUP, rel)
    if not os.path.exists(dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(p, dst)

def write(p, s):
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)

def rep_once(s, old, new, tag):
    c = s.count(old)
    if c != 1:
        raise SystemExit(f"FAIL [{tag}] 期望匹配 1 次，实际 {c} 次")
    return s.replace(old, new, 1)

p_c, sc = read(CTRL_REL)
p_f, sf = read(FRAG_REL)

if MARK_CTRL in sc and MARK_FRAG in sf:
    print("SKIP [ui10] already applied (markers present)")
    raise SystemExit(0)

backup_once(CTRL_REL, p_c)
backup_once(FRAG_REL, p_f)

# 1. HdMineSidebarController: public method expand-if-collapsed only
CTRL_METHOD = f"""
.method public {MARK_CTRL}()V
    .locals 1

    iget-boolean v0, p0, {CTRL_CLS}->c:Z

    if-eqz v0, :cond_0

    iget-object v0, p0, {CTRL_CLS}->b:Landroid/widget/TextView;

    invoke-virtual {{p0, v0}}, {CTRL_CLS}->onClick(Landroid/view/View;)V

    :cond_0
    return-void
.end method
"""
if MARK_CTRL not in sc:
    if not sc.endswith("\n"):
        sc += "\n"
    sc = sc + CTRL_METHOD

# 2. HdMineFragment: field + iput in onViewCreated + onResume hook + two overrides + private helper
FIELD_DECL = f".field private hdUi10SidebarCtrl:{CTRL_CLS}"
if FIELD_DECL not in sf:
    idx = sf.find("\n.method ")
    if idx < 0:
        raise SystemExit("FAIL [ui10] cannot locate first .method in HdMineFragment")
    sf = sf[:idx + 1] + FIELD_DECL + "\n" + sf[idx + 1:]

INV_CTOR = f"    invoke-direct {{v2, v0, v1, v3}}, {CTRL_CLS}-><init>(Landroid/view/View;Landroid/widget/TextView;Landroid/view/View;)V"
sf = rep_once(sf, INV_CTOR, INV_CTOR + f"\n\n    iput-object v2, p0, {FRAG_CLS}->hdUi10SidebarCtrl:{CTRL_CLS}", "onViewCreated ctor store")

SUPER_RESUME = "    invoke-super {p0}, Lcom/bilibili/lib/spy/generated/androidx_fragment_app_Fragment;->onResume()V"
sf = rep_once(sf, SUPER_RESUME, SUPER_RESUME + f"\n\n    invoke-direct {{p0}}, {FRAG_CLS}->{MARK_FRAG}()V", "onResume hook")

FRAG_METHODS = f"""
.method public onHiddenChanged(Z)V
    .locals 0

    invoke-super {{p0, p1}}, {BASE_CLS}->onHiddenChanged(Z)V

    if-nez p1, :cond_0

    invoke-direct {{p0}}, {FRAG_CLS}->{MARK_FRAG}()V

    :cond_0
    return-void
.end method

.method public setUserVisibleHint(Z)V
    .locals 0

    invoke-super {{p0, p1}}, {BASE_CLS}->setUserVisibleHint(Z)V

    if-eqz p1, :cond_0

    invoke-direct {{p0}}, {FRAG_CLS}->{MARK_FRAG}()V

    :cond_0
    return-void
.end method

.method private final {MARK_FRAG}()V
    .locals 2

    iget-object v0, p0, {FRAG_CLS}->hdUi10SidebarCtrl:{CTRL_CLS}

    if-eqz v0, :cond_0

    invoke-virtual {{p0}}, {FRAGMENT_CLS}->isHidden()Z

    move-result v1

    if-nez v1, :cond_0

    invoke-virtual {{v0}}, {CTRL_CLS}->{MARK_CTRL}()V

    :cond_0
    return-void
.end method
"""
if ".method private final " + MARK_FRAG + "()V" not in sf:
    if not sf.endswith("\n"):
        sf += "\n"
    sf = sf + FRAG_METHODS

assert ('invoke-virtual {p0}, ' + FRAG_CLS + '->' + MARK_FRAG) not in sf, 'private helper must use invoke-direct'
assert sf.count('invoke-direct {p0}, ' + FRAG_CLS + '->' + MARK_FRAG + '()V') == 3, 'expect 3 invoke-direct call sites'

write(p_c, sc)
write(p_f, sf)
print("APPLIED [ui10] Mine sidebar default expanded on page re-entry")
