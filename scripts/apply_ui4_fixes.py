#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Second-round (v2) UI fixes for the Bilibili HD mod. Must run AFTER apply_ui2_fixes.py,
apply_capsule_nav.py and apply_ui3_fixes.py (ui4 patches files that ui3 rewrites).

Fixes:
  1. Portrait player page: intro + comments shown together (HDPlayerPortraitHelper driven by
     HDResponsiveUi; the orientation requests of the player are mapped to follow user rotation).
  2. "My follows" / "My customer service" web fragment flicker: single load, opaque background,
     no fragment transition.
  3. Dynamic tab portrait layout: proportion-free paddings via HDResponsiveUi, scrollbar off.
  4. Rotation no longer reloads content: HDUiOrientationHelper.onConfigChanged adapts in place,
     every activity handles orientation config changes itself.
  5. No more forced landscape: BaseAppCompatActivity + spy mixin no longer call
     setRequestedOrientation(USER_LANDSCAPE); web containers follow the page behind instead of
     nosensor.
  6. Live room landscape: swipe left from the right edge to pull in the "more live" panel
     (HDLiveRecommendSwipeHelper + LiveRoomActivityV3.dispatchTouchEvent).
"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "work", "apktool-out")
PREFIX = "[ui4] "


def p(rel):
    return os.path.join(OUT, rel)


def read(rel):
    with open(p(rel), "r", encoding="utf-8") as f:
        return f.read()


def write(rel, text):
    with open(p(rel), "w", encoding="utf-8") as f:
        f.write(text)


def replace(text, old, new, rel, label, count=1):
    if new in text:
        print(PREFIX + "already " + label)
        return text
    if old not in text:
        raise SystemExit("%sFAIL %s (%s): anchor not found" % (PREFIX, rel, label))
    print(PREFIX + "patched " + label)
    return text.replace(old, new, count)


def replace_method(text, header, new_method, rel, label, done_marker=None):
    start = text.find(header)
    if start < 0:
        if done_marker and done_marker in text:
            print(PREFIX + "already " + label)
            return text
        raise SystemExit("%sFAIL %s (%s): method header not found" % (PREFIX, rel, label))
    end = text.find(".end method", start)
    if end < 0:
        raise SystemExit("%sFAIL %s (%s): .end method not found" % (PREFIX, rel, label))
    end += len(".end method")
    if new_method in text[start:end]:
        print(PREFIX + "already " + label)
        return text
    print(PREFIX + "patched " + label)
    return text[:start] + new_method + text[end:]


# --------------------------------------------------------------------------
# 1) Web fragment flicker (My follows / My customer service)
# --------------------------------------------------------------------------
WEB_FRAG = "smali_classes16/tv/danmaku/bili/ui/main2/mine/web/HdThemeObserverWebFragment.smali"

WEB_ONRESUME = """.method public onResume()V
    .locals 1

    invoke-super {p0}, Lcom/bilibili/lib/spy/generated/androidx_fragment_app_Fragment;->onResume()V

    iget-boolean v0, p0, Ltv/danmaku/bili/ui/main2/mine/web/HdThemeObserverWebFragment;->f:Z

    if-nez v0, :cond_ui4_res_done

    const/4 v0, 0x1

    iput-boolean v0, p0, Ltv/danmaku/bili/ui/main2/mine/web/HdThemeObserverWebFragment;->f:Z

    invoke-direct {p0}, Ltv/danmaku/bili/ui/main2/mine/web/HdThemeObserverWebFragment;->Eo()V

    :cond_ui4_res_done
    return-void
.end method"""

WEB_ONVIEW = """.method public onViewCreated(Landroid/view/View;Landroid/os/Bundle;)V
    .locals 0
    .param p1    # Landroid/view/View;
        .annotation build Lorg/jetbrains/annotations/NotNull;
        .end annotation
    .end param
    .param p2    # Landroid/os/Bundle;
        .annotation build Lorg/jetbrains/annotations/Nullable;
        .end annotation
    .end param

    invoke-super {p0, p1, p2}, Ltv/danmaku/bili/ui/webview/HDWebFragment;->onViewCreated(Landroid/view/View;Landroid/os/Bundle;)V

    invoke-static {p1}, Ltv/danmaku/bilibilihd/ui/HDResponsiveUi;->applyOpaqueBackground(Landroid/view/View;)V

    return-void
.end method"""


