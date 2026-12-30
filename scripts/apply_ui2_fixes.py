#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一键 UI 体验修复补丁（问题1/2/4/6）。幂等：可重复运行。

用法：python3 scripts/apply_ui2_fixes.py
改动前自动把原始文件备份到 work/orig_ui2_backup/<同相对路径>（只备份一次，不覆盖）。
"""
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "work", "apktool-out")
BACKUP = os.path.join(ROOT, "work", "orig_ui2_backup")

PREFIX = "[ui2] "


def p(rel):
    return os.path.join(OUT, rel)


def backup(rel):
    src = p(rel)
    if not os.path.exists(src):
        return
    dst = os.path.join(BACKUP, rel)
    if os.path.exists(dst):
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)


def read(rel):
    with open(p(rel), encoding="utf-8") as f:
        return f.read()


def write(rel, text):
    backup(rel)
    with open(p(rel), "w", encoding="utf-8") as f:
        f.write(text)


def patch(rel, pairs):
    """pairs: [(old, new, count)]；已应用则跳过。"""
    text = read(rel)
    changed = False
    for old, new, count in pairs:
        if old in text:
            n = text.count(old)
            if n != count:
                raise SystemExit("%sFAIL %s: 期望匹配 %d 次，实际 %d 次: %r" % (PREFIX, rel, count, n, old[:90]))
            text = text.replace(old, new)
            changed = True
        elif new in text:
            continue
        else:
            raise SystemExit("%sFAIL %s: 找不到待替换片段: %r" % (PREFIX, rel, old[:90]))
    if changed:
        write(rel, text)
        print(PREFIX + "patched " + rel)
    else:
        print(PREFIX + "already applied " + rel)


def write_new(rel, text):
    if os.path.exists(p(rel)):
        cur = read(rel)
        if cur == text:
            print(PREFIX + "keep " + rel)
            return
    backup(rel)
    with open(p(rel), "w", encoding="utf-8") as f:
        f.write(text)
    print(PREFIX + "wrote " + rel)


def base_text(rel):
    """优先读取原始备份文本，便于从原始状态合成最终目标文本（保证可复现）。"""
    bk = os.path.join(BACKUP, rel)
    if os.path.exists(bk):
        with open(bk, encoding="utf-8") as f:
            return f.read()
    return read(rel)


def put(rel, text):
    """写入目标文本；内容一致则跳过。"""
    target = p(rel)
    if os.path.exists(target):
        with open(target, encoding="utf-8") as f:
            if f.read() == text:
                print(PREFIX + "already applied " + rel)
                return
    backup(rel)
    with open(target, "w", encoding="utf-8") as f:
        f.write(text)
    print(PREFIX + "wrote " + rel)


def sub1(text, old, new, count, rel):
    """精确替换（校验出现次数），失败即中止。"""
    n = text.count(old)
    if n != count:
        raise SystemExit("%sFAIL %s: 期望匹配 %d 处，实际 %d 处: %r" % (PREFIX, rel, count, n, old[:80]))
    return text.replace(old, new)


def add_values(rel, tags):
    """tags: [(tag_name, name, value)] 追加到 </resources> 之前。"""
    text = read(rel)
    add = []
    for tag, name, val in tags:
        if 'name="%s"' % name in text:
            continue
        add.append('    <%s name="%s">%s</%s>' % (tag, name, val, tag))
    if not add:
        print(PREFIX + "already applied " + rel)
        return
    if text.count("</resources>") != 1:
        raise SystemExit("%sFAIL %s: </resources> 不唯一" % (PREFIX, rel))
    text = text.replace("</resources>", "\n".join(add) + "\n</resources>")
    write(rel, text)
    print(PREFIX + "patched " + rel)


def set_values(rel, tags):
    """更新已存在资源的值（不存在则追加）；幂等。tags: [(tag_name, name, value)]"""
    text = read(rel)
    changed = False
    add = []
    for tag, name, val in tags:
        marker = '<%s name="%s">' % (tag, name)
        idx = text.find(marker)
        if idx < 0:
            add.append('    <%s name="%s">%s</%s>' % (tag, name, val, tag))
            changed = True
            continue
        end = text.find('</%s>' % tag, idx)
        if end < 0:
            raise SystemExit("%sFAIL %s: %s 标签不完整" % (PREFIX, rel, name))
        cur = text[idx + len(marker):end]
        if cur == val:
            continue
        text = text[:idx + len(marker)] + val + text[end:]
        changed = True
    if add:
        if text.count("</resources>") != 1:
            raise SystemExit("%sFAIL %s: </resources> 不唯一" % (PREFIX, rel))
        text = text.replace("</resources>", "\n".join(add) + "\n</resources>")
        changed = True
    if changed:
        write(rel, text)
        print(PREFIX + "patched " + rel)
    else:
        print(PREFIX + "already applied " + rel)


# --------------------------------------------------------------------------
# 资源：颜色 / dimen / drawable
# --------------------------------------------------------------------------
DAY_COLORS = [
    ("color", "bili_tab_shadow_start", "#24000000"),
    ("color", "bili_mine_card_bg", "#FFFFFFFF"),
    ("color", "bili_mine_card_stroke", "#26000000"),
    ("color", "bili_mine_toggle_bg", "#FF66D1FF"),
    ("color", "bili_mine_page_bg", "#FFFFFFFF"),
]

NIGHT_COLORS = [
    ("color", "bili_tab_shadow_start", "#2EFFFFFF"),
    ("color", "bili_mine_card_bg", "#FF1F2124"),
    ("color", "bili_mine_card_stroke", "#33FFFFFF"),
    ("color", "bili_mine_toggle_bg", "#FF3FA9D6"),
    ("color", "bili_mine_page_bg", "#FF0A0B0C"),
]

DIMENS = [
    ("dimen", "bili_mine_sidebar_width", "300.0dp"),
    ("dimen", "bili_hot_entrance_col_width", "76.0dp"),
]

TAB_SHADOW_DRAWABLE = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android"
    android:shape="rectangle">
    <gradient
        android:angle="270"
        android:endColor="@android:color/transparent"
        android:startColor="@color/bili_tab_shadow_start"
        android:type="linear" />
</shape>
"""

MINE_CARD_DRAWABLE = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android"
    android:shape="rectangle">
    <corners android:radius="20dp" />
    <solid android:color="@color/bili_mine_card_bg" />
</shape>
"""

# 第十一轮：卡片描边改由 foreground 绘制（永远盖在 RecyclerView 等子视图之上，整圈 1dp 圆角描边不被遮挡）
MINE_CARD_STROKE_FG = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android"
    android:shape="rectangle">
    <corners android:radius="20dp" />
    <solid android:color="#00000000" />
    <stroke
        android:width="1dp"
        android:color="@color/bili_mine_card_stroke" />
</shape>
"""

