#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""UI 体验修复第三轮（问题3 播放页简介面板手势 / 问题5 解除横屏锁定 + 竖屏自适应）。幂等：可重复运行。

用法：python3 scripts/apply_ui3_fixes.py
改动前自动把原始文件备份到 work/orig_ui3_backup/<同相对路径>（只备份一次，不覆盖）。
"""
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "work", "apktool-out")
BACKUP = os.path.join(ROOT, "work", "orig_ui3_backup")

PREFIX = "[ui3] "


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
    parent = os.path.dirname(p(rel))
    if not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    with open(p(rel), "w", encoding="utf-8") as f:
        f.write(text)


def rep(rel, old, new):
    """精确替换唯一片段；目标片段已存在则跳过（幂等）。"""
    text = read(rel)
    if new in text:
        print(PREFIX + "already applied " + rel)
        return
    n = text.count(old)
    if n != 1:
        raise SystemExit("%sFAIL %s: 期望匹配 1 次，实际 %d 次: %r" % (PREFIX, rel, n, old[:100]))
    write(rel, text.replace(old, new))
    print(PREFIX + "patched " + rel)


def put(rel, text):
    """写入脚本生成的新文件（非原包文件，不做备份）；内容一致则跳过。"""
    target = p(rel)
    if os.path.exists(target):
        with open(target, encoding="utf-8") as f:
            if f.read() == text:
                print(PREFIX + "already applied " + rel)
                return
    parent = os.path.dirname(target)
    if not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    with open(target, "w", encoding="utf-8") as f:
        f.write(text)
    print(PREFIX + "wrote " + rel)


def append_method(rel, marker, method):
    if marker in read(rel):
        print(PREFIX + "already applied " + rel)
        return
    text = read(rel)
    if not text.rstrip().endswith(".end method"):
        raise SystemExit("%sFAIL %s: 文件末尾不是 .end method" % (PREFIX, rel))
    write(rel, text.rstrip() + "\n\n" + method)
    print(PREFIX + "patched " + rel)


def add_dimens(rel, items):
    """items: [(name, value)] 追加到 </resources> 之前。"""
    text = read(rel)
    add = []
    for name, val in items:
        if 'name="%s"' % name in text:
            continue
        add.append('    <dimen name="%s">%s</dimen>' % (name, val))
    if not add:
        print(PREFIX + "already applied " + rel)
        return
    if text.count("</resources>") != 1:
        raise SystemExit("%sFAIL %s: </resources> 不唯一" % (PREFIX, rel))
    write(rel, text.replace("</resources>", "\n".join(add) + "\n</resources>"))
    print(PREFIX + "patched " + rel)


# --------------------------------------------------------------------------
# 资源：搜索框宽度 + 竖屏（values-port）+ 我的页侧栏宽度
# --------------------------------------------------------------------------
VALUES_PORT_DIMENS = """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <dimen name="bili_home_search_width">120.0dp</dimen>
    <dimen name="bili_mine_sidebar_width">220.0dp</dimen>
</resources>
"""


def resources():
    add_dimens("res/values/dimens.xml", [("bili_home_search_width", "210.0dp")])
    put("res/values-port/dimens.xml", VALUES_PORT_DIMENS)
    rep(
        "res/layout/bili_app_fragment_main_hd.xml",
        'android:visibility="gone" android:layout_width="210.0dp" android:layout_height="30.0dp"',
        'android:visibility="gone" android:layout_width="@dimen/bili_home_search_width" android:layout_height="30.0dp"',
    )


# --------------------------------------------------------------------------
# 问题5-a：Manifest 解除横屏锁定
# --------------------------------------------------------------------------
def manifest():
    rel = "AndroidManifest.xml"
    rep(
        rel,
        'android:name="tv.danmaku.bili.MainActivityV2" android:screenOrientation="userLandscape"',
        'android:name="tv.danmaku.bili.MainActivityV2" android:screenOrientation="fullUser"',
    )
    rep(
        rel,
        'android:name="com.bilibili.app.authorspace.ui.AuthorSpaceActivity" android:parentActivityName="tv.danmaku.bili.MainActivityV2" android:screenOrientation="userLandscape"',
        'android:name="com.bilibili.app.authorspace.ui.AuthorSpaceActivity" android:parentActivityName="tv.danmaku.bili.MainActivityV2" android:screenOrientation="fullUser"',
    )
    # 缺陷 A：MainActivityV2 声明 configChanges（保留 uiMode），旋转改为 onConfigurationChanged 主动 recreate
    rep(
        rel,
        'android:configChanges="uiMode" android:exported="true" android:label="@string/app_name" android:launchMode="singleTop" android:name="tv.danmaku.bili.MainActivityV2"',
        'android:configChanges="uiMode|orientation|screenSize|screenLayout|smallestScreenSize" android:exported="true" android:label="@string/app_name" android:launchMode="singleTop" android:name="tv.danmaku.bili.MainActivityV2"',
    )


# --------------------------------------------------------------------------
# 问题5-b：BaseAppCompatActivity.onCreate 运行时强锁横屏（setRequestedOrientation(11)）
#            仅豁免 MainActivityV2 / AuthorSpaceActivity，其它 Activity 保持原行为
# --------------------------------------------------------------------------
BASE_OLD = """    if-eq v0, v1, :cond_0

    .line 12
    .line 13
    const/16 v0, 0xb"""

BASE_NEW = """    if-eq v0, v1, :cond_0

    instance-of v0, p0, Ltv/danmaku/bili/MainActivityV2;

    if-nez v0, :cond_0

    instance-of v0, p0, Lcom/bilibili/app/authorspace/ui/AuthorSpaceActivity;

    if-nez v0, :cond_0

    .line 12
    .line 13
    const/16 v0, 0xb"""


BASE_ONCONFIG_OLD = """    :cond_0
    invoke-super {p0, p1}, Landroidx/appcompat/app/AppCompatActivity;->onConfigurationChanged(Landroid/content/res/Configuration;)V

    .line 17
    .line 18
    .line 19
    return-void
