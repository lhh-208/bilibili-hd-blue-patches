#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui38: 竖屏模式（portrait story mode）——竖屏详情页新增「竖屏模式」入口，进入后视频铺满竖屏，上滑切下一个、下滑回上一个。

背景：
  - HD 包里还剩原生竖屏模式入口控件 GeminiPlayerFullStoryWidget 与 StoryEntranceService，
    但目标页（bilibili://story/<avid>）没有打进 HD 包；点「竖屏」只会 toast "Invalid target"。
  - 本补丁在现有播放详情页 HDUnitedBizDetailsActivity（Theseus 统一播放器）上补出竖屏模式，
    不另写播放器：画质 / 弹幕 / 控制条 / 手势全部沿用原生。

实现：
  1) 新增 scripts/java/tv/danmaku/bilibilihd/ui/HDStoryModeHelper.java（编译进 classes25.dex）：
     - 竖屏普通详情页在播放器右上角挂一个「竖屏模式」胶囊入口；
     - 进入竖屏模式：隐藏简介/评论面板与原生顶栏，coordinator/video_area/video_container
       铺满整屏（沿用 applyFullscreenLp 的全屏参数），隐藏状态栏，叠加返回箭头 / 竖屏模式标签 /
       标题与 UP 信息 / 上滑提示 / 加载态；
     - 上滑：通过公开接口 /x/web-interface/view 与 /x/web-interface/archive/related 取当前视频信息
       与推荐列表（过滤已失效稿件），以 bilibili://video/<bvid> 路由新开详情页压栈（上滑动画），
       新页面在 HDPlayerPortraitHelper.apply 中被自动接管为竖屏模式；
     - 下滑：压栈深度 > 0 时 finish 当前页返回上一视频（下滑动画）；在首个视频上下滑则退出竖屏模式；
     - 返回键 / 叠加层返回箭头：结束整个竖屏会话，销毁栈内后续页面并把入口视频恢复正常竖屏两栏；
     - 手势经 HDUnitedBizDetailsActivity.dispatchTouchEvent 顶部钩子进入：按住 140ms 未定方向或判定为
       横向 / 点击时把事件原样回放给原生播放器（控制条、长按 2x、拖动进度不受影响）。
  2) HDPlayerPortraitHelper.java：
     - apply() 开头：portrait 且 onApplyStory(...) 为真时直接返回（竖屏模式全屏布局）；
     - 普通竖屏分支末尾 syncEntry(...) 挂入口；全屏 / 横屏分支隐藏入口；
     - attachGuard 的 onGlobalLayout 在竖屏模式下不再套用两栏 LP；
     - 新增 hdStoryApplyLayout / hdStoryRestorePortrait / hdStoryFillLp 桥接方法。
  3) HDUnitedBizDetailsActivity.smali：dispatchTouchEvent 顶部插入 HDStoryModeHelper.onTouch 钩子，
     onBackPressed 顶部插入 HDStoryModeHelper.onBackPressed 钩子（均带 hdUi38StoryMode 标记）。
  4) 新增 res/anim/hd_story_{in_bottom,out_top,in_top,out_bottom}.xml 四个切换动画。