def web_fragment():
    rel = WEB_FRAG
    text = read(rel)
    # private field f:Z (one-shot load gate)
    if "->f:Z" not in text:
        if "# direct methods" not in text:
            raise SystemExit("%sFAIL %s: no # direct methods" % (PREFIX, rel))
        text = text.replace(
            "# direct methods",
            "# instance fields\n.field private f:Z\n\n\n# direct methods",
            1,
        )
        print(PREFIX + "added f:Z to " + rel)
    # Do(): disable WebFragment's automatic loadUrl so only Eo() (onResume) loads once
    head = ".method public static Do(Ljava/lang/String;Landroid/view/View$OnClickListener;)Ltv/danmaku/bili/ui/main2/mine/web/HdThemeObserverWebFragment;"
    start = text.find(head)
    if start < 0:
        raise SystemExit("%sFAIL %s: Do() not found" % (PREFIX, rel))
    end = text.find(".end method", start)
    body = text[start:end]
    if "setEnableAutoLoadUrl" not in body:
        if ".locals 1" not in body:
            raise SystemExit("%sFAIL %s: Do() .locals 1 not found" % (PREFIX, rel))
        body = body.replace(".locals 1", ".locals 2", 1)
        idx = body.rfind("    return-object v0")
        if idx < 0:
            raise SystemExit("%sFAIL %s: Do() return not found" % (PREFIX, rel))
        ins = (
            "    const/4 v1, 0x0\n\n"
            "    invoke-virtual {v0, v1}, Lcom/bilibili/lib/biliweb/WebFragment;->setEnableAutoLoadUrl(Z)V\n\n"
        )
        body = body[:idx] + ins + body[idx:]
        text = text[:start] + body + text[end:]
        print(PREFIX + "patched Do() auto load " + rel)
    # onResume: gate Eo() to first resume only
    text = replace_method(text, ".method public onResume()V", WEB_ONRESUME, rel, "onResume", "cond_ui4_res_done")
    # onViewCreated: opaque background so the fragment underneath never shows through
    text = replace_method(
        text,
        ".method public onViewCreated(Landroid/view/View;Landroid/os/Bundle;)V",
        WEB_ONVIEW,
        rel,
        "onViewCreated",
        "applyOpaqueBackground",
    )
    write(rel, text)


PREF_FRAG = "smali_classes16/tv/danmaku/bilibilihd/ui/main/preference/HdPreferenceFragment.smali"


def preference_fragment():
    rel = PREF_FRAG
    text = read(rel)
    if "const/16 v0, 0x1001" not in text:
        print(PREFIX + "already no transition " + rel)
        return
    pattern = re.compile(
        r"[ \t]*const/16 v0, 0x1001\n(?:[^\n]*\n){0,8}?[ \t]*invoke-virtual \{p1, v0\}, "
        r"Landroidx/fragment/app/FragmentTransaction;->setTransition\(I\)Landroidx/fragment/app/FragmentTransaction;\n"
    )
    m = pattern.search(text)
    if not m:
        raise SystemExit("%sFAIL %s: setTransition(0x1001) block not found" % (PREFIX, rel))
    text = text[:m.start()] + text[m.end():]
    write(rel, text)
    print(PREFIX + "removed fragment transition " + rel)


# --------------------------------------------------------------------------
# 2) Dynamic home tab: portrait paddings + no scrollbar
# --------------------------------------------------------------------------
DYN_LAYOUT = "res/layout/dy_bili_app_layout_dynamic_home_tab_hd.xml"
DYN_FRAG = "smali_classes5/com/bilibili/bplus/followinglist/home/DynamicHomeTabFragment.smali"

