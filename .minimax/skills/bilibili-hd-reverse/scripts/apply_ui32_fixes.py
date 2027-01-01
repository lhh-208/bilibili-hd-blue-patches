#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui32: ①「我的」页侧栏横竖屏宽度/让位互相串扰；②热门页卡片封面过大导致文案截断。

问题 1（横竖屏侧栏宽度互相影响）：
  - 侧栏内容左让位缓存在 HdMineSidebarController 字段 e:I（构造时按当时方向算一次：
    竖屏 244dp / 横屏 324dp），点击「展开」时直接复用该缓存值；
  - 叠加 HDResponsiveUi.applyHomeAndMine 展开分支里写死的 padPortrait=280dp（ui31 前旧值）；
  现象：横屏进入"我的"→ 收起 → 转竖屏 → 展开，内容左让位仍是 324dp（竖屏多出 92dp 空列）；
        竖屏进入 → 收起 → 转横屏 → 展开，内容左让位仍是 244dp（横屏内容被 300dp 侧栏盖住 56dp）。
  修法：
    1) scripts/java/.../HDResponsiveUi.java 新增 minePadPx(Context)：按当前方向实时返回
       round(density * (portrait ? 244 : 324))；applyHomeAndMine 展开分支改用它（替换 280f/324f）；
    2) HdMineSidebarController.smali 展开分支不再 iget 缓存字段 e，改为
       HDResponsiveUi.minePadPx(content.getContext()) 实时计算（标记 hdUi32DynamicMinePad）。

问题 2（热门页卡片）：res/layout/hd_bili_pegasus_list_item_small_cover_base_v5.xml 的封面尺寸
  取 @dimen/hd_pegasus_large_cover_width_hot=193dp / _height_hot=122dp（仅该布局使用）。
  竖屏卡片宽 325dp 时封面占 193dp，右侧标题/UP/播放量仅剩 100dp，文字被截断。
  修法：两个 dimen 各缩 25% -> 145dp / 92dp（标记 hdUi32HotCoverShrink），标题区增宽约 48dp。

幂等：按标记 hdUi32DynamicMinePad / hdUi32HotCoverShrink 判断；首次运行备份到 work/orig_ui32_backup/。
（HDResponsiveUi.java 为源码直接修改，构建时编译进额外 dex；ui24 在标记存在时不会覆盖它。）
"""
import io
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'work', 'apktool-out')
BACKUP = os.path.join(ROOT, 'work', 'orig_ui32_backup')
PREFIX = '[ui32] '

REL_CTRL = 'smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController.smali'
REL_DIMEN = 'res/values/dimens.xml'

CTRL_MARK = 'hdUi32DynamicMinePad'
DIMEN_MARK = 'hdUi32HotCoverShrink'

CTRL_OLD = """    iget-object v0, p0, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;->d:Landroid/view/View;

    iget v4, p0, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;->e:I

    invoke-virtual {v0}, Landroid/view/View;->getPaddingTop()I"""

CTRL_NEW = """    iget-object v0, p0, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;->d:Landroid/view/View;

    # hdUi32DynamicMinePad: 展开时按当前横竖屏实时计算内容左让位（不再复用构造时缓存的 ->e:I）

    invoke-virtual {v0}, Landroid/view/View;->getContext()Landroid/content/Context;

    move-result-object v4

    invoke-static {v4}, Ltv/danmaku/bilibilihd/ui/HDResponsiveUi;->minePadPx(Landroid/content/Context;)I

    move-result v4

    invoke-virtual {v0}, Landroid/view/View;->getPaddingTop()I"""

DIMEN_OLD = """    <dimen name="hd_pegasus_large_cover_height_hot">122.0dp</dimen>
    <dimen name="hd_pegasus_large_cover_width_hot">193.0dp</dimen>"""

DIMEN_NEW = """    <!-- hdUi32HotCoverShrink: 热门卡片封面 193x122dp -> 145x92dp（缩小约 25%），给右侧标题/数据留出空间 -->
    <dimen name="hd_pegasus_large_cover_height_hot">92.0dp</dimen>
    <dimen name="hd_pegasus_large_cover_width_hot">145.0dp</dimen>"""


def patch(rel, marker, old, new, label):
    p = os.path.join(OUT, rel)
    if not os.path.exists(p):
        raise SystemExit(PREFIX + 'FAIL missing ' + rel)
    txt = io.open(p, encoding='utf-8').read()
    if marker in txt:
        print(PREFIX + 'SKIP ' + label + ' already applied')
        return
    n = txt.count(old)
    if n != 1:
        raise SystemExit('%sFAIL %s anchor count=%d (expected 1)' % (PREFIX, label, n))
    dst = os.path.join(BACKUP, rel)
    if not os.path.exists(dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(p, dst)
    txt = txt.replace(old, new, 1)
    if marker not in txt:
        raise SystemExit(PREFIX + 'FAIL marker missing after ' + label)
    io.open(p, 'w', encoding='utf-8', newline='\n').write(txt)
    print(PREFIX + 'APPLIED ' + label)


if __name__ == '__main__':
    patch(REL_CTRL, CTRL_MARK, CTRL_OLD, CTRL_NEW, 'expand recomputes content pad for current orientation')
    patch(REL_DIMEN, DIMEN_MARK, DIMEN_OLD, DIMEN_NEW, 'hot card cover 193x122dp -> 145x92dp')