MINE_TOGGLE_DRAWABLE = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android"
    android:shape="rectangle">
    <corners android:radius="20dp" />
    <solid android:color="@color/bili_mine_toggle_bg" />
</shape>
"""


def resources():
    add_values("res/values/colors.xml", DAY_COLORS)
    add_values("res/values-night/colors.xml", NIGHT_COLORS)
    add_values("res/values/dimens.xml", DIMENS)
    # 第三轮修正（我的页左侧栏缺白底）：
    #   - 左侧栏整块背景 bili_mine_page_bg：日间 #FFFFFFFF（取代根布局的 Ga1 灰紫），夜间 #FF0A0B0C（= 原 Ga1 夜间值）
    #   - 日间卡片描边加深到 #26000000（15% 黑），配 elevation 10dp 让白底卡片在白色侧栏区可辨
    set_values("res/values/colors.xml", [
        ("color", "bili_mine_card_bg", "#FFFFFFFF"),
        ("color", "bili_mine_card_stroke", "#26000000"),
        ("color", "bili_mine_page_bg", "#FFFFFFFF"),
    ])
    set_values("res/values-night/colors.xml", [
        ("color", "bili_mine_card_bg", "#FF1F2124"),
        ("color", "bili_mine_card_stroke", "#33FFFFFF"),
        ("color", "bili_mine_page_bg", "#FF0A0B0C"),
    ])
    write_new("res/drawable/bili_tab_bottom_shadow.xml", TAB_SHADOW_DRAWABLE)
    write_new("res/drawable/bili_mine_sidebar_card_bg.xml", MINE_CARD_DRAWABLE)
    write_new("res/drawable/bili_mine_card_stroke_fg.xml", MINE_CARD_STROKE_FG)
    write_new("res/drawable/bili_mine_sidebar_toggle_bg.xml", MINE_TOGGLE_DRAWABLE)


# --------------------------------------------------------------------------
# 问题1：顶部导航栏 渐变阴影 + 去灰底 + 切换动画
# --------------------------------------------------------------------------
SHADOW_VIEW = """    <View android:background="@drawable/bili_tab_bottom_shadow" android:layout_width="0.0dp" android:layout_height="8.0dp" app:layout_constraintEnd_toEndOf="parent" app:layout_constraintStart_toStartOf="parent" app:layout_constraintTop_toBottomOf="@id/tabs_layout" />
</androidx.constraintlayout.widget.ConstraintLayout>"""


def issue1():
    for rel in (
        "res/layout/bili_app_fragment_primary_multi_page_hd.xml",
        "res/layout/bili_app_fragment_primary_multi_page.xml",
    ):
        text = read(rel)
        if "bili_tab_bottom_shadow" in text:
            print(PREFIX + "already applied " + rel)
        else:
            patch(rel, [("</androidx.constraintlayout.widget.ConstraintLayout>", SHADOW_VIEW, 1)])

    # 去掉 Tab 按下/选中灰底（所有 SlidingTab 系列 pstsTabBackground 由 ?selectableItemBackground 改为 @null）
    rel = "res/values/styles.xml"
    text = read(rel)
    old = '<item name="pstsTabBackground">?selectableItemBackground</item>'
    new = '<item name="pstsTabBackground">@null</item>'
    if old in text:
        text = text.replace(old, new)
        write(rel, text)
        print(PREFIX + "patched " + rel)
    else:
        print(PREFIX + "already applied " + rel)

    # Tab 点击切换：阈值 3 -> 100，保证任意 Tab 都走 ViewPager 平滑滑动
    patch(
        "smali_classes7/com/bilibili/lib/homepage/widget/SecondaryPagerSlidingTabStrip$b.smali",
        [("    const/4 v4, 0x3\n", "    const/16 v4, 0x64\n", 1)],
    )


# --------------------------------------------------------------------------
# 问题2：「我的」页左侧栏浮动卡片 + 收起/展开
# --------------------------------------------------------------------------
MINE_LAYOUT = """<?xml version="1.0" encoding="utf-8"?>
<com.bilibili.magicasakura.widgets.TintRelativeLayout android:background="@color/bili_mine_page_bg" android:layout_width="match_parent" android:layout_height="match_parent"
  xmlns:android="http://schemas.android.com/apk/res/android" xmlns:app="http://schemas.android.com/apk/res-auto">
    <com.bilibili.magicasakura.widgets.TintFrameLayout android:id="@id/hd_hd_home_user_center_content" android:layout_width="match_parent" android:layout_height="match_parent" />
    <com.bilibili.magicasakura.widgets.TintFrameLayout android:id="@id/hd_home_user_center" android:background="@drawable/bili_mine_sidebar_card_bg" android:clipToOutline="true" android:foreground="@drawable/bili_mine_card_stroke_fg" android:elevation="10.0dp" android:layout_width="@dimen/bili_mine_sidebar_width" android:layout_height="match_parent" android:layout_alignParentLeft="true" android:layout_alignParentTop="true" android:layout_alignParentBottom="true" android:layout_marginLeft="12.0dp" android:layout_marginTop="8.0dp" android:layout_marginBottom="8.0dp" />
    <TextView android:textSize="12.0sp" android:textColor="#FFFFFFFF" android:gravity="center" android:elevation="8.0dp" android:layout_width="wrap_content" android:layout_height="40.0dp" android:layout_toRightOf="@id/hd_home_user_center" android:layout_centerVertical="true" android:layout_marginLeft="4.0dp" android:background="@drawable/bili_mine_sidebar_toggle_bg" android:paddingLeft="6.0dp" android:paddingRight="6.0dp" android:singleLine="true" android:includeFontPadding="false" android:text="&#x6536;&#x8d77;" />
</com.bilibili.magicasakura.widgets.TintRelativeLayout>
"""

SIDEBAR_CONTROLLER = """.class public final Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;
.super Ljava/lang/Object;
.source "BL"

# interfaces
.implements Landroid/view/View$OnClickListener;


# instance fields
.field private final a:Landroid/view/View;

.field private final b:Landroid/widget/TextView;

.field private c:Z

.field private final d:Landroid/view/View;

.field private e:I