DYN_BP = """.method private final bp(Landroid/view/View;Landroid/content/Context;)V
    .locals 6

    invoke-static {p2}, Ltv/danmaku/bilibilihd/ui/HDResponsiveUi;->dynamicPad(Landroid/content/Context;)I

    move-result v2

    invoke-static {p2}, Ltv/danmaku/bilibilihd/ui/HDResponsiveUi;->dynamicSide(Landroid/content/Context;)I

    move-result v0

    invoke-static {p2}, Ltv/danmaku/bilibilihd/ui/HDResponsiveUi;->dynamicLeftGap(Landroid/content/Context;)I

    move-result v3

    iget-object v1, p0, Lcom/bilibili/bplus/followinglist/home/DynamicHomeTabFragment;->M:Landroidx/recyclerview/widget/RecyclerView;

    if-eqz v1, :cond_0

    add-int v4, v3, v0

    add-int/lit8 v4, v4, 0x1

    invoke-virtual {p0, p2}, Lcom/bilibili/bplus/followinglist/home/DynamicHomeTabFragment;->u6(Landroid/content/Context;)I

    move-result p2

    const/4 v5, 0x0

    invoke-virtual {v1, v4, v5, v2, p2}, Landroid/view/View;->setPadding(IIII)V

    :cond_0
    iget-object p2, p0, Lcom/bilibili/bplus/followinglist/home/DynamicHomeTabFragment;->N:Landroidx/recyclerview/widget/RecyclerView;

    if-eqz p2, :cond_3

    invoke-virtual {p2}, Landroid/view/View;->getLayoutParams()Landroid/view/ViewGroup$LayoutParams;

    move-result-object v1

    instance-of v4, v1, Landroidx/constraintlayout/widget/ConstraintLayout$LayoutParams;

    if-eqz v4, :cond_1

    check-cast v1, Landroidx/constraintlayout/widget/ConstraintLayout$LayoutParams;

    goto :goto_0

    :cond_1
    const/4 v1, 0x0

    :goto_0
    if-eqz v1, :cond_2

    iput v0, v1, Landroid/view/ViewGroup$MarginLayoutParams;->width:I

    :cond_2
    invoke-static {p2, v3}, Lcom/bilibili/bplus/followingcard/helper/z;->y(Landroid/view/View;I)V

    :cond_3
    sget p2, Lqg0/j;->K7:I

    invoke-virtual {p1, p2}, Landroid/view/View;->findViewById(I)Landroid/view/View;

    move-result-object p1

    if-eqz p1, :cond_4

    add-int/lit8 v2, v2, -0x1

    invoke-static {p1, v2}, Lcom/bilibili/bplus/followingcard/helper/z;->z(Landroid/view/View;I)V

    :cond_4
    return-void
.end method"""


def dynamic_tab():
    rel = DYN_LAYOUT
    text = read(rel)
    old = 'android:id="@id/dy_list" android:visibility="visible" android:scrollbars="vertical"'
    new = 'android:id="@id/dy_list" android:visibility="visible" android:scrollbars="none"'
    if old in text:
        text = text.replace(old, new, 1)
        write(rel, text)
        print(PREFIX + "patched dy_list scrollbars " + rel)
    elif new in text:
        print(PREFIX + "already dy_list scrollbars " + rel)
    else:
        raise SystemExit("%sFAIL %s: dy_list scrollbars anchor not found" % (PREFIX, rel))

    rel2 = DYN_FRAG
    t2 = read(rel2)
    t2 = replace_method(
        t2,
        ".method private final bp(Landroid/view/View;Landroid/content/Context;)V",
        DYN_BP,
        rel2,
        "DynamicHomeTabFragment.bp",
        "HDResponsiveUi;->dynamicPad",
    )
    write(rel2, t2)


# --------------------------------------------------------------------------
# 3) Rotation without reloading content + no forced landscape
# --------------------------------------------------------------------------
MANIFEST_NEEDED = ["keyboardHidden", "orientation", "screenLayout", "screenSize", "smallestScreenSize"]


def manifest():
    rel = "AndroidManifest.xml"
    text = read(rel)
    stats = {"added": 0, "merged": 0, "kept": 0}

    def fix_tag(m):
        tag = m.group(0)
        cm = re.search(r'android:configChanges="([^"]*)"', tag)
        if cm:
            vals = [v for v in cm.group(1).split("|") if v]
            add = [v for v in MANIFEST_NEEDED if v not in vals]
            if not add:
                stats["kept"] += 1
                return tag
            stats["merged"] += 1
            merged = "|".join(vals + add)
            return tag[: cm.start(1)] + merged + tag[cm.end(1):]
        stats["added"] += 1
        ins = ' android:configChanges="' + "|".join(MANIFEST_NEEDED) + '"'
        idx = tag.rfind("/>")
        if idx >= 0:
            return tag[:idx].rstrip() + ins + " " + tag[idx:]
        idx = tag.rfind(">")
        return tag[:idx].rstrip() + ins + " " + tag[idx:]

    new_text = re.sub(r"<activity(?=[\s>/])[^>]*>", fix_tag, text)
    # web containers: nosensor locks to tablet natural orientation (landscape) -> follow the page behind
    n_nosensor = new_text.count('android:screenOrientation="nosensor"')
    if n_nosensor:
        new_text = new_text.replace(
            'android:screenOrientation="nosensor"', 'android:screenOrientation="behind"'
        )
        print(PREFIX + "changed %d nosensor -> behind" % n_nosensor)
    if new_text != text:
        write(rel, new_text)
    print(
        PREFIX
        + "manifest configChanges: +%d tags, merged %d, already complete %d"
        % (stats["added"], stats["merged"], stats["kept"])
    )