.end method"""

BASE_ONCONFIG_NEW = """    :cond_0
    invoke-super {p0, p1}, Landroidx/appcompat/app/AppCompatActivity;->onConfigurationChanged(Landroid/content/res/Configuration;)V

    invoke-static {p0, p1}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->onConfigChanged(Landroid/app/Activity;Landroid/content/res/Configuration;)V

    .line 17
    .line 18
    .line 19
    return-void
.end method"""

BASE_ONCREATE_TAIL_OLD = """    invoke-virtual {p0, p1}, Landroid/app/Activity;->setTaskDescription(Landroid/app/ActivityManager$TaskDescription;)V

    .line 52
    .line 53
    .line 54
    return-void
.end method"""

BASE_ONCREATE_TAIL_NEW = """    invoke-virtual {p0, p1}, Landroid/app/Activity;->setTaskDescription(Landroid/app/ActivityManager$TaskDescription;)V

    invoke-static {p0}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->initBaseline(Landroid/app/Activity;)V

    .line 52
    .line 53
    .line 54
    return-void
.end method"""


def base_activity():
    rel = "smali_classes7/com/bilibili/lib/ui/BaseAppCompatActivity.smali"
    rep(rel, BASE_OLD, BASE_NEW)
    rep(rel, BASE_ONCONFIG_OLD, BASE_ONCONFIG_NEW)
    rep(rel, BASE_ONCREATE_TAIL_OLD, BASE_ONCREATE_TAIL_NEW)


# --------------------------------------------------------------------------
# 问题5-b2：spy 生成的 android_app_Activity 混入（BaseOrientationActivity_onCreate）
#            也会无条件 setRequestedOrientation(0xb)，同样只豁免那两个 Activity
#            （.locals 3，instance-of 结果放 v2，不覆盖 p0/p1）
# --------------------------------------------------------------------------
BASE_ORIENTATION_METHOD = """.method private com_bilibili_lib_ui_BaseOrientationActivity_onCreate(Landroid/os/Bundle;)V
    .locals 3
    .param p1    # Landroid/os/Bundle;
        .annotation build Lorg/jetbrains/annotations/Nullable;
        .end annotation
    .end param

    .line 1
    const/4 v2, 0x0

    sget v0, Landroid/os/Build$VERSION;->SDK_INT:I

    .line 2
    .line 3
    const/16 v1, 0x1a

    .line 4
    .line 5
    if-eq v0, v1, :cond_0

    instance-of v2, p0, Ltv/danmaku/bili/MainActivityV2;

    if-nez v2, :cond_0

    instance-of v2, p0, Lcom/bilibili/app/authorspace/ui/AuthorSpaceActivity;

    if-nez v2, :cond_0

    .line 6
    .line 7
    const/16 v0, 0xb

    .line 8
    .line 9
    invoke-virtual {p0, v0}, Landroid/app/Activity;->setRequestedOrientation(I)V

    .line 10
    .line 11
    .line 12
    :cond_0
    invoke-direct {p0, p1}, Lcom/bilibili/lib/spy/generated/android_app_Activity;->com_bilibili_lib_ui_mixin_MixinLogActivity_onCreate(Landroid/os/Bundle;)V

    .line 13
    .line 14
    .line 15
    return-void
.end method"""


def base_orientation_mixin():
    rel = "smali_classes7/com/bilibili/lib/spy/generated/android_app_Activity.smali"
    text = read(rel)
    if "instance-of v2, p0, Ltv/danmaku/bili/MainActivityV2;" in text:
        print(PREFIX + "already applied " + rel)
        return
    head = ".method private com_bilibili_lib_ui_BaseOrientationActivity_onCreate(Landroid/os/Bundle;)V"
    start = text.find(head)
    if start < 0:
        raise SystemExit("%sFAIL %s: 找不到 BaseOrientationActivity_onCreate" % (PREFIX, rel))
    end = text.find(".end method", start)
    if end < 0:
        raise SystemExit("%sFAIL %s: 找不到 .end method" % (PREFIX, rel))
    end += len(".end method")
    write(rel, text[:start] + BASE_ORIENTATION_METHOD + text[end:])
    print(PREFIX + "patched " + rel)


# --------------------------------------------------------------------------
# 问题3：播放页右侧简介面板手势（HDIntroPanelSwipeHelper + Activity.dispatchTouchEvent）
# --------------------------------------------------------------------------
SWIPE_CLS = "Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;"

SWIPE_HELPER_RAW = """.class public final Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;
.super Ljava/lang/Object;
.source "BL"


# static fields
.field private static dirSlop:F

.field private static downX:F

.field private static downY:F

.field private static expanded:Z

.field private static panelDir:Z

.field private static pending:Ljava/util/ArrayList;

.field private static replaying:Z

.field private static slop:F

.field private static tracking:Z

.field private static triggered:Z


# direct methods
.method public constructor <init>()V
    .locals 0

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    return-void
.end method

.method private static addHeld(Landroid/view/MotionEvent;)V
    .locals 2

    if-nez p0, :cond_ui3_ah_go

    return-void

    :cond_ui3_ah_go
    sget-object v0, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->pending:Ljava/util/ArrayList;

    if-nez v0, :cond_ui3_ah_list

    new-instance v0, Ljava/util/ArrayList;

    invoke-direct {v0}, Ljava/util/ArrayList;-><init>()V

    sput-object v0, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->pending:Ljava/util/ArrayList;

    :cond_ui3_ah_list
    invoke-static {p0}, Landroid/view/MotionEvent;->obtain(Landroid/view/MotionEvent;)Landroid/view/MotionEvent;

    move-result-object v1

    if-nez v1, :cond_ui3_ah_add

    return-void

    :cond_ui3_ah_add
    invoke-virtual {v0, v1}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z

    return-void
.end method