# direct methods
.method public constructor <init>(Landroid/view/View;Landroid/widget/TextView;Landroid/view/View;)V
    .locals 4

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    iput-object p1, p0, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;->a:Landroid/view/View;

    iput-object p2, p0, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;->b:Landroid/widget/TextView;

    iput-object p3, p0, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;->d:Landroid/view/View;

    invoke-virtual {p3}, Landroid/view/View;->getContext()Landroid/content/Context;

    move-result-object v0

    invoke-virtual {v0}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;

    move-result-object v0

    invoke-virtual {v0}, Landroid/content/res/Resources;->getDisplayMetrics()Landroid/util/DisplayMetrics;

    move-result-object v0

    iget v1, v0, Landroid/util/DisplayMetrics;->density:F

    const v2, 0x43a20000    # 324.0f

    mul-float/2addr v1, v2

    float-to-int v1, v1

    iput v1, p0, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;->e:I

    invoke-virtual {p3}, Landroid/view/View;->getPaddingTop()I

    move-result v2

    invoke-virtual {p3}, Landroid/view/View;->getPaddingRight()I

    move-result v3

    invoke-virtual {p3}, Landroid/view/View;->getPaddingBottom()I

    move-result v0

    invoke-virtual {p3, v1, v2, v3, v0}, Landroid/view/View;->setPadding(IIII)V

    invoke-virtual {p2, p0}, Landroid/view/View;->setOnClickListener(Landroid/view/View$OnClickListener;)V

    return-void
.end method


# virtual methods
.method public final onClick(Landroid/view/View;)V
    .locals 9

    iget-boolean v0, p0, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;->c:Z

    iget-object v1, p0, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;->a:Landroid/view/View;

    iget-object v2, p0, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;->b:Landroid/widget/TextView;

    const-wide/16 v3, 0xdc

    const/high16 v5, 0x0    # 0.0f

    if-nez v0, :cond_1

    invoke-virtual {v1}, Landroid/view/View;->getLeft()I

    move-result v6

    invoke-virtual {v1}, Landroid/view/View;->getWidth()I

    move-result v7

    add-int/2addr v6, v7

    add-int/lit8 v6, v6, 0x18

    int-to-float v6, v6

    neg-float v6, v6

    invoke-virtual {v1}, Landroid/view/View;->animate()Landroid/view/ViewPropertyAnimator;

    move-result-object v7

    invoke-virtual {v7, v6}, Landroid/view/ViewPropertyAnimator;->translationX(F)Landroid/view/ViewPropertyAnimator;

    move-result-object v6

    invoke-virtual {v6, v3, v4}, Landroid/view/ViewPropertyAnimator;->setDuration(J)Landroid/view/ViewPropertyAnimator;

    invoke-virtual {v2}, Landroid/view/View;->getLeft()I

    move-result v6

    add-int/lit8 v6, v6, -0x8

    if-lez v6, :cond_0

    goto :goto_0

    :cond_0
    const/4 v6, 0x0

    :goto_0
    int-to-float v6, v6

    neg-float v6, v6

    invoke-virtual {v2}, Landroid/view/View;->animate()Landroid/view/ViewPropertyAnimator;

    move-result-object v7

    invoke-virtual {v7, v6}, Landroid/view/ViewPropertyAnimator;->translationX(F)Landroid/view/ViewPropertyAnimator;

    move-result-object v6

    invoke-virtual {v6, v3, v4}, Landroid/view/ViewPropertyAnimator;->setDuration(J)Landroid/view/ViewPropertyAnimator;

    const-string v6, "\u5c55\u5f00"

    invoke-virtual {v2, v6}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V

    const/4 v6, 0x1

    iput-boolean v6, p0, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;->c:Z

    iget-object v0, p0, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;->d:Landroid/view/View;

    invoke-virtual {v0}, Landroid/view/View;->getPaddingTop()I

    move-result v1

    invoke-virtual {v0}, Landroid/view/View;->getPaddingRight()I

    move-result v2

    invoke-virtual {v0}, Landroid/view/View;->getPaddingBottom()I

    move-result v3

    const/4 v4, 0x0

    invoke-virtual {v0, v4, v1, v2, v3}, Landroid/view/View;->setPadding(IIII)V

    return-void

    :cond_1
    invoke-virtual {v1}, Landroid/view/View;->animate()Landroid/view/ViewPropertyAnimator;

    move-result-object v6

    invoke-virtual {v6, v5}, Landroid/view/ViewPropertyAnimator;->translationX(F)Landroid/view/ViewPropertyAnimator;

    move-result-object v6

    invoke-virtual {v6, v3, v4}, Landroid/view/ViewPropertyAnimator;->setDuration(J)Landroid/view/ViewPropertyAnimator;

    invoke-virtual {v2}, Landroid/view/View;->animate()Landroid/view/ViewPropertyAnimator;

    move-result-object v6

    invoke-virtual {v6, v5}, Landroid/view/ViewPropertyAnimator;->translationX(F)Landroid/view/ViewPropertyAnimator;

    move-result-object v6

    invoke-virtual {v6, v3, v4}, Landroid/view/ViewPropertyAnimator;->setDuration(J)Landroid/view/ViewPropertyAnimator;

    const-string v6, "\u6536\u8d77"

    invoke-virtual {v2, v6}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V

    const/4 v6, 0x0

    iput-boolean v6, p0, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;->c:Z

    iget-object v0, p0, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;->d:Landroid/view/View;

    iget v4, p0, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;->e:I

    invoke-virtual {v0}, Landroid/view/View;->getPaddingTop()I

    move-result v1

    invoke-virtual {v0}, Landroid/view/View;->getPaddingRight()I

    move-result v2

    invoke-virtual {v0}, Landroid/view/View;->getPaddingBottom()I

    move-result v3

    invoke-virtual {v0, v4, v1, v2, v3}, Landroid/view/View;->setPadding(IIII)V

    return-void
.end method
"""

MINE_ONVIEWCREATED = """
.method public onViewCreated(Landroid/view/View;Landroid/os/Bundle;)V
    .locals 4

    invoke-super {p0, p1, p2}, Lcom/bilibili/lib/ui/BaseFragment;->onViewCreated(Landroid/view/View;Landroid/os/Bundle;)V

    sget v0, Ltv/danmaku/bili/l0;->v1:I

    invoke-virtual {p1, v0}, Landroid/view/View;->findViewById(I)Landroid/view/View;

    move-result-object v0

    if-nez v0, :cond_0

    return-void

    :cond_0
    const/4 v1, 0x2

    move-object v2, p1

    check-cast v2, Landroid/view/ViewGroup;

    invoke-virtual {v2, v1}, Landroid/view/ViewGroup;->getChildAt(I)Landroid/view/View;

    move-result-object v1

    if-nez v1, :cond_1

    return-void

    :cond_1
    check-cast v1, Landroid/widget/TextView;

    sget v3, Ltv/danmaku/bili/l0;->u1:I

    invoke-virtual {p1, v3}, Landroid/view/View;->findViewById(I)Landroid/view/View;

    move-result-object v3

    if-nez v3, :cond_2

    return-void

    :cond_2
    new-instance v2, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;

    invoke-direct {v2, v0, v1, v3}, Ltv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController;-><init>(Landroid/view/View;Landroid/widget/TextView;Landroid/view/View;)V

    return-void