def base_activity():
    rel = "smali_classes7/com/bilibili/lib/ui/BaseAppCompatActivity.smali"
    text = read(rel)
    if "setRequestedOrientation" in text:
        pat = re.compile(
            r"[ \t]*instance-of v0, p0, Ltv/danmaku/bili/MainActivityV2;\n"
            r"(?:[^\n]*\n){0,20}?[ \t]*invoke-virtual \{p0, v0\}, "
            r"Landroid/app/Activity;->setRequestedOrientation\(I\)V\n"
        )
        m = pat.search(text)
        if not m:
            raise SystemExit("%sFAIL %s: forced landscape block not found" % (PREFIX, rel))
        text = text[: m.start()] + text[m.end():]
        print(PREFIX + "removed forced landscape " + rel)
    else:
        print(PREFIX + "already no forced landscape " + rel)
    old_call = "invoke-static {p0}, Ltv/danmaku/bilibilihd/ui/HDUiOrientationHelper;->initBaseline(Landroid/app/Activity;)V"
    new_call = "invoke-static {p0}, Ltv/danmaku/bilibilihd/ui/HDResponsiveUi;->onActivityCreated(Landroid/app/Activity;)V"
    if old_call in text:
        text = text.replace(old_call, new_call, 1)
        print(PREFIX + "patched onCreate hook " + rel)
    elif new_call in text:
        print(PREFIX + "already onCreate hook " + rel)
    else:
        raise SystemExit("%sFAIL %s: onCreate hook anchor not found" % (PREFIX, rel))
    write(rel, text)


SPY_ONCREATE = """.method private com_bilibili_lib_ui_BaseOrientationActivity_onCreate(Landroid/os/Bundle;)V
    .locals 0
    .param p1    # Landroid/os/Bundle;
        .annotation build Lorg/jetbrains/annotations/Nullable;
        .end annotation
    .end param

    .line 1
    invoke-direct {p0, p1}, Lcom/bilibili/lib/spy/generated/android_app_Activity;->com_bilibili_lib_ui_mixin_MixinLogActivity_onCreate(Landroid/os/Bundle;)V

    return-void
.end method"""


def spy_activity():
    rel = "smali_classes7/com/bilibili/lib/spy/generated/android_app_Activity.smali"
    text = read(rel)
    head = ".method private com_bilibili_lib_ui_BaseOrientationActivity_onCreate(Landroid/os/Bundle;)V"
    if "setRequestedOrientation" not in text:
        print(PREFIX + "already no forced landscape " + rel)
        return
    text = replace_method(text, head, SPY_ONCREATE, rel, "BaseOrientationActivity_onCreate", "android_app_Activity")
    write(rel, text)


ORIENT_HELPER = "smali_classes16/tv/danmaku/bilibilihd/ui/HDUiOrientationHelper.smali"

NEW_ONCONFIG = """.method public static onConfigChanged(Landroid/app/Activity;Landroid/content/res/Configuration;)V
    .locals 0

    invoke-static {p0}, Ltv/danmaku/bilibilihd/ui/HDResponsiveUi;->onConfigChanged(Landroid/app/Activity;)V

    return-void
.end method"""


def orientation_helper():
    rel = ORIENT_HELPER
    text = read(rel)
    text = replace_method(
        text,
        ".method public static onConfigChanged(Landroid/app/Activity;Landroid/content/res/Configuration;)V",
        NEW_ONCONFIG,
        rel,
        "HDUiOrientationHelper.onConfigChanged",
        "HDResponsiveUi;->onConfigChanged",
    )
    write(rel, text)


THESEUS_DIR = "smali_classes10/com/bilibili/ship/theseus/united/page/screenstate"


def theseus_orientation():
    rel = THESEUS_DIR + "/TheseusScreenStateService$7$2.smali"
    text = read(rel)
    old = "invoke-virtual {v0, p1}, Landroid/app/Activity;->setRequestedOrientation(I)V"
    new = "invoke-static {v0, p1}, Ltv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper;->requestOrientation(Landroid/app/Activity;I)V"
    text = replace(text, old, new, rel, "player requestedOrientation -> FULL_USER")
    write(rel, text)


# --------------------------------------------------------------------------
# 4) Player page: portrait tab swipe helper must stay dormant in portrait
# --------------------------------------------------------------------------
SWIPE_HELPER = "smali_classes9/com/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper.smali"