.method private static discardHeld()V
    .locals 3

    sget-object v0, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->pending:Ljava/util/ArrayList;

    const/4 v1, 0x0

    if-nez v0, :cond_ui3_dh_go

    sput-boolean v1, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->replaying:Z

    return-void

    :cond_ui3_dh_go
    invoke-virtual {v0}, Ljava/util/ArrayList;->size()I

    move-result v1

    :cond_ui3_dh_loop
    if-lez v1, :cond_ui3_dh_end

    add-int/lit8 v1, v1, -0x1

    invoke-virtual {v0, v1}, Ljava/util/ArrayList;->remove(I)Ljava/lang/Object;

    move-result-object v2

    check-cast v2, Landroid/view/MotionEvent;

    if-nez v2, :cond_ui3_dh_rec

    goto :cond_ui3_dh_loop

    :cond_ui3_dh_rec
    invoke-virtual {v2}, Landroid/view/MotionEvent;->recycle()V

    goto :cond_ui3_dh_loop

    :cond_ui3_dh_end
    invoke-virtual {v0}, Ljava/util/ArrayList;->clear()V

    const/4 v1, 0x0

    sput-boolean v1, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->replaying:Z

    return-void
.end method

.method public static nextReplay()Landroid/view/MotionEvent;
    .locals 3

    const/4 v1, 0x0

    sget-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->replaying:Z

    if-nez v2, :cond_ui3_nr_ready

    return-object v1

    :cond_ui3_nr_ready
    sget-object v0, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->pending:Ljava/util/ArrayList;

    if-nez v0, :cond_ui3_nr_list

    const/4 v2, 0x0

    sput-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->replaying:Z

    return-object v1

    :cond_ui3_nr_list
    invoke-virtual {v0}, Ljava/util/ArrayList;->isEmpty()Z

    move-result v2

    if-eqz v2, :cond_ui3_nr_item

    const/4 v2, 0x0

    sput-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->replaying:Z

    return-object v1

    :cond_ui3_nr_item
    const/4 v2, 0x0

    invoke-virtual {v0, v2}, Ljava/util/ArrayList;->remove(I)Ljava/lang/Object;

    move-result-object v0

    check-cast v0, Landroid/view/MotionEvent;

    return-object v0
.end method

.method private static startReplay(Landroid/view/MotionEvent;)V
    .locals 1

    invoke-static {p0}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->addHeld(Landroid/view/MotionEvent;)V

    const/4 v0, 0x1

    sput-boolean v0, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->replaying:Z

    const/4 v0, 0x0

    sput-boolean v0, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->tracking:Z

    sput-boolean v0, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->triggered:Z

    sput-boolean v0, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->panelDir:Z

    return-void
.end method