.end method
"""


def issue2():
    write_new("res/layout/bili_app_fragment_hd_mine.xml", MINE_LAYOUT)

    # 侧栏内容根背景透明 + 压缩头部高度，让 10 个条目在卡片内完整可见
    rel = "res/layout/bili_app_fragment_hd_home_user_center.xml"
    t = base_text(rel)
    t = sub1(
        t,
        '<com.bilibili.magicasakura.widgets.TintFrameLayout android:background="@color/Wh0" android:layout_width="match_parent" android:layout_height="match_parent"',
        '<com.bilibili.magicasakura.widgets.TintFrameLayout android:background="@android:color/transparent" android:layout_width="match_parent" android:layout_height="match_parent"',
        1,
        rel,
    )
    t = sub1(
        t,
        'android:id="@id/hd_mine_user_info_layout" android:paddingLeft="6.0dp" android:layout_width="match_parent" android:layout_height="wrap_content" android:layout_marginTop="15.0dp"',
        'android:id="@id/hd_mine_user_info_layout" android:paddingLeft="6.0dp" android:layout_width="match_parent" android:layout_height="wrap_content" android:layout_marginTop="6.0dp"',
        1,
        rel,
    )
    t = sub1(
        t,
        'android:id="@id/hd_amount_layout" android:paddingTop="5.0dp" android:paddingBottom="16.0dp" android:visibility="visible" android:layout_width="match_parent" android:layout_height="36.0dp"',
        'android:id="@id/hd_amount_layout" android:paddingTop="2.0dp" android:paddingBottom="6.0dp" android:visibility="visible" android:layout_width="match_parent" android:layout_height="30.0dp"',
        1,
        rel,
    )
    put(rel, t)

    write_new("smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController.smali", SIDEBAR_CONTROLLER)
    rel = "smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/HdMineFragment.smali"
    text = base_text(rel)
    if "HdMineSidebarController" in text:
        put(rel, text)
    else:
        put(rel, text + MINE_ONVIEWCREATED)


# --------------------------------------------------------------------------
# 问题4：直播/热门/追番/影视 内容区左右留白对齐推荐页（16dp padding + 8dp 卡片边距 = 24dp），底部留 80dp
# --------------------------------------------------------------------------
LIVE_PADDING_RECYCLER = """    invoke-virtual {v0}, Landroid/view/View;->getContext()Landroid/content/Context;

    move-result-object v15

    const/high16 v14, 0x41800000    # 16.0f

    invoke-static {v15, v14}, Lcom/bilibili/bililive/infra/util/view/PixelUtil;->dp2px(Landroid/content/Context;F)I

    move-result v14

    const/high16 v13, 0x42a00000    # 80.0f

    invoke-static {v15, v13}, Lcom/bilibili/bililive/infra/util/view/PixelUtil;->dp2px(Landroid/content/Context;F)I

    move-result v13

    invoke-virtual {v0, v14, v2, v14, v13}, Landroid/view/View;->setPadding(IIII)V
"""

LIVE_PADDING_BUTTON = "    invoke-virtual {v0, v2, v2, v2, v13}, Landroid/view/View;->setPadding(IIII)V\n"


def issue4():
    # 底部“导航栏占位”高度 52dp -> 80dp：推荐/热门/直播页底部 padding 统一到 80dp
    patch(
        "res/values/dimens.xml",
        [('<dimen name="homepage_bottom_navigation_garb_height">52.0dp</dimen>',
          '<dimen name="homepage_bottom_navigation_garb_height">80.0dp</dimen>', 1)],
    )

    # 追番/影视页：网格边缘间距与列间距 22dp/12dp -> 24dp/24dp（左右对称 24dp）
    rel = "smali_classes8/com/bilibili/ogv/operation/modular/modules/homecard/a$a.smali"
    t = base_text(rel)
    t = sub1(t, "    const/high16 p2, 0x41b00000    # 22.0f\n", "    const/high16 p2, 0x41c00000    # 24.0f\n", 2, rel)
    t = sub1(t, "    const/high16 v0, 0x41400000    # 12.0f\n", "    const/high16 v0, 0x41c00000    # 24.0f\n", 2, rel)
    put(rel, t)

    # 追番/影视页：全宽卡片左右边距 20dp -> 24dp
    rel = "smali_classes8/com/bilibili/ogv/operation/modular/base/BangumiBaseModularFragmentV4$f.smali"
    t = base_text(rel)
    t = sub1(t, "    const/16 v4, 0x14\n", "    const/16 v4, 0x18\n", 1, rel)
    # 其余类型（顶部大轮播 ExpandableBannerHolder、底部占位等）默认无左右偏移 -> 补 24dp 左右内缩
    t = sub1(
        t,
        "    :cond_7\n    :goto_2\n    return-void\n",
        "    :cond_7\n"
        "    iget-object p2, p0, Lcom/bilibili/ogv/operation/modular/base/BangumiBaseModularFragmentV4$f;->b:Lkotlin/jvm/internal/Ref$IntRef;\n\n"
        "    iget p2, p2, Lkotlin/jvm/internal/Ref$IntRef;->element:I\n\n"
        "    iput p2, p1, Landroid/graphics/Rect;->left:I\n\n"
        "    iput p2, p1, Landroid/graphics/Rect;->right:I\n\n"
        "    :goto_2\n    return-void\n",
        1,
        rel,
    )
    put(rel, t)

    # 追番/影视页：底部 padding = u6(context)（即 80dp）
    rel = "smali_classes8/com/bilibili/ogv/operation/entrance/homeflow/BangumiHomeFlowFragmentV4.smali"
    t = base_text(rel)
    t = sub1(
        t,
        '    const/4 v3, 0x4\n\n    .line 118\n    invoke-static {v3}, Lpe1/c;->b(I)Lpe1/b;',
        '    const/4 v3, 0x0\n\n    .line 118\n    invoke-static {v3}, Lpe1/c;->b(I)Lpe1/b;',
        1,
        rel,
    )
    put(rel, t)

    # 直播页：from_home 时 RecyclerView 左右 8dp -> 16dp（叠加装饰器 8dp 边缘 = 24dp 视觉边距）、底部 80dp
    rel = "smali_classes4/com/bilibili/bililive/videoliveplayer/ui/live/home/LiveHomeFragment.smali"
    t = base_text(rel)
    old_call = "    invoke-virtual {v0, v2, v2, v2, v2}, Landroid/view/View;->setPadding(IIII)V\n"
    if t.count(old_call) != 2:
        raise SystemExit("%sFAIL %s: setPadding 调用不是 2 处 (%d)" % (PREFIX, rel, t.count(old_call)))
    t = t.replace(old_call, LIVE_PADDING_RECYCLER, 1)
    t = t.replace(old_call, LIVE_PADDING_BUTTON, 1)
    # 该 padding 块原本只在 from_home=false 时执行（首页进入默认 true 被跳过），改为始终执行
    t = sub1(
        t,
        "    .line 100\n    if-eqz v0, :cond_7\n\n    .line 101\n    .line 102\n    iget-object v0, v1, Lcom/bilibili/bililive/videoliveplayer/ui/live/home/LiveHomeFragment;->q:",
        "    .line 100\n    nop\n\n    .line 101\n    .line 102\n    iget-object v0, v1, Lcom/bilibili/bililive/videoliveplayer/ui/live/home/LiveHomeFragment;->q:",
        1,
        rel,
    )
    put(rel, t)


# --------------------------------------------------------------------------
# 问题6：热门页三个入口 -> 右侧竖排窄栏
# --------------------------------------------------------------------------
HOT_OVERLAY = """        <com.bilibili.app.comm.list.widget.scroll.ScrollAwareHorizontalScrollView android:id="@id/hot_entrance_scroller" android:layout_gravity="top|end" android:layout_marginTop="8.0dp" android:layout_marginRight="12.0dp" android:scrollbars="none" android:layout_width="@dimen/bili_hot_entrance_col_width" android:layout_height="wrap_content" android:fillViewport="true">
            <androidx.constraintlayout.widget.ConstraintLayout android:id="@id/hot_entrance_container" android:layout_width="match_parent" android:layout_height="wrap_content" />
        </com.bilibili.app.comm.list.widget.scroll.ScrollAwareHorizontalScrollView>
    </FrameLayout>"""

HOT_SCROLLBAR_OLD = 'android:id="@id/recycler_view" android:scrollbars="vertical"'
HOT_SCROLLBAR_NEW = 'android:id="@id/recycler_view" android:scrollbars="none"'

HOT_ENTRANCE_COLUMN = """.class public final Lcom/bilibili/pegasus/hot/entrance/HotEntranceColumn;
.super Ljava/lang/Object;
.source "BL"