def intro_swipe_guard():
    rel = SWIPE_HELPER
    text = read(rel)
    if "HDResponsiveUi;->isPortrait" in text:
        print(PREFIX + "already portrait guard " + rel)
        return
    old = (
        ".method public static onTouch(Landroid/app/Activity;Landroid/view/MotionEvent;)Z\n"
        "    .locals 12\n\n"
        "    const/4 v0, 0x0\n\n"
    )
    if old not in text:
        raise SystemExit("%sFAIL %s: onTouch head not found" % (PREFIX, rel))
    new = old + (
        "    invoke-static {}, Ltv/danmaku/bilibilihd/ui/HDResponsiveUi;->isPortrait()Z\n\n"
        "    move-result v1\n\n"
        "    if-eqz v1, :cond_ui4_swipe_land\n\n"
        "    return v0\n\n"
        "    :cond_ui4_swipe_land\n\n"
    )
    text = text.replace(old, new, 1)
    write(rel, text)
    print(PREFIX + "patched portrait guard " + rel)


# --------------------------------------------------------------------------
# 5) Live room: landscape swipe opens the right-hand "more live" panel
# --------------------------------------------------------------------------
LIVE_ACT = "smali_classes4/com/bilibili/bililive/room/ui/roomv3/LiveRoomActivityV3.smali"

LIVE_DISPATCH = """.method public dispatchTouchEvent(Landroid/view/MotionEvent;)Z
    .locals 3

    invoke-static {p0, p1}, Ltv/danmaku/bilibilihd/ui/HDLiveRecommendSwipeHelper;->onTouch(Landroid/app/Activity;Landroid/view/MotionEvent;)Z

    move-result v0

    if-eqz v0, :cond_ui4_live_super

    invoke-static {}, Ltv/danmaku/bilibilihd/ui/HDLiveRecommendSwipeHelper;->nextReplay()Landroid/view/MotionEvent;

    move-result-object v1

    :cond_ui4_live_loop

    if-nez v1, :cond_ui4_live_body

    goto :cond_ui4_live_consumed

    :cond_ui4_live_body

    invoke-super {p0, v1}, Lcom/bilibili/bililive/room/ui/roomv3/a;->dispatchTouchEvent(Landroid/view/MotionEvent;)Z

    invoke-virtual {v1}, Landroid/view/MotionEvent;->recycle()V

    invoke-static {}, Ltv/danmaku/bilibilihd/ui/HDLiveRecommendSwipeHelper;->nextReplay()Landroid/view/MotionEvent;

    move-result-object v1

    goto :cond_ui4_live_loop

    :cond_ui4_live_consumed

    const/4 v0, 0x1

    return v0

    :cond_ui4_live_super

    invoke-super {p0, p1}, Lcom/bilibili/bililive/room/ui/roomv3/a;->dispatchTouchEvent(Landroid/view/MotionEvent;)Z

    move-result v0

    return v0
.end method"""


def live_swipe():
    rel = LIVE_ACT
    text = read(rel)
    if "HDLiveRecommendSwipeHelper" in text:
        print(PREFIX + "already live swipe " + rel)
        return
    text = text.rstrip("\n") + "\n\n" + LIVE_DISPATCH + "\n"
    write(rel, text)
    print(PREFIX + "appended dispatchTouchEvent " + rel)


def web_ua():
    rel = "smali_classes6/com/bilibili/lib/biliweb/j.smali"
    text = read(rel)
    if "withMobileUa" in text:
        print(PREFIX + "already web ua " + rel)
        return
    old = "    invoke-interface {v0, p2}, Lcom/bilibili/app/comm/bhwebview/api/IBiliWebSettings;->setUserAgentString(Ljava/lang/String;)V"
    if text.count(old) != 1:
        raise SystemExit("%sFAIL %s (web ua): anchor count=%d" % (PREFIX, rel, text.count(old)))
    new = ("    invoke-static {p2}, Ltv/danmaku/bilibilihd/ui/HDResponsiveUi;->withMobileUa(Ljava/lang/String;)Ljava/lang/String;\n\n"
           "    move-result-object p2\n\n" + old)
    write(rel, text.replace(old, new, 1))
    print(PREFIX + "patched web ua " + rel)


def main():
    web_fragment()
    preference_fragment()
    dynamic_tab()
    manifest()
    base_activity()
    spy_activity()
    orientation_helper()
    theseus_orientation()
    intro_swipe_guard()
    live_swipe()
    web_ua()
    print(PREFIX + "done")


if __name__ == "__main__":
    main()