.method public static onTouch(Landroid/app/Activity;Landroid/view/MotionEvent;)Z
    .locals 12

    const/4 v0, 0x0

    if-nez p0, :cond_ui3_args_ok

    return v0

    :cond_ui3_args_ok
    if-nez p1, :cond_ui3_event_ok

    return v0

    :cond_ui3_event_ok
    invoke-virtual {p1}, Landroid/view/MotionEvent;->getActionMasked()I

    move-result v1

    if-nez v1, :cond_ui3_not_down

    invoke-static {}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->discardHeld()V

    const/4 v2, 0x0

    sput-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->triggered:Z

    sput-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->tracking:Z

    sput-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->panelDir:Z

    sput-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->replaying:Z

    const v3, 0x7f090931

    invoke-virtual {p0, v3}, Landroid/app/Activity;->findViewById(I)Landroid/view/View;

    move-result-object v3

    if-nez v3, :cond_ui3_content_ok

    return v0

    :cond_ui3_content_ok
    const v2, 0x7f090978

    invoke-virtual {p0, v2}, Landroid/app/Activity;->findViewById(I)Landroid/view/View;

    move-result-object v4

    if-nez v4, :cond_ui3_coord_ok

    return v0

    :cond_ui3_coord_ok
    invoke-virtual {v3}, Landroid/view/View;->getVisibility()I

    move-result v5

    const/4 v6, 0x0

    if-nez v5, :cond_ui3_exp_ok

    const/4 v6, 0x1

    :cond_ui3_exp_ok
    sput-boolean v6, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->expanded:Z

    invoke-virtual {p1}, Landroid/view/MotionEvent;->getX()F

    move-result v7

    invoke-virtual {p1}, Landroid/view/MotionEvent;->getY()F

    move-result v8

    sput v7, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->downX:F

    sput v8, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->downY:F

    invoke-virtual {p0}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;

    move-result-object v5

    if-nez v5, :cond_ui3_res_ok

    return v0

    :cond_ui3_res_ok
    invoke-virtual {v5}, Landroid/content/res/Resources;->getDisplayMetrics()Landroid/util/DisplayMetrics;

    move-result-object v5

    if-nez v5, :cond_ui3_dm_ok

    return v0

    :cond_ui3_dm_ok
    iget v5, v5, Landroid/util/DisplayMetrics;->density:F

    const v9, 0x42000000    # 32.0f

    mul-float v10, v5, v9

    sput v10, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->slop:F

    const v9, 0x41000000    # 8.0f

    mul-float v10, v5, v9

    sput v10, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->dirSlop:F

    if-eqz v6, :cond_ui3_down_collapsed

    const/4 v5, 0x2

    new-array v5, v5, [I

    invoke-virtual {v3, v5}, Landroid/view/View;->getLocationInWindow([I)V

    const/4 v9, 0x0

    aget v5, v5, v9

    int-to-float v5, v5

    cmpg-float v9, v7, v5

    if-gez v9, :cond_ui3_down_reject

    goto :cond_ui3_down_potential

    :cond_ui3_down_collapsed
    invoke-virtual {p0}, Landroid/app/Activity;->getWindow()Landroid/view/Window;

    move-result-object v5

    if-nez v5, :cond_ui3_win_ok

    return v0

    :cond_ui3_win_ok
    invoke-virtual {v5}, Landroid/view/Window;->getDecorView()Landroid/view/View;

    move-result-object v5

    if-nez v5, :cond_ui3_decor_ok

    return v0

    :cond_ui3_decor_ok
    invoke-virtual {v5}, Landroid/view/View;->getWidth()I

    move-result v5

    int-to-float v5, v5

    const v9, 0x3f4ccccd    # 0.8f

    mul-float/2addr v5, v9

    cmpl-float v9, v7, v5

    if-lez v9, :cond_ui3_down_reject

    goto :cond_ui3_down_potential

    :cond_ui3_down_reject
    return v0

    :cond_ui3_down_potential
    const/4 v5, 0x1

    sput-boolean v5, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->tracking:Z

    invoke-static {p1}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->addHeld(Landroid/view/MotionEvent;)V

    const/4 v0, 0x1

    return v0

    :cond_ui3_not_down
    sget-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->tracking:Z

    if-nez v2, :cond_ui3_nt_go

    const/4 v0, 0x0

    return v0

    :cond_ui3_nt_go
    sget-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->triggered:Z

    if-eqz v2, :cond_ui3_not_triggered

    const/4 v2, 0x1

    if-eq v1, v2, :cond_ui3_trig_end

    const/4 v2, 0x3

    if-eq v1, v2, :cond_ui3_trig_end

    goto :cond_ui3_consume

    :cond_ui3_trig_end
    const/4 v2, 0x0

    sput-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->tracking:Z

    sput-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->triggered:Z

    sput-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->panelDir:Z

    :cond_ui3_consume
    const/4 v0, 0x1

    return v0

    :cond_ui3_not_triggered
    const/4 v2, 0x2

    if-eq v1, v2, :cond_ui3_move

    const/4 v2, 0x1

    if-eq v1, v2, :cond_ui3_up

    const/4 v2, 0x3

    if-eq v1, v2, :cond_ui3_cancel

    invoke-static {p1}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->startReplay(Landroid/view/MotionEvent;)V

    const/4 v0, 0x1

    return v0

    :cond_ui3_cancel
    invoke-static {}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->discardHeld()V

    const/4 v2, 0x0

    sput-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->tracking:Z

    sput-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->panelDir:Z

    const/4 v0, 0x1

    return v0

    :cond_ui3_up
    sget-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->panelDir:Z

    if-nez v2, :cond_ui3_up_swallow

    invoke-static {p1}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->startReplay(Landroid/view/MotionEvent;)V

    const/4 v0, 0x1

    return v0

    :cond_ui3_up_swallow
    invoke-static {}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->discardHeld()V

    const/4 v2, 0x0

    sput-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->tracking:Z

    sput-boolean v2, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->panelDir:Z

    const/4 v0, 0x1

    return v0

    :cond_ui3_move
    invoke-virtual {p1}, Landroid/view/MotionEvent;->getPointerCount()I

    move-result v2

    const/4 v3, 0x1

    if-le v2, v3, :cond_ui3_single

    invoke-static {p1}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->startReplay(Landroid/view/MotionEvent;)V

    const/4 v0, 0x1

    return v0

    :cond_ui3_single
    invoke-virtual {p1}, Landroid/view/MotionEvent;->getX()F

    move-result v2

    sget v3, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->downX:F

    sub-float/2addr v2, v3

    invoke-virtual {p1}, Landroid/view/MotionEvent;->getY()F

    move-result v4

    sget v3, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->downY:F

    sub-float/2addr v4, v3

    invoke-static {v2}, Ljava/lang/Math;->abs(F)F

    move-result v5

    invoke-static {v4}, Ljava/lang/Math;->abs(F)F

    move-result v6

    sget-boolean v3, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->panelDir:Z

    if-nez v3, :cond_ui3_move_decided

    sget v7, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->dirSlop:F

    cmpg-float v8, v5, v7

    if-gez v8, :cond_ui3_decide

    cmpg-float v8, v6, v7

    if-gez v8, :cond_ui3_decide

    invoke-static {p1}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->addHeld(Landroid/view/MotionEvent;)V

    const/4 v0, 0x1

    return v0

    :cond_ui3_decide
    const v7, 0x3fb33333    # 1.4f

    mul-float v8, v6, v7

    cmpg-float v7, v5, v8

    if-ltz v7, :cond_ui3_other_gesture

    sget-boolean v7, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->expanded:Z

    const/high16 v8, 0x0    # 0.0f

    if-eqz v7, :cond_ui3_dir_collapsed

    cmpl-float v7, v2, v8

    if-lez v7, :cond_ui3_other_gesture

    goto :cond_ui3_dir_panel

    :cond_ui3_dir_collapsed
    cmpg-float v7, v2, v8

    if-gtz v7, :cond_ui3_other_gesture

    goto :cond_ui3_dir_panel

    :cond_ui3_other_gesture
    invoke-static {p1}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->startReplay(Landroid/view/MotionEvent;)V

    const/4 v0, 0x1

    return v0

    :cond_ui3_dir_panel
    const/4 v3, 0x1

    sput-boolean v3, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->panelDir:Z

    :cond_ui3_move_decided
    sget v7, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->slop:F

    cmpg-float v8, v5, v7

    if-ltz v8, :cond_ui3_keep_hold

    sget-boolean v7, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->expanded:Z

    if-eqz v7, :cond_ui3_trig_expand

    const/4 v7, 0x1

    invoke-static {p0, v7}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->setCollapsed(Landroid/app/Activity;Z)V

    goto :cond_ui3_trig_done

    :cond_ui3_trig_expand
    const/4 v7, 0x0

    invoke-static {p0, v7}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->setCollapsed(Landroid/app/Activity;Z)V

    :cond_ui3_trig_done
    const/4 v7, 0x1

    sput-boolean v7, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->triggered:Z

    invoke-static {}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->discardHeld()V

    const/4 v0, 0x1

    return v0

    :cond_ui3_keep_hold
    invoke-static {p1}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->addHeld(Landroid/view/MotionEvent;)V

    const/4 v0, 0x1

    return v0
.end method

.method private static setCollapsed(Landroid/app/Activity;Z)V
    .locals 0

    # Drawer animation (coordinator width + panel slide, 280ms Decelerate) lives in HDPanelAnimator (extra classesN.dex).
    # It always finishes by re-applying the original stable LayoutParams (expanded or collapsed).
    invoke-static {p0, p1}, Lcom/bilibili/ship/theseus/hd/detail/HDPanelAnimator;->setCollapsed(Landroid/app/Activity;Z)V

    return-void
.end method
"""
SWIPE_DISPATCH_METHOD = """.method public dispatchTouchEvent(Landroid/view/MotionEvent;)Z
    .locals 3

    invoke-static {p0, p1}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->onTouch(Landroid/app/Activity;Landroid/view/MotionEvent;)Z

    move-result v0

    if-eqz v0, :cond_ui3_super_dispatch

    invoke-static {}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->nextReplay()Landroid/view/MotionEvent;

    move-result-object v1

    :cond_ui3_replay_loop
    if-nez v1, :cond_ui3_replay_body

    goto :cond_ui3_consumed

    :cond_ui3_replay_body
    invoke-super {p0, v1}, Lcom/bilibili/ship/theseus/hd/detail/d;->dispatchTouchEvent(Landroid/view/MotionEvent;)Z

    invoke-virtual {v1}, Landroid/view/MotionEvent;->recycle()V

    invoke-static {}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->nextReplay()Landroid/view/MotionEvent;

    move-result-object v1

    goto :cond_ui3_replay_loop

    :cond_ui3_consumed
    const/4 v0, 0x1

    return v0

    :cond_ui3_super_dispatch
    invoke-super {p0, p1}, Lcom/bilibili/ship/theseus/hd/detail/d;->dispatchTouchEvent(Landroid/view/MotionEvent;)Z

    move-result v0

    return v0
.end method"""

SWIPE_DISPATCH_OLD = """.method public dispatchTouchEvent(Landroid/view/MotionEvent;)Z
    .locals 2

    invoke-static {p0, p1}, Lcom/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper;->onTouch(Landroid/app/Activity;Landroid/view/MotionEvent;)Z

    move-result v0

    if-eqz v0, :cond_ui3_super_dispatch

    const/4 v0, 0x1

    return v0

    :cond_ui3_super_dispatch
    invoke-super {p0, p1}, Lcom/bilibili/ship/theseus/hd/detail/d;->dispatchTouchEvent(Landroid/view/MotionEvent;)Z

    move-result v0

    return v0
.end method"""


def issue3():
    put(
        "smali_classes9/com/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper.smali",
        SWIPE_HELPER_RAW.replace("@@CLS@@", SWIPE_CLS),
    )
    rel = "smali_classes9/com/bilibili/ship/theseus/hd/detail/HDUnitedBizDetailsActivity.smali"
    text = read(rel)
    if SWIPE_DISPATCH_METHOD in text:
        print(PREFIX + "already applied " + rel)
    elif SWIPE_DISPATCH_OLD in text:
        write(rel, text.replace(SWIPE_DISPATCH_OLD, SWIPE_DISPATCH_METHOD))
        print(PREFIX + "patched " + rel)
    else:
        append_method(rel, "HDIntroPanelSwipeHelper;->onTouch", SWIPE_DISPATCH_METHOD)


# --------------------------------------------------------------------------
# 问题5-c：方向适配助手（竖屏判定 / 推荐网格列数 / 我的页内容让位）
# --------------------------------------------------------------------------
ORIENT_HELPER = """.class public final Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;
.super Ljava/lang/Object;
.source "BL"


# static fields
.field private static hasLast:Z

.field private static lastOrientation:I

.field private static lastWidthDp:I

.field private static lastHeightDp:I

.field private static pending:Z


# direct methods
.method public constructor <init>()V
    .locals 0

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    return-void
.end method

.method public static isPortrait(Landroid/content/Context;)Z
    .locals 3

    const/4 v0, 0x0

    if-nez p0, :cond_ui3_ctx

    return v0

    :cond_ui3_ctx
    invoke-virtual {p0}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;

    move-result-object v1

    if-nez v1, :cond_ui3_res

    return v0

    :cond_ui3_res
    invoke-virtual {v1}, Landroid/content/res/Resources;->getConfiguration()Landroid/content/res/Configuration;

    move-result-object v1

    if-nez v1, :cond_ui3_cfg

    return v0

    :cond_ui3_cfg
    iget v1, v1, Landroid/content/res/Configuration;->orientation:I

    const/4 v2, 0x1

    if-ne v1, v2, :cond_ui3_done

    move v0, v2

    :cond_ui3_done
    return v0
.end method

.method public static pegasusSpanCount()I
    .locals 2

    invoke-static {}, Landroid/content/res/Resources;->getSystem()Landroid/content/res/Resources;

    move-result-object v0

    if-nez v0, :cond_ui3_ps_res

    const/4 v0, 0x4

    return v0

    :cond_ui3_ps_res
    invoke-virtual {v0}, Landroid/content/res/Resources;->getConfiguration()Landroid/content/res/Configuration;

    move-result-object v0

    if-nez v0, :cond_ui3_ps_cfg

    const/4 v0, 0x4

    return v0

    :cond_ui3_ps_cfg
    iget v0, v0, Landroid/content/res/Configuration;->orientation:I

    const/4 v1, 0x1

    if-ne v0, v1, :cond_ui3_ps_land

    const/4 v0, 0x3

    return v0

    :cond_ui3_ps_land
    const/4 v0, 0x4

    return v0
.end method

.method public static mineContentPadDp(Landroid/content/Context;)F
    .locals 1

    invoke-static {p0}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->isPortrait(Landroid/content/Context;)Z

    move-result v0

    if-eqz v0, :cond_ui3_pad_land

    const v0, 0x438c0000    # 280.0f

    return v0

    :cond_ui3_pad_land
    const v0, 0x43a20000    # 324.0f

    return v0
.end method

.method public static isPortraitApp()Z
    .locals 2

    invoke-static {}, Landroid/content/res/Resources;->getSystem()Landroid/content/res/Resources;

    move-result-object v0

    if-nez v0, :cond_ui3_pa_res

    const/4 v0, 0x0

    return v0

    :cond_ui3_pa_res
    invoke-virtual {v0}, Landroid/content/res/Resources;->getConfiguration()Landroid/content/res/Configuration;

    move-result-object v0

    if-nez v0, :cond_ui3_pa_cfg

    const/4 v0, 0x0

    return v0

    :cond_ui3_pa_cfg
    iget v0, v0, Landroid/content/res/Configuration;->orientation:I

    const/4 v1, 0x1

    if-ne v0, v1, :cond_ui3_pa_land

    const/4 v0, 0x1

    return v0

    :cond_ui3_pa_land
    const/4 v0, 0x0

    return v0
.end method

.method public static cardCols6()I
    .locals 1

    invoke-static {}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->isPortraitApp()Z

    move-result v0

    if-eqz v0, :cond_ui3_cc6_land

    const/4 v0, 0x3

    return v0

    :cond_ui3_cc6_land
    const/4 v0, 0x6

    return v0
.end method

.method public static cardGaps6()I
    .locals 1

    invoke-static {}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->isPortraitApp()Z

    move-result v0

    if-eqz v0, :cond_ui3_cg6_land

    const/4 v0, 0x2

    return v0

    :cond_ui3_cg6_land
    const/4 v0, 0x5

    return v0
.end method

.method public static cardCols4()I
    .locals 1

    invoke-static {}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->isPortraitApp()Z

    move-result v0

    if-eqz v0, :cond_ui3_cc4_land

    const/4 v0, 0x2

    return v0

    :cond_ui3_cc4_land
    const/4 v0, 0x4

    return v0
.end method

.method public static cardGaps4()I
    .locals 1

    invoke-static {}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->isPortraitApp()Z

    move-result v0

    if-eqz v0, :cond_ui3_cg4_land

    const/4 v0, 0x1

    return v0

    :cond_ui3_cg4_land
    const/4 v0, 0x3

    return v0
.end method

.method public static isTracked(Landroid/app/Activity;)Z
    .locals 1

    if-nez p0, :cond_ui3_it_chk

    const/4 v0, 0x0

    return v0

    :cond_ui3_it_chk
    instance-of v0, p0, Ltv/danmaku/bili/MainActivityV2;

    if-nez v0, :cond_ui3_it_yes

    instance-of v0, p0, Lcom/bilibili/app/authorspace/ui/AuthorSpaceActivity;

    if-nez v0, :cond_ui3_it_yes

    const/4 v0, 0x0

    return v0

    :cond_ui3_it_yes
    const/4 v0, 0x1

    return v0
.end method

.method public static initBaseline(Landroid/app/Activity;)V
    .locals 3

    invoke-static {p0}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->isTracked(Landroid/app/Activity;)Z

    move-result v0

    if-nez v0, :cond_ui3_ib_go

    return-void

    :cond_ui3_ib_go
    invoke-virtual {p0}, Landroid/app/Activity;->getResources()Landroid/content/res/Resources;

    move-result-object v0

    if-nez v0, :cond_ui3_ib_res

    return-void

    :cond_ui3_ib_res
    invoke-virtual {v0}, Landroid/content/res/Resources;->getConfiguration()Landroid/content/res/Configuration;

    move-result-object v0

    if-nez v0, :cond_ui3_ib_cfg

    return-void

    :cond_ui3_ib_cfg
    const/4 v1, 0x1

    sput-boolean v1, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->hasLast:Z

    const/4 v1, 0x0

    sput-boolean v1, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->pending:Z

    iget v1, v0, Landroid/content/res/Configuration;->orientation:I

    sput v1, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->lastOrientation:I

    iget v1, v0, Landroid/content/res/Configuration;->screenWidthDp:I

    sput v1, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->lastWidthDp:I

    iget v1, v0, Landroid/content/res/Configuration;->screenHeightDp:I

    sput v1, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->lastHeightDp:I

    return-void
.end method

.method public static onConfigChanged(Landroid/app/Activity;Landroid/content/res/Configuration;)V
    .locals 5

    invoke-static {p0}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->isTracked(Landroid/app/Activity;)Z

    move-result v0

    if-nez v0, :cond_ui3_occ_go

    return-void

    :cond_ui3_occ_go
    if-nez p1, :cond_ui3_occ_cfg

    return-void

    :cond_ui3_occ_cfg
    iget v0, p1, Landroid/content/res/Configuration;->orientation:I

    iget v1, p1, Landroid/content/res/Configuration;->screenWidthDp:I

    iget v2, p1, Landroid/content/res/Configuration;->screenHeightDp:I

    sget-boolean v3, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->hasLast:Z

    if-nez v3, :cond_ui3_occ_cmp

    const/4 v3, 0x1

    sput-boolean v3, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->hasLast:Z

    sput v0, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->lastOrientation:I

    sput v1, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->lastWidthDp:I

    sput v2, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->lastHeightDp:I

    return-void

    :cond_ui3_occ_cmp
    sget v3, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->lastOrientation:I

    if-ne v0, v3, :cond_ui3_occ_changed

    sget v3, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->lastWidthDp:I

    if-ne v1, v3, :cond_ui3_occ_changed

    sget v3, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->lastHeightDp:I

    if-ne v2, v3, :cond_ui3_occ_changed

    return-void

    :cond_ui3_occ_changed
    sput v0, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->lastOrientation:I

    sput v1, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->lastWidthDp:I

    sput v2, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->lastHeightDp:I

    sget-boolean v3, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->pending:Z

    if-nez v3, :cond_ui3_occ_ret

    const/4 v3, 0x1

    sput-boolean v3, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->pending:Z

    invoke-virtual {p0}, Landroid/app/Activity;->isFinishing()Z

    move-result v3

    if-eqz v3, :cond_ui3_occ_post

    const/4 v3, 0x0

    sput-boolean v3, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->pending:Z

    return-void

    :cond_ui3_occ_post
    new-instance v3, Landroid/os/Handler;

    invoke-static {}, Landroid/os/Looper;->getMainLooper()Landroid/os/Looper;

    move-result-object v4

    invoke-direct {v3, v4}, Landroid/os/Handler;-><init>(Landroid/os/Looper;)V

    new-instance v4, Ltv/danmaku/bilibilihd/ui/HDUiRecreateRunnable;

    invoke-direct {v4, p0}, Ltv/danmaku/bilibilihd/ui/HDUiRecreateRunnable;-><init>(Landroid/app/Activity;)V

    invoke-virtual {v3, v4}, Landroid/os/Handler;->post(Ljava/lang/Runnable;)Z

    :cond_ui3_occ_ret
    return-void
.end method

.method public static clearPending()V
    .locals 1

    const/4 v0, 0x0

    sput-boolean v0, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->pending:Z

    return-void
.end method
"""


def orientation_helper():
    put("smali_classes16/tv/danmaku/bilibilihd/ui/HDUiOrientationHelper.smali", ORIENT_HELPER)

    rel = "smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController.smali"
    rep(
        rel,
        "    const v2, 0x43a20000    # 324.0f\n\n    mul-float/2addr v1, v2",
        "    invoke-virtual {p3}, Landroid/view/View;->getContext()Landroid/content/Context;\n\n"
        "    move-result-object v2\n\n"
        "    invoke-static {v2}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->mineContentPadDp(Landroid/content/Context;)F\n\n"
        "    move-result v2\n\n"
        "    mul-float/2addr v1, v2",
    )


def issue5_grids():
    # 推荐：PegasusExtKt.b() 作为 SafeGridLayoutManager 的 spanCount（横屏 4 / 竖屏 3）
    rel = "smali_classes8/com/bilibili/pegasus/ext/PegasusExtKt.smali"
    text = read(rel)
    if "HDUiOrientationHelper;->pegasusSpanCount" in text:
        print(PREFIX + "already applied " + rel)
    else:
        start = text.find(".method public static final b()I")
        if start < 0:
            raise SystemExit("%sFAIL %s: 找不到 b()I 方法" % (PREFIX, rel))
        end = text.find(".end method", start)
        if end < 0:
            raise SystemExit("%sFAIL %s: 找不到 b()I 的 .end method" % (PREFIX, rel))
        end += len(".end method")
        new_method = (
            ".method public static final b()I\n"
            "    .locals 1\n\n"
            "    invoke-static {}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->pegasusSpanCount()I\n\n"
            "    move-result v0\n\n"
            "    return v0\n"
            ".end method"
        )
        write(rel, text[:start] + new_method + text[end:])
        print(PREFIX + "patched " + rel)

    # 直播：HD 4 列 → 竖屏 3 列
    rep(
        "smali_classes4/com/bilibili/bililive/videoliveplayer/ui/live/home/LiveHomeFragment.smali",
        """    if-eqz v4, :cond_3

    .line 51
    .line 52
    const/4 v4, 0x4

    .line 53
    goto :goto_0

    .line 54
    :cond_3
    const/4 v4, 0x2

    .line 55
    :goto_0""",
        """    if-eqz v4, :cond_3

    invoke-virtual/range {p0 .. p0}, Landroidx/fragment/app/Fragment;->getContext()Landroid/content/Context;

    move-result-object v4

    invoke-static {v4}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->isPortrait(Landroid/content/Context;)Z

    move-result v4

    if-eqz v4, :cond_ui3_live_land

    const/4 v4, 0x3

    goto :goto_0

    :cond_ui3_live_land
    const/4 v4, 0x4

    goto :goto_0

    :cond_3
    const/4 v4, 0x2

    :goto_0""",
    )

    # 追番/影视：HD 12 span → 竖屏 6 span（等效 3 列）
    rep(
        "smali_classes8/com/bilibili/ogv/operation/modular/base/BangumiBaseModularFragmentV4.smali",
        """    if-eqz v1, :cond_4

    .line 114
    .line 115
    const/16 v1, 0xc

    .line 116
    .line 117
    goto :goto_2

    .line 118
    :cond_4
    const/4 v1, 0x6

    .line 119
    :goto_2""",
        """    if-eqz v1, :cond_4

    invoke-virtual {p0}, Landroidx/fragment/app/Fragment;->getContext()Landroid/content/Context;

    move-result-object v1

    invoke-static {v1}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->isPortrait(Landroid/content/Context;)Z

    move-result v1

    if-eqz v1, :cond_ui3_bgm_land

    const/4 v1, 0x6

    goto :goto_2

    :cond_ui3_bgm_land
    const/16 v1, 0xc

    goto :goto_2

    :cond_4
    const/4 v1, 0x6

    :goto_2""",
    )


# --------------------------------------------------------------------------
# 缺陷 A：旋转后主动重建（Runnable + onConfigChanged 入口）
# --------------------------------------------------------------------------
RECREATE_RUNNABLE = """.class public final Ltv/danmaku/bilibilihd/ui/HDUiRecreateRunnable;
.super Ljava/lang/Object;
.source "BL"

# interfaces
.implements Ljava/lang/Runnable;


# instance fields
.field private final a:Landroid/app/Activity;


# direct methods
.method public constructor <init>(Landroid/app/Activity;)V
    .locals 0

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    iput-object p1, p0, Ltv/danmaku/bilibilihd/ui/HDUiRecreateRunnable;->a:Landroid/app/Activity;

    return-void
.end method


# virtual methods
.method public final run()V
    .locals 2

    invoke-static {}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->clearPending()V

    iget-object v0, p0, Ltv/danmaku/bilibilihd/ui/HDUiRecreateRunnable;->a:Landroid/app/Activity;

    if-nez v0, :cond_ui3_rr_ctx

    return-void

    :cond_ui3_rr_ctx
    invoke-virtual {v0}, Landroid/app/Activity;->isFinishing()Z

    move-result v1

    if-eqz v1, :cond_ui3_rr_go

    return-void

    :cond_ui3_rr_go
    invoke-virtual {v0}, Landroid/app/Activity;->recreate()V

    return-void
.end method
"""


def issue5_rotate():
    put("smali_classes16/tv/danmaku/bilibilihd/ui/HDUiRecreateRunnable.smali", RECREATE_RUNNABLE)


# --------------------------------------------------------------------------
# 缺陷 B-1：追番/影视网格装饰 getItemOffsets 的 HD 分支按方向取 cols/spanCount
#            竖屏 v0=3（3 列）/ v4=2（2 列）/ v3=6（spanCount）；横屏沿用 6/4/12
# --------------------------------------------------------------------------
def issue5_grid_offsets():
    rel = "smali_classes8/com/bilibili/ogv/operation/modular/base/BangumiBaseModularFragmentV4$f.smali"
    rep(
        rel,
        """    .line 48
    .line 49
    const/16 v0, 0xc

    .line 50
    .line 51
    const/4 v4, 0x4

    .line 52
    const/4 v0, 0x6

    .line 53
    const/16 v3, 0xc

    .line 54
    .line 55
    goto :goto_0""",
        """    .line 48
    .line 49
    invoke-static {}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->isPortraitApp()Z

    move-result v6

    if-eqz v6, :cond_ui3_offsets_land

    const/4 v0, 0x3

    const/4 v4, 0x2

    const/4 v3, 0x6

    .line 54
    .line 55
    goto :goto_0

    :cond_ui3_offsets_land
    const/4 v0, 0x6

    const/4 v4, 0x4

    const/16 v3, 0xc

    .line 54
    .line 55
    goto :goto_0""",
    )


# --------------------------------------------------------------------------
# 缺陷 B-2：卡片宽度公式按方向取列数/间隔数（4 列型→竖屏 2 列；6 列型→竖屏 3 列）
# --------------------------------------------------------------------------
CARD_GAPS4_CALL = """    invoke-static {{}}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->cardGaps4()I

    move-result {s}

    mul-int v1, v1, {s}"""

CARD_COLS4_CALL = """    invoke-static {{}}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->cardCols4()I

    move-result {s}

    div-int {d}, v2, {s}"""

CARD_GAPS6_CALL = """    invoke-static {{}}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->cardGaps6()I

    move-result {s}

    mul-int v1, v1, {s}"""

CARD_COLS6_CALL = """    invoke-static {{}}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->cardCols6()I

    move-result {s}

    div-int {d}, v2, {s}"""


def issue5_card_widths():
    # rf1/c.a1(Z)V：hunk1（v9 scratch）与 hunk2（v9 scratch），4 列型
    rel = "smali_classes8/rf1/c.smali"
    rep(
        rel,
        """    .line 63
    mul-int/lit8 v1, v1, 0x3

    .line 64
    .line 65
    sub-int/2addr v2, v1

    .line 66
    div-int/lit8 v2, v2, 0x4""",
        """    .line 63
"""
        + CARD_GAPS4_CALL.format(s="v9")
        + """

    .line 64
    .line 65
    sub-int/2addr v2, v1

"""
        + CARD_COLS4_CALL.format(s="v9", d="v2"),
    )
    rep(
        rel,
        """    .line 144
    mul-int/lit8 v1, v1, 0x3

    .line 145
    .line 146
    sub-int/2addr v2, v1

    .line 147
    div-int/lit8 v1, v2, 0x4""",
        """    .line 144
"""
        + CARD_GAPS4_CALL.format(s="v9")
        + """

    .line 145
    .line 146
    sub-int/2addr v2, v1

"""
        + CARD_COLS4_CALL.format(s="v9", d="v1"),
    )

    # HomeCardViewModel.V0：cond_1 / cond_a（6 列型）、cond_8（4 列型），v17 scratch
    rel = "smali_classes8/com/bilibili/ogv/operation/modular/modules/homecard/HomeCardViewModel.smali"
    rep(
        rel,
        """    .line 135
    mul-int/lit8 v1, v1, 0x5

    .line 136
    .line 137
    sub-int/2addr v2, v1

    .line 138
    div-int/lit8 v2, v2, 0x6""",
        """    .line 135
"""
        + CARD_GAPS6_CALL.format(s="v17")
        + """

    .line 136
    .line 137
    sub-int/2addr v2, v1

"""
        + CARD_COLS6_CALL.format(s="v17", d="v2"),
    )
    rep(
        rel,
        """    .line 456
    mul-int/lit8 v1, v1, 0x3

    .line 457
    .line 458
    sub-int/2addr v2, v1

    .line 459
    div-int/lit8 v1, v2, 0x4""",
        """    .line 456
"""
        + CARD_GAPS4_CALL.format(s="v17")
        + """

    .line 457
    .line 458
    sub-int/2addr v2, v1

"""
        + CARD_COLS4_CALL.format(s="v17", d="v1"),
    )
    rep(
        rel,
        """    .line 559
    mul-int/lit8 v1, v1, 0x5

    .line 560
    .line 561
    sub-int/2addr v2, v1

    .line 562
    div-int/lit8 v1, v2, 0x6""",
        """    .line 559
"""
        + CARD_GAPS6_CALL.format(s="v17")
        + """

    .line 560
    .line 561
    sub-int/2addr v2, v1

"""
        + CARD_COLS6_CALL.format(s="v17", d="v1"),
    )


def main():
    resources()
    manifest()
    base_activity()
    base_orientation_mixin()
    issue3()
    orientation_helper()
    issue5_grids()
    issue5_rotate()
    issue5_grid_offsets()
    issue5_card_widths()
    print(PREFIX + "done")


if __name__ == "__main__":
    main()