# static fields
.field public static a:Landroidx/constraintlayout/widget/ConstraintLayout;

.field public static b:Landroid/view/View;


# direct methods
.method static constructor <clinit>()V
    .locals 0

    return-void
.end method
"""

HOT_ANCHOR = "    invoke-super {p0, p1, p2}, Lcom/bilibili/pegasus/hot/base/BaseHotFragment;->onViewCreated(Landroid/view/View;Landroid/os/Bundle;)V\n"

HOT_STATICS = """
    sget v0, Lvi/e;->L2:I

    invoke-virtual {p1, v0}, Landroid/view/View;->findViewById(I)Landroid/view/View;

    move-result-object v0

    check-cast v0, Landroidx/constraintlayout/widget/ConstraintLayout;

    sput-object v0, Lcom/bilibili/pegasus/hot/entrance/HotEntranceColumn;->a:Landroidx/constraintlayout/widget/ConstraintLayout;

    sget v0, Lvi/e;->M2:I

    invoke-virtual {p1, v0}, Landroid/view/View;->findViewById(I)Landroid/view/View;

    move-result-object v0

    sput-object v0, Lcom/bilibili/pegasus/hot/entrance/HotEntranceColumn;->b:Landroid/view/View;

"""

HOT_CTOR_SCROLLER_OLD = """    .line 11
    .line 12
    sget v1, Lvi/e;->M2:I

    .line 13
    .line 14
    invoke-virtual {p1, v1}, Landroid/view/View;->findViewById(I)Landroid/view/View;

    .line 15
    .line 16
    .line 17
    move-result-object v1

    .line 18
    check-cast v1, Lcom/bilibili/app/comm/list/widget/scroll/ScrollAwareHorizontalScrollView;
"""

HOT_CTOR_SCROLLER_NEW = """    .line 11
    .line 12
    sget-object v9, Lcom/bilibili/pegasus/hot/entrance/HotEntranceColumn;->b:Landroid/view/View;

    if-nez v9, :cond_hot_scroller

    invoke-virtual {p1}, Landroid/view/View;->getContext()Landroid/content/Context;

    move-result-object v1

    new-instance v9, Lcom/bilibili/app/comm/list/widget/scroll/ScrollAwareHorizontalScrollView;

    invoke-direct {v9, v1}, Lcom/bilibili/app/comm/list/widget/scroll/ScrollAwareHorizontalScrollView;-><init>(Landroid/content/Context;)V

    :cond_hot_scroller
    move-object v1, v9

    .line 18
    check-cast v1, Lcom/bilibili/app/comm/list/widget/scroll/ScrollAwareHorizontalScrollView;
"""

HOT_CTOR_CONTAINER_OLD = """    .line 31
    .line 32
    sget v2, Lvi/e;->L2:I

    .line 33
    .line 34
    invoke-virtual {p1, v2}, Landroid/view/View;->findViewById(I)Landroid/view/View;

    .line 35
    .line 36
    .line 37
    move-result-object p1

    .line 38
    check-cast p1, Landroidx/constraintlayout/widget/ConstraintLayout;
"""

HOT_CTOR_CONTAINER_NEW = """    .line 31
    .line 32
    sget-object v2, Lcom/bilibili/pegasus/hot/entrance/HotEntranceColumn;->a:Landroidx/constraintlayout/widget/ConstraintLayout;

    if-nez v2, :cond_hot_container

    invoke-virtual {p1}, Landroid/view/View;->getContext()Landroid/content/Context;

    move-result-object v3

    new-instance v2, Landroidx/constraintlayout/widget/ConstraintLayout;

    invoke-direct {v2, v3}, Landroidx/constraintlayout/widget/ConstraintLayout;-><init>(Landroid/content/Context;)V

    :cond_hot_container
    move-object p1, v2

    .line 38
    check-cast p1, Landroidx/constraintlayout/widget/ConstraintLayout;