幂等：Java 以 hdUi38StoryMode 标记、smali 以 hdUi38StoryMode 标记检测；首次修改前备份到 work/orig_ui38_backup/。
注意：必须在 ui26（重写 HDPlayerPortraitHelper.java）、ui27 / ui33 / ui34 / ui36 之后执行。
"""
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'work', 'apktool-out')
JAVA_REL = 'scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java'
ANIM_REL = 'scripts/java/com/bilibili/ship/theseus/hd/detail/HDPanelAnimator.java'
HELPER_REL = 'scripts/java/tv/danmaku/bilibilihd/ui/HDStoryModeHelper.java'
ACT_REL = 'smali_classes9/com/bilibili/ship/theseus/hd/detail/HDUnitedBizDetailsActivity.smali'
CTRL_LAYOUT_REL = 'res/layout/theseus_hd_controller_half_screen.xml'
JAVA = os.path.join(ROOT, JAVA_REL)
ANIM = os.path.join(ROOT, ANIM_REL)
HELPER = os.path.join(ROOT, HELPER_REL)
ACT = os.path.join(OUT, ACT_REL)
CTRL_LAYOUT = os.path.join(OUT, CTRL_LAYOUT_REL)
BACKUP = os.path.join(ROOT, 'work', 'orig_ui38_backup')
MARK = 'hdUi38StoryMode'
PREFIX = '[ui38] '

JAVA_EDITS = [
    (
        '''            if (coord == null || content == null) {
                return;
            }
            if (sActivity == null || sActivity.get() != activity) {''',
        '''            if (coord == null || content == null) {
                return;
            }
            // hdUi38StoryMode: vertical story mode owns the whole portrait page (full-screen player).
            if (portrait && HDStoryModeHelper.onApplyStory(activity, coord, content)) {
                return;
            }
            if (sActivity == null || sActivity.get() != activity) {'''
    ),
    (
        '''                if (isFullscreenMode(activity)) {
                    applyFullscreenLp(activity, coord, content);
                    return;
                }
                if (sHeightDragging || HDVideoHeightDragHelper.isDragging()) {''',
        '''                if (isFullscreenMode(activity)) {
                    applyFullscreenLp(activity, coord, content);
                    HDStoryModeHelper.setEntryVisible(activity, false); // hdUi38StoryMode
                    return;
                }
                if (sHeightDragging || HDVideoHeightDragHelper.isDragging()) {'''
    ),
    (
        '''                if (!lpIsPortrait(coord, content)) {
                    applyPortraitLp(coord, content);
                }
            } else if (sEntered) {
                exit(activity, coord, content);
            }''',
        '''                if (!lpIsPortrait(coord, content)) {
                    applyPortraitLp(coord, content);
                }
                HDStoryModeHelper.syncEntry(activity, coord); // hdUi38StoryMode
            } else {
                HDStoryModeHelper.setEntryVisible(activity, false); // hdUi38StoryMode
                if (sEntered) {
                    exit(activity, coord, content);
                }
            }'''
    ),
    (
        '''                if (a == null || a.isFinishing()) {
                    return;
                }
                if (isFullscreenMode(a)) {''',
        '''                if (a == null || a.isFinishing()) {
                    return;
                }
                if (HDStoryModeHelper.isStoryActivity(a)) { // hdUi38StoryMode
                    return;
                }
                if (isFullscreenMode(a)) {'''
    ),
    (
        '''    private static void resolveLp(View view, Object lp) {
        try {
            Method m = lp.getClass().getMethod("resolveLayoutDirection", int.class);
            int dir = view != null ? view.getLayoutDirection() : 0;
            m.invoke(lp, Integer.valueOf(dir));
        } catch (Throwable ignored) {
        }
    }
}''',
        '''    private static void resolveLp(View view, Object lp) {
        try {
            Method m = lp.getClass().getMethod("resolveLayoutDirection", int.class);
            int dir = view != null ? view.getLayoutDirection() : 0;
            m.invoke(lp, Integer.valueOf(dir));
        } catch (Throwable ignored) {
        }
    }

    // ------------------------------------------------------------------ hdUi38StoryMode bridges

    /** Story mode: hide the intro/comment panel and let the player fill the portrait screen. */
    public static void hdStoryApplyLayout(Activity activity, View coord, View content) {
        try {
            if (activity == null || coord == null) {
                return;
            }
            if (content != null && content.getVisibility() != View.GONE) {
                content.setVisibility(View.GONE);
            }
            sLastFsLpApply = 0L; // force applyFullscreenLp past its 120ms throttle (called by 350ms ticker)
            applyFullscreenLp(activity, coord, content);
        } catch (Throwable ignored) {
        }
    }

    /** Leave story mode and restore the normal portrait split layout. */
    public static void hdStoryRestorePortrait(Activity activity) {
        try {
            sLastInnerH = -1;
            sLastFsLpApply = 0L;
            apply(activity, true);
        } catch (Throwable ignored) {
        }
    }

    /** ConstraintLayout fill LayoutParams for story overlay / entry pill wrappers. */
    public static ViewGroup.LayoutParams hdStoryFillLp() {
        try {
            Class<?> lpCls = Class.forName(CLS_LP);
            Constructor<?> ctor = lpCls.getConstructor(int.class, int.class);
            Object lp = ctor.newInstance(Integer.valueOf(ViewGroup.LayoutParams.MATCH_PARENT), Integer.valueOf(ViewGroup.LayoutParams.MATCH_PARENT));
            return (ViewGroup.LayoutParams) lp;
        } catch (Throwable ignored) {
        }
        return new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
    }
}'''
    ),
]

ANIM_OLD = '''            c = c.getSuperclass();
        }
        return false;
    }
}'''

ANIM_NEW = '''            c = c.getSuperclass();
        }
        return false;
    }

    /**
     * hdUi38StoryMode: ask the native screen-state repository (nq1.a) to switch between
     * fullscreen (e) and half-screen (g). In story mode the coordinator fills the portrait
     * screen; telling the player's own state machine makes it recompute the video playing area
     * for the full portrait viewport instead of keeping the old 16:9 half-screen viewport.
     */
    public static boolean hdStorySetScreenState(Activity activity, boolean fullscreen) {
        try {
            Object repo = findRepo(activity);
            if (repo == null) {
                return false;
            }
            Method m = repo.getClass().getMethod(fullscreen ? "e" : "g");
            m.setAccessible(true);
            m.invoke(repo);
            return true;
        } catch (Throwable ignored) {
            return false;
        }
    }
}'''

SMALI_TOUCH_OLD = '''.method public dispatchTouchEvent(Landroid/view/MotionEvent;)Z
    .locals 3

    invoke-static {p0, p1}, Ltv/danmaku/bilibilihd/ui/HDVideoHeightDragHelper;->onTouch(Landroid/app/Activity;Landroid/view/MotionEvent;)Z'''

SMALI_TOUCH_NEW = '''.method public dispatchTouchEvent(Landroid/view/MotionEvent;)Z
    .locals 3

    # hdUi38StoryMode: story-mode vertical swipe (up/down) consumes touches only while in story mode
    invoke-static {p0, p1}, Ltv/danmaku/bilibilihd/ui/HDStoryModeHelper;->onTouch(Landroid/app/Activity;Landroid/view/MotionEvent;)Z

    move-result v0

    if-eqz v0, :cond_ui38_story_pass

    const/4 v0, 0x1

    return v0

    :cond_ui38_story_pass
    invoke-static {p0, p1}, Ltv/danmaku/bilibilihd/ui/HDVideoHeightDragHelper;->onTouch(Landroid/app/Activity;Landroid/view/MotionEvent;)Z'''

SMALI_BACK_OLD = '''.method public onBackPressed()V
    .locals 1
    .annotation runtime Lkotlin/Deprecated;
        message = "Deprecated in Java"
    .end annotation

    .line 1
    iget-object v0, p0, Lcom/bilibili/ship/theseus/hd/detail/HDUnitedBizDetailsActivity;->Z0:Lcom/bilibili/ship/theseus/hd/detail/di/b;'''

SMALI_BACK_NEW = '''.method public onBackPressed()V
    .locals 1
    .annotation runtime Lkotlin/Deprecated;
        message = "Deprecated in Java"
    .end annotation

    # hdUi38StoryMode: back exits the story session instead of finishing the entry page
    invoke-static {p0}, Ltv/danmaku/bilibilihd/ui/HDStoryModeHelper;->onBackPressed(Landroid/app/Activity;)Z

    move-result v0

    if-eqz v0, :cond_ui38_back_pass

    return-void

    :cond_ui38_back_pass
    .line 1
    iget-object v0, p0, Lcom/bilibili/ship/theseus/hd/detail/HDUnitedBizDetailsActivity;->Z0:Lcom/bilibili/ship/theseus/hd/detail/di/b;'''

ANIMS = {
    'hd_story_in_bottom.xml': '''<?xml version="1.0" encoding="utf-8"?>
<set xmlns:android="http://schemas.android.com/apk/res/android"
    android:duration="220"
    android:interpolator="@android:anim/decelerate_interpolator">
    <translate android:fromYDelta="100%p" android:toYDelta="0" />
    <alpha android:fromAlpha="0.85" android:toAlpha="1.0" />
</set>
''',
    'hd_story_out_top.xml': '''<?xml version="1.0" encoding="utf-8"?>
<set xmlns:android="http://schemas.android.com/apk/res/android"
    android:duration="220"
    android:interpolator="@android:anim/decelerate_interpolator">
    <translate android:fromYDelta="0" android:toYDelta="-25%p" />
    <alpha android:fromAlpha="1.0" android:toAlpha="0.8" />
</set>
''',
    'hd_story_in_top.xml': '''<?xml version="1.0" encoding="utf-8"?>
<set xmlns:android="http://schemas.android.com/apk/res/android"
    android:duration="220"
    android:interpolator="@android:anim/decelerate_interpolator">
    <translate android:fromYDelta="-25%p" android:toYDelta="0" />
    <alpha android:fromAlpha="0.8" android:toAlpha="1.0" />
</set>
''',
    'hd_story_out_bottom.xml': '''<?xml version="1.0" encoding="utf-8"?>
<set xmlns:android="http://schemas.android.com/apk/res/android"
    android:duration="220"
    android:interpolator="@android:anim/decelerate_interpolator">
    <translate android:fromYDelta="0" android:toYDelta="100%p" />
    <alpha android:fromAlpha="1.0" android:toAlpha="0.85" />
</set>
''',
}


def patch_java():
    if not os.path.exists(HELPER):
        raise SystemExit(PREFIX + 'FAIL missing ' + HELPER_REL)
    txt = open(JAVA, encoding='utf-8').read()
    if MARK in txt and 'hdStoryApplyLayout' in txt and 'onApplyStory' in txt:
        print(PREFIX + 'SKIP portrait helper story hooks already applied')
        return
    for old, _new in JAVA_EDITS:
        if txt.count(old) == 0:
            raise SystemExit('%sFAIL anchor not found in %s (expects ui26/ui27/ui33/ui34/ui36 applied first): %r' % (PREFIX, JAVA_REL, old[:60]))
    for old, new in JAVA_EDITS:
        if new in txt:
            continue
        txt = txt.replace(old, new, 1)
    if MARK not in txt or 'hdStoryApplyLayout' not in txt:
        raise SystemExit(PREFIX + 'FAIL marker missing after Java patch')
    os.makedirs(BACKUP, exist_ok=True)
    dst = os.path.join(BACKUP, 'HDPlayerPortraitHelper.java')
    if not os.path.exists(dst):
        shutil.copy2(JAVA, dst)
    open(JAVA, 'w', encoding='utf-8', newline='\n').write(txt)
    print(PREFIX + 'APPLIED HDPlayerPortraitHelper story-mode hooks + bridges')


def patch_animator():
    txt = open(ANIM, encoding='utf-8').read()
    if 'hdStorySetScreenState' in txt:
        print(PREFIX + 'SKIP HDPanelAnimator screen-state bridge already applied')
        return
    if txt.count(ANIM_OLD) != 1:
        raise SystemExit('%sFAIL HDPanelAnimator anchor count=%d (expected 1)' % (PREFIX, txt.count(ANIM_OLD)))
    txt = txt.replace(ANIM_OLD, ANIM_NEW, 1)
    os.makedirs(BACKUP, exist_ok=True)
    dst = os.path.join(BACKUP, 'HDPanelAnimator.java')
    if not os.path.exists(dst):
        shutil.copy2(ANIM, dst)
    open(ANIM, 'w', encoding='utf-8', newline='\n').write(txt)
    print(PREFIX + 'APPLIED HDPanelAnimator native screen-state bridge')


def patch_smali():
    if not os.path.exists(ACT):
        raise SystemExit(PREFIX + 'FAIL missing ' + ACT_REL)
    txt = open(ACT, encoding='utf-8').read()
    if MARK in txt and 'HDStoryModeHelper;->onTouch' in txt and 'HDStoryModeHelper;->onBackPressed' in txt:
        print(PREFIX + 'SKIP detail activity story hooks already applied')
        return
    if 'HDStoryModeHelper;->onTouch' not in txt:
        if txt.count(SMALI_TOUCH_OLD) != 1:
            raise SystemExit('%sFAIL dispatchTouchEvent anchor count=%d (expected 1)' % (PREFIX, txt.count(SMALI_TOUCH_OLD)))
        txt = txt.replace(SMALI_TOUCH_OLD, SMALI_TOUCH_NEW, 1)
    if 'HDStoryModeHelper;->onBackPressed' not in txt:
        if txt.count(SMALI_BACK_OLD) != 1:
            raise SystemExit('%sFAIL onBackPressed anchor count=%d (expected 1)' % (PREFIX, txt.count(SMALI_BACK_OLD)))
        txt = txt.replace(SMALI_BACK_OLD, SMALI_BACK_NEW, 1)
    if MARK not in txt or 'HDStoryModeHelper;->onTouch' not in txt or 'HDStoryModeHelper;->onBackPressed' not in txt:
        raise SystemExit(PREFIX + 'FAIL marker missing after smali patch')
    os.makedirs(BACKUP, exist_ok=True)
    dst = os.path.join(BACKUP, 'HDUnitedBizDetailsActivity.smali')
    if not os.path.exists(dst):
        shutil.copy2(ACT, dst)
    open(ACT, 'w', encoding='utf-8', newline='\n').write(txt)
    print(PREFIX + 'APPLIED HDUnitedBizDetailsActivity story gesture + back hooks')


def write_anims():
    adir = os.path.join(OUT, 'res', 'anim')
    changed = 0
    for name, content in ANIMS.items():
        path = os.path.join(adir, name)
        if not os.path.exists(path) or open(path, encoding='utf-8').read() != content:
            os.makedirs(adir, exist_ok=True)
            open(path, 'w', encoding='utf-8', newline='\n').write(content)
            changed += 1
    if changed:
        print(PREFIX + 'APPLIED story slide transition anims (%d files)' % changed)
    else:
        print(PREFIX + 'SKIP story slide transition anims already present')


CTRL_EXPAND_OLD = 'android:id="@id/gemini_halfscreen_expand" android:layout_width="46.0dp" android:layout_height="48.0dp" android:scaleType="centerInside" android:paddingStart="12.0dp" android:paddingEnd="14.0dp" app:layout_constraintBottom_toBottomOf="parent" app:layout_constraintLeft_toRightOf="@id/right_bottom_widget_group"'
CTRL_EXPAND_NEW = 'android:id="@id/gemini_halfscreen_expand" android:layout_width="46.0dp" android:layout_height="48.0dp" android:scaleType="centerInside" android:paddingStart="12.0dp" android:paddingEnd="14.0dp" app:layout_constraintBottom_toBottomOf="parent" app:layout_constraintLeft_toRightOf="@id/hd_story_entry"'

CTRL_GROUP_OLD = 'android:id="@id/right_bottom_widget_group" android:layout_width="wrap_content" android:layout_height="wrap_content" app:layout_constraintBottom_toBottomOf="@id/gemini_halfscreen_play" app:layout_constraintEnd_toStartOf="@id/gemini_halfscreen_expand"'
CTRL_GROUP_NEW = 'android:id="@id/right_bottom_widget_group" android:layout_width="wrap_content" android:layout_height="wrap_content" app:layout_constraintBottom_toBottomOf="@id/gemini_halfscreen_play" app:layout_constraintEnd_toStartOf="@id/hd_story_entry"'

CTRL_ENTRY = '''    <tv.danmaku.bilibilihd.ui.HDStoryEntryView android:id="@+id/hd_story_entry" android:layout_width="46.0dp" android:layout_height="48.0dp" app:layout_constraintBottom_toBottomOf="@id/gemini_halfscreen_play" app:layout_constraintLeft_toRightOf="@id/right_bottom_widget_group" app:layout_constraintRight_toLeftOf="@id/gemini_halfscreen_expand" app:layout_constraintTop_toTopOf="@id/gemini_halfscreen_play" />
'''

CTRL_EXPAND_TAG = '    <com.bilibili.app.gemini.player.widget.story.GeminiPlayerFullscreenWidget android:id="@id/gemini_halfscreen_expand"'


def patch_controller_layout():
    if not os.path.exists(CTRL_LAYOUT):
        raise SystemExit(PREFIX + 'FAIL missing ' + CTRL_LAYOUT_REL)
    txt = open(CTRL_LAYOUT, encoding='utf-8').read()
    if 'HDStoryEntryView' in txt:
        print(PREFIX + 'SKIP controller story entry icon already inserted')
        return
    if txt.count(CTRL_EXPAND_OLD) != 1:
        raise SystemExit('%sFAIL controller expand anchor count=%d (expected 1)' % (PREFIX, txt.count(CTRL_EXPAND_OLD)))
    if txt.count(CTRL_GROUP_OLD) != 1:
        raise SystemExit('%sFAIL controller right group anchor count=%d (expected 1)' % (PREFIX, txt.count(CTRL_GROUP_OLD)))
    if txt.count(CTRL_EXPAND_TAG) != 1:
        raise SystemExit('%sFAIL controller expand tag count=%d (expected 1)' % (PREFIX, txt.count(CTRL_EXPAND_TAG)))
    os.makedirs(BACKUP, exist_ok=True)
    dst = os.path.join(BACKUP, 'theseus_hd_controller_half_screen.xml')
    if not os.path.exists(dst):
        shutil.copy2(CTRL_LAYOUT, dst)
    txt = txt.replace(CTRL_EXPAND_OLD, CTRL_EXPAND_NEW, 1)
    txt = txt.replace(CTRL_GROUP_OLD, CTRL_GROUP_NEW, 1)
    txt = txt.replace(CTRL_EXPAND_TAG, CTRL_ENTRY + CTRL_EXPAND_TAG, 1)
    if 'HDStoryEntryView' not in txt or 'layout_constraintRight_toLeftOf="@id/gemini_halfscreen_expand"' not in txt:
        raise SystemExit(PREFIX + 'FAIL controller story entry missing after patch')
    open(CTRL_LAYOUT, 'w', encoding='utf-8', newline='\n').write(txt)
    print(PREFIX + 'APPLIED controller half-screen story entry icon (theseus_hd_controller_half_screen.xml)')


def main():
    patch_java()
    patch_animator()
    patch_smali()
    patch_controller_layout()
    write_anims()


if __name__ == '__main__':
    main()