"""

HOT_PADDING_OLD = ('    const/16 v0, 0xa\n\n    .line 11\n    .line 12\n'
                    '    invoke-static {v0}, Lcom/bilibili/app/comm/list/widget/utils/ListExtentionsKt;->toPx(I)I\n\n'
                    '    .line 13\n    .line 14\n    .line 15\n    move-result v1\n\n'
                    '    .line 16\n    invoke-static {v0}, Lcom/bilibili/app/comm/list/widget/utils/ListExtentionsKt;->toPx(I)I')

HOT_PADDING_NEW = ('    const/16 v0, 0x10\n\n    .line 11\n    .line 12\n'
                   '    invoke-static {v0}, Lcom/bilibili/app/comm/list/widget/utils/ListExtentionsKt;->toPx(I)I\n\n'
                   '    .line 13\n    .line 14\n    .line 15\n    move-result v1\n\n'
                   '    .line 16\n    const/16 v0, 0x58\n\n'
                   '    invoke-static {v0}, Lcom/bilibili/app/comm/list/widget/utils/ListExtentionsKt;->toPx(I)I')


HELPER_I_VERTICAL = """.method private final i(Landroidx/constraintlayout/widget/ConstraintSet;IIIZ)V
    .locals 11

    move-object v6, p1

    move v7, p3

    .line 1

    invoke-static {}, Lcom/bilibili/pegasus/hot/entrance/d;->c()I

    move-result v0

    .line 2

    invoke-virtual {p1, p3, v0}, Landroidx/constraintlayout/widget/ConstraintSet;->constrainHeight(II)V

    .line 3

    const/4 v0, -0x1

    invoke-virtual {p1, p3, v0}, Landroidx/constraintlayout/widget/ConstraintSet;->constrainWidth(II)V

    .line 4

    const/4 v2, 0x1

    const/4 v3, 0x0

    const/4 v4, 0x1

    const/4 v5, 0x0

    move-object v0, p1

    move v1, p3

    invoke-virtual/range {v0 .. v5}, Landroidx/constraintlayout/widget/ConstraintSet;->connect(IIIII)V

    .line 5

    const/4 v2, 0x2

    const/4 v4, 0x2

    invoke-virtual/range {v0 .. v5}, Landroidx/constraintlayout/widget/ConstraintSet;->connect(IIIII)V

    .line 6

    const/4 v1, 0x1

    if-nez p2, :cond_1

    invoke-virtual {p1, p3, v1}, Landroidx/constraintlayout/widget/ConstraintSet;->setVerticalChainStyle(II)V

    const/16 v4, 0x3

    goto :goto_1

    :cond_1
    const/4 v4, 0x4

    :goto_1
    if-nez p4, :cond_2

    const/4 v9, 0x4

    goto :goto_2

    :cond_2
    const/4 v9, 0x3

    :goto_2
    const/4 v8, 0x0

    if-eqz p5, :cond_3

    iget v0, p0, Lcom/bilibili/pegasus/hot/entrance/HotPageEntranceHelper;->j:I

    move v8, v0

    :cond_3
    const/4 v2, 0x3

    move-object v0, p1

    move v1, p3

    move v3, p2

    const/4 v5, 0x0

    invoke-virtual/range {v0 .. v5}, Landroidx/constraintlayout/widget/ConstraintSet;->connect(IIIII)V

    .line 7

    const/4 v2, 0x4

    move v3, p4

    move v4, v9

    move v5, v8

    invoke-virtual/range {v0 .. v5}, Landroidx/constraintlayout/widget/ConstraintSet;->connect(IIIII)V

    .line 8

    const/high16 v0, 0x3f800000    # 1.0f

    invoke-virtual {p1, p3, v0}, Landroidx/constraintlayout/widget/ConstraintSet;->setVerticalWeight(IF)V

    .line 9

    return-void
.end method"""


def _replace_method(text, method_signature, new_body, rel):
    start = text.find(method_signature)
    if start < 0:
        return text, False
    end = text.find("\n.end method", start)
    if end < 0:
        raise SystemExit("%sFAIL %s: 方法未闭合 %s" % (PREFIX, rel, method_signature))
    end += len("\n.end method")
    return text[:start] + new_body + text[end:], True


def issue6():
    # 6.0 静态注册表：记录热门页右侧入口浮层的容器 / 滚动容器
    write_new("smali_classes8/com/bilibili/pegasus/hot/entrance/HotEntranceColumn.smali", HOT_ENTRANCE_COLUMN)

    # 6.1 入口条目布局去掉 scroller/container 的 id（避免与页面浮层 id 重复；条目内入口视图保持 gone）
    rel = "res/layout/bili_pegasus_list_item_hot_rank.xml"
    t = base_text(rel)
    t = sub1(
        t,
        '<com.bilibili.app.comm.list.widget.scroll.ScrollAwareHorizontalScrollView android:id="@id/hot_entrance_scroller"',
        '<com.bilibili.app.comm.list.widget.scroll.ScrollAwareHorizontalScrollView',
        1,
        rel,
    )
    t = sub1(
        t,
        '<androidx.constraintlayout.widget.ConstraintLayout android:id="@id/hot_entrance_container" android:paddingLeft="12.0dp" android:paddingRight="12.0dp"',
        '<androidx.constraintlayout.widget.ConstraintLayout android:paddingLeft="12.0dp" android:paddingRight="12.0dp"',
        1,
        rel,
    )
    put(rel, t)

    # 6.2 热门页布局：右侧新增竖排入口浮层（距右 12dp，宽 76dp）；RecyclerView 隐藏竖向滚动条
    rel = "res/layout/bili_app_promo_hot_layout.xml"
    t = base_text(rel)
    old_tail = "    </FrameLayout>\n</tv.danmaku.bili.widget.swiperefresh.SwipeRefreshLayout>"
    t = sub1(t, old_tail, HOT_OVERLAY + "\n</tv.danmaku.bili.widget.swiperefresh.SwipeRefreshLayout>", 1, rel)
    t = sub1(t, HOT_SCROLLBAR_OLD, HOT_SCROLLBAR_NEW, 1, rel)
    put(rel, t)

    # 6.2b 热门页 tab 布局（bili_app_tab_hot_layout.xml）：同样隐藏 RecyclerView 竖向滚动条
    rel = "res/layout/bili_app_tab_hot_layout.xml"
    patch(rel, [(HOT_SCROLLBAR_OLD, HOT_SCROLLBAR_NEW, 1)])

    # 6.3 热门页 fragment：HD 也插入入口卡片 + 记录浮层引用 + 内容区左右边距
    rel = "smali_classes8/com/bilibili/pegasus/hot/tab/IndexHotFragment.smali"
    t = base_text(rel)
    kq_start = t.find(".method public final Kq(")
    if kq_start < 0:
        raise SystemExit("%sFAIL %s: 找不到 Kq 方法" % (PREFIX, rel))
    kq_end = t.find("\n.end method", kq_start)
    kq = t[kq_start:kq_end]
    if "goto :cond_0" not in kq:
        idx = kq.find("isHDApp(Landroid/content/Context;)Z")
        if idx < 0:
            raise SystemExit("%sFAIL %s: Kq 内找不到 isHDApp" % (PREFIX, rel))
        guard = "if-nez v0, :cond_0"
        gidx = kq.find(guard, idx)
        if gidx < 0:
            raise SystemExit("%sFAIL %s: Kq 内找不到 isHDApp 判断分支" % (PREFIX, rel))
        kq = kq[:gidx] + "goto :cond_0" + kq[gidx + len(guard):]
        t = t[:kq_start] + kq + t[kq_end:]
    t = sub1(t, HOT_PADDING_OLD, HOT_PADDING_NEW, 1, rel)
    t = sub1(t, HOT_ANCHOR, HOT_ANCHOR + HOT_STATICS, 1, rel)
    put(rel, t)

    # 6.4 Helper：i() 改为纵向链，h() 固定容器宽度 match_parent
    rel = "smali_classes8/com/bilibili/pegasus/hot/entrance/HotPageEntranceHelper.smali"
    text = read(rel)
    if "setVerticalChainStyle" in text:
        print(PREFIX + "already applied helper i()")
    else:
        text, ok = _replace_method(
            text,
            ".method private final i(Landroidx/constraintlayout/widget/ConstraintSet;IIIZ)V",
            HELPER_I_VERTICAL,
            rel,
        )
        if not ok:
            raise SystemExit("%sFAIL %s: 找不到 helper i()" % (PREFIX, rel))
        write(rel, text)
        print(PREFIX + "patched helper i()")

    text = read(rel)
    h_start = text.find(".method private final h()V")
    if h_start < 0:
        raise SystemExit("%sFAIL %s: 找不到 helper h()" % (PREFIX, rel))
    h_end = text.find("\n.end method", h_start)
    h = text[h_start:h_end]
    if "const/4 v8, 0x0" in h and "if-lt v0, v1, :cond_0" not in h:
        print(PREFIX + "already applied helper h()")
    else:
        a = h.find("    if-lt v0, v1, :cond_0")
        b = h.find("    :goto_0", a)
        if a < 0 or b < 0:
            raise SystemExit("%sFAIL %s: helper h() 宽度分支片段定位失败" % (PREFIX, rel))
        h = h[:a] + "    const/4 v8, 0x0\n" + h[b + len("    :goto_0"):]
        text = text[:h_start] + h + text[h_end:]
        write(rel, text)
        print(PREFIX + "patched helper h()")

    # 6.5 HotRankCardHolder：改为从静态注册表取浮层容器（onCreateViewHolder 阶段不再查找页面视图），并取消 HD 的 20% 宽度 padding
    rel = "smali_classes8/com/bilibili/pegasus/card/HotRankCard$HotRankCardHolder.smali"
    t = base_text(rel)
    t = sub1(
        t,
        ".method public constructor <init>(Landroid/view/View;)V\n    .locals 9\n",
        ".method public constructor <init>(Landroid/view/View;)V\n    .locals 10\n",
        1,
        rel,
    )
    t = sub1(t, HOT_CTOR_SCROLLER_OLD, HOT_CTOR_SCROLLER_NEW, 1, rel)
    t = sub1(t, HOT_CTOR_CONTAINER_OLD, HOT_CTOR_CONTAINER_NEW, 1, rel)
    t = sub1(
        t,
        "invoke-virtual {v1, v0, v2, v0, v2}, Landroid/view/View;->setPadding(IIII)V",
        "invoke-virtual {v1, v2, v2, v2, v2}, Landroid/view/View;->setPadding(IIII)V",
        1,
        rel,
    )
    put(rel, t)

    # 6.7 热门页（覆盖 promo 布局的 IndexHotFragment 与 tab 布局的 HotPageFragment）：
    #     BaseHotFragment.onViewCreated 中关闭 RecyclerView 竖向滚动条
    rel = "smali_classes8/com/bilibili/pegasus/hot/base/BaseHotFragment.smali"
    t = base_text(rel)
    t = sub1(
        t,
        ".method public onViewCreated(Landroid/view/View;Landroid/os/Bundle;)V\n    .locals 0\n",
        ".method public onViewCreated(Landroid/view/View;Landroid/os/Bundle;)V\n    .locals 2\n",
        1,
        rel,
    )
    t = sub1(
        t,
        "    invoke-virtual {p0}, Lcom/bilibili/pegasus/hot/base/BaseHotFragment;->Yo()V\n\n    .line 57\n    .line 58\n    .line 59\n    return-void\n.end method",
        "    invoke-virtual {p0}, Lcom/bilibili/pegasus/hot/base/BaseHotFragment;->Yo()V\n\n"
        "    invoke-virtual {p0}, Lcom/bilibili/pegasus/promo/BaseListFragment;->jo()Landroidx/recyclerview/widget/RecyclerView;\n\n"
        "    move-result-object v0\n\n"
        "    if-eqz v0, :cond_ui2_hot_sb\n\n"
        "    const/4 v1, 0x0\n\n"
        "    invoke-virtual {v0, v1}, Landroid/view/View;->setVerticalScrollBarEnabled(Z)V\n\n"
        "    :cond_ui2_hot_sb\n"
        "    return-void\n.end method",
        1,
        rel,
    )
    put(rel, t)


# --------------------------------------------------------------------------
# 问题1（补充）：应用内其它同款 Tab 栏（所有 *TabStrip* 点击处理器）同一套平滑切换逻辑
# --------------------------------------------------------------------------
TAB_STRIP_LAYOUTS = [
    "res/layout/bili_app_fragment_pager_container_rank.xml",
    "res/layout/oprt_operation_tab.xml",
]


def _find_smali_files():
    result = []
    for name in sorted(os.listdir(OUT)):
        if not (name == "smali" or name.startswith("smali_classes")):
            continue
        root = os.path.join(OUT, name)
        for dirpath, _dirs, files in os.walk(root):
            for fn in files:
                if fn.endswith(".smali"):
                    result.append(os.path.join(dirpath, fn))
    return result


def issue1_extra():
    # 1) 布局级 pstsTabBackground -> @null
    for rel in TAB_STRIP_LAYOUTS:
        text = read(rel)
        old = 'app:pstsTabBackground="?selectableItemBackground"'
        if old in text:
            write(rel, text.replace(old, 'app:pstsTabBackground="@null"'))
            print(PREFIX + "patched (layout tab bg) " + rel)
        else:
            print(PREFIX + "already applied " + rel)

    # 2) 所有 TabStrip 点击处理器：阈值 3 -> 100（改为始终平滑滑动）
    patched = 0
    for path in _find_smali_files():
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except UnicodeDecodeError:
            continue
        if "viewpager/widget/ViewPager;->setCurrentItem(IZ)V" not in text:
            continue
        if "Ljava/lang/Math;->abs(I)I" not in text:
            continue
        rel = os.path.relpath(path, OUT)
        # 仅在包含 abs 判断的方法内处理
        lines = text.splitlines(True)
        out_lines = []
        method_start = None
        method_has_abs = False
        pending_threshold = None
        changed = False
        for ln in lines:
            stripped = ln.strip()
            if stripped.startswith(".method "):
                method_start = len(out_lines)
                method_has_abs = False
                pending_threshold = None
            elif stripped.startswith(".end method"):
                method_start = None
            elif stripped.startswith("invoke-static") and "Ljava/lang/Math;->abs(I)I" in stripped:
                method_has_abs = True
            elif method_has_abs and stripped.startswith("const/4 v") and stripped.endswith(", 0x3"):
                # 记住候选阈值行索引，等看到 if-ge 再确认
                pending_threshold = len(out_lines)
            elif pending_threshold is not None and stripped.startswith("if-ge"):
                ln = ln.replace("const/4", "const/16").replace(", 0x3", ", 0x64")
                out_lines[pending_threshold] = out_lines[pending_threshold].replace("const/4", "const/16").replace(", 0x3", ", 0x64")
                pending_threshold = None
                changed = True
            out_lines.append(ln)
        if changed:
            backup(rel)
            with open(path, "w", encoding="utf-8") as f:
                f.write("".join(out_lines))
            patched += 1
            print(PREFIX + "patched (tab strip click) " + rel)
    print(PREFIX + "tab strip click patched files: %d" % patched)


# --------------------------------------------------------------------------
# 问题1（动画）：首页 ViewPager 强制平滑切页 + 拉长滚动时长
# --------------------------------------------------------------------------
CHANGE_PAGER_METHODS = """

.method public setCurrentItem(I)V
    .locals 1

    const/4 v0, 0x1

    invoke-super {p0, p1, v0}, Landroidx/viewpager/widget/ViewPager;->setCurrentItem(IZ)V

    return-void
.end method


.method public setCurrentItem(IZ)V
    .locals 0

    const/4 p2, 0x1

    invoke-super {p0, p1, p2}, Landroidx/viewpager/widget/ViewPager;->setCurrentItem(IZ)V

    return-void
.end method
"""


def issue1_anim():
    # 首页 pager：无论调用方传 true/false，一律平滑切换
    rel = "smali_classes7/com/bilibili/lib/homepage/widget/ChangeScrollableViewPager.smali"
    t = base_text(rel)
    if "setCurrentItem(IZ)V" in t:
        put(rel, t)
    else:
        put(rel, t + CHANGE_PAGER_METHODS)

    # ViewPager 每页滑动时长系数 100 -> 160（相邻页 320ms，跨 2 页 480ms，上限仍 600ms）
    patch(
        "smali/androidx/viewpager/widget/ViewPager.smali",
        [("    const/high16 p1, 0x42c80000    # 100.0f\n",
          "    const/high16 p1, 0x43200000    # 160.0f\n", 1)],
    )



# --------------------------------------------------------------------------
# 第三轮迭代（真机复验后返工）
#  - 直播页：装饰器左右边缘统一 8dp（+16dp padding = 24dp）；原 padding 分支因 from_home=true 从未执行
#  - 追番/影视：卡片宽度/间距函数同样 22dp/12dp -> 24dp/24dp（否则与装饰器不一致，右侧只剩 13dp）
#  - 历史记录 Tab：DisableScrollViewPager.setSmoothScroll(false) 把 setCurrentItem(item,true) 退化成瞬切
# --------------------------------------------------------------------------
def issue4_extra():
    # 直播页 ItemDecoration：4dp/5dp/9dp 统一到 8dp
    rel = "smali_classes4/com/bilibili/bililive/videoliveplayer/ui/live/home/LiveHomeFragment$b.smali"
    t = base_text(rel)
    t = sub1(t, "    const/high16 v0, 0x40800000    # 4.0f\n",
             "    const/high16 v0, 0x41000000    # 8.0f\n", 1, rel)
    t = sub1(t, "    const/high16 v0, 0x40a00000    # 5.0f\n",
             "    const/high16 v0, 0x41000000    # 8.0f\n", 1, rel)
    t = sub1(t, "    const/high16 v0, 0x41100000    # 9.0f\n",
             "    const/high16 v0, 0x41000000    # 8.0f\n", 1, rel)
    put(rel, t)

    # 追番/影视：卡片宽度与间距函数常量 22dp/12dp -> 24dp/24dp
    for rel, c22_v0, c22_p2, c12_v0, c12_v1 in (
        ("smali_classes8/com/bilibili/ogv/operation/modular/modules/homecard/HomeCardViewModel.smali", 1, 0, 0, 1),
        ("smali_classes8/com/bilibili/ogv/operation/modular/modules/homecard/HomeCardViewModel$a.smali", 0, 2, 2, 0),
        ("smali_classes8/rf1/c.smali", 1, 0, 0, 1),
        ("smali_classes8/rf1/c$a.smali", 0, 2, 2, 0),
    ):
        t = base_text(rel)
        if c22_v0:
            t = sub1(t, "    const/high16 v0, 0x41b00000    # 22.0f\n",
                     "    const/high16 v0, 0x41c00000    # 24.0f\n", c22_v0, rel)
        if c22_p2:
            t = sub1(t, "    const/high16 p2, 0x41b00000    # 22.0f\n",
                     "    const/high16 p2, 0x41c00000    # 24.0f\n", c22_p2, rel)
        if c12_v0:
            t = sub1(t, "    const/high16 v0, 0x41400000    # 12.0f\n",
                     "    const/high16 v0, 0x41c00000    # 24.0f\n", c12_v0, rel)
        if c12_v1:
            t = sub1(t, "    const/high16 v1, 0x41400000    # 12.0f\n",
                     "    const/high16 v1, 0x41c00000    # 24.0f\n", c12_v1, rel)
        put(rel, t)


def issue9_history_tab():
    # 历史记录 Tab（全部/视频/直播）：setSmoothScroll(false) 让 setCurrentItem(IZ) 忽略 smooth 参数
    rel = "smali_classes23/com/bilibili/app/history/ui/DisableScrollViewPager.smali"
    t = base_text(rel)
    t = sub1(
        t,
        "    .line 1\n    iput-boolean p1, p0, Lcom/bilibili/app/history/ui/DisableScrollViewPager;->b:Z\n",
        "    const/4 p1, 0x1\n\n    iput-boolean p1, p0, Lcom/bilibili/app/history/ui/DisableScrollViewPager;->b:Z\n",
        1,
        rel,
    )
    put(rel, t)


def main():
    os.makedirs(BACKUP, exist_ok=True)
    resources()
    issue1()
    issue1_extra()
    issue1_anim()
    issue2()
    issue4()
    issue4_extra()
    issue6()
    issue9_history_tab()
    print(PREFIX + "全部完成")


if __name__ == "__main__":
    main()
