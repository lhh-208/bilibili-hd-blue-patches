#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui18/ui19 clean & repair patch:
- Portrait fullscreen guard exemption in HDPlayerPortraitHelper.
- HDPanelAnimator.isNativeFullscreen(Activity).
- Vertical-video-only bottom-edge height drag via HDVideoHeightDragHelper, hooked with CORRECT
  if-nez (consume ONLY when helper returns true). Repairs the inverted if-eqz hook from the first
  broken ui18 build and removes temporary diagnostic probes. Idempotent (second run SKIP).
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANIMATOR_MARKER = 'isNativeFullscreen'
HELPER_MARKER = 'hdUi18Fix'
DRAG_MARKER = 'hdUi19VideoHeightDragSafe'
SMALI_FIX_MARKER = ':cond_ui19_drag_consumed'
DRAG_JAVA = 'package tv.danmaku.bilibilihd.ui;\n\nimport android.app.Activity;\nimport android.view.MotionEvent;\nimport android.view.View;\n\nimport java.lang.reflect.Field;\n\n/**\n * Portrait-mode bottom-edge height drag for VERTICAL (9:16) videos only.\n * hdUi19VideoHeightDragSafe\n *\n * Touch policy (critical):\n *  - Returns true ONLY for events belonging to an active edge drag gesture whose ACTION_DOWN\n *    started inside +-24dp of the video bottom edge on a vertical video in non-fullscreen portrait.\n *  - Returns false for EVERYTHING else so normal player, intro and comment touches flow untouched.\n *  - Always resets drag state on ACTION_DOWN, on non-portrait/fullscreen switch and on UP/CANCEL,\n *    so a stale drag can never swallow subsequent touches.\n */\npublic final class HDVideoHeightDragHelper {\n\n    private static boolean sDragging;\n    private static float sStartY;\n    private static int sStartH;\n    private static int sLastAppliedH;\n\n    private HDVideoHeightDragHelper() {\n    }\n\n    public static boolean onTouch(Activity activity, MotionEvent ev) {\n        try {\n            return handle(activity, ev);\n        } catch (Throwable t) {\n            sDragging = false;\n            return false;\n        }\n    }\n\n    private static boolean handle(Activity activity, MotionEvent ev) {\n        if (activity == null || ev == null) {\n            sDragging = false;\n            return false;\n        }\n        int action = ev.getActionMasked();\n        if (action == MotionEvent.ACTION_DOWN) {\n            sDragging = false; // never carry stale drag across gestures\n        }\n        if (!HDResponsiveUi.isPortrait() || HDPlayerPortraitHelper.isFullscreenMode(activity)) {\n            sDragging = false;\n            return false;\n        }\n        View coord = activity.findViewById(0x7f090978);\n        if (coord == null) {\n            sDragging = false;\n            return false;\n        }\n\n        if (action == MotionEvent.ACTION_DOWN) {\n            int[] loc = new int[2];\n            coord.getLocationInWindow(loc);\n            float edgeY = loc[1] + coord.getHeight();\n            float y = ev.getY();\n            float density = activity.getResources().getDisplayMetrics().density;\n            float slop = 24f * density;\n            // Cheap coordinate check FIRST: avoids reflection walk on 99.9% of touches.\n            if (Math.abs(y - edgeY) > slop) {\n                return false;\n            }\n            if (!isVerticalVideo(coord)) {\n                return false;\n            }\n            int curH = coord.getLayoutParams() != null ? coord.getLayoutParams().height : coord.getHeight();\n            if (curH <= 0) curH = coord.getHeight();\n            sDragging = true;\n            sStartY = y;\n            sStartH = curH;\n            sLastAppliedH = curH;\n            return true;\n        }\n\n        if (!sDragging) {\n            return false;\n        }\n\n        if (action == MotionEvent.ACTION_MOVE) {\n            float density = activity.getResources().getDisplayMetrics().density;\n            int minH = Math.round(280f * density);\n            int maxH = Math.round(activity.getResources().getDisplayMetrics().heightPixels * 0.78f);\n            int newH = Math.round(sStartH + (ev.getY() - sStartY));\n            if (newH < minH) newH = minH;\n            if (newH > maxH) newH = maxH;\n            if (Math.abs(newH - sLastAppliedH) >= 3) {\n                sLastAppliedH = newH;\n                HDPlayerPortraitHelper.setPortraitVideoHeight(activity, newH);\n            }\n            return true;\n        }\n\n        if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {\n            sDragging = false;\n            return true;\n        }\n        return true;\n    }\n\n    private static boolean isVerticalVideo(View root) {\n        Object orient = findOrientationField(root, 0);\n        return orient != null && "VERTICAL".equals(orient.toString());\n    }\n\n    private static Object findOrientationField(Object obj, int depth) {\n        if (obj == null || depth > 10) return null;\n        Class<?> cls = obj.getClass();\n        while (cls != null && cls != Object.class) {\n            Field[] fs;\n            try { fs = cls.getDeclaredFields(); } catch (Throwable t) { break; }\n            for (Field f : fs) {\n                try {\n                    if ("tv.danmaku.biliplayerv2.DisplayOrientation".equals(f.getType().getName())) {\n                        f.setAccessible(true);\n                        Object v = f.get(obj);\n                        if (v != null) return v;\n                    }\n                } catch (Throwable ignored) {\n                }\n            }\n            cls = cls.getSuperclass();\n        }\n        if (obj instanceof android.view.ViewGroup) {\n            android.view.ViewGroup g = (android.view.ViewGroup) obj;\n            for (int i = 0; i < g.getChildCount(); i++) {\n                Object r = findOrientationField(g.getChildAt(i), depth + 1);\n                if (r != null) return r;\n            }\n        }\n        return null;\n    }\n}\n'

ANIM_REL = 'scripts/java/com/bilibili/ship/theseus/hd/detail/HDPanelAnimator.java'
HELPER_REL = 'scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java'
DRAG_REL = 'scripts/java/tv/danmaku/bilibilihd/ui/HDVideoHeightDragHelper.java'
DIAG_REL = 'scripts/java/tv/danmaku/bilibilihd/ui/HDTouchDiag.java'
SMALI_REL = 'work/apktool-out/smali_classes9/com/bilibili/ship/theseus/hd/detail/HDUnitedBizDetailsActivity.smali'

HELPER_METHODS = '''    // --- ui18 helpers ---
    public static boolean isFullscreenMode(Activity activity) {
        try {
            if (sFullscreenActive || HDPanelAnimator.isNativeFullscreen(activity)) {
                return true;
            }
            if (activity != null && (activity.getWindow().getAttributes().flags & android.view.WindowManager.LayoutParams.FLAG_FULLSCREEN) != 0) {
                return true;
            }
        } catch (Throwable ignored) {
        }
        return false;
    }

    private static int defaultPortraitVideoH(Activity activity) {
        int w = activity.getResources().getDisplayMetrics().widthPixels;
        int h = activity.getResources().getDisplayMetrics().heightPixels;
        int videoH = (int) (w * 9f / 16f);
        int maxH = (int) (h * 0.5f);
        return videoH > maxH ? maxH : videoH;
    }

    public static boolean isVerticalVideoInActivity(Activity activity) {
        try {
            if (activity == null) return false;
            View coord = activity.findViewById(ID_COORD);
            Object orient = findOrientField(coord, 0);
            return orient != null && "VERTICAL".equals(orient.toString());
        } catch (Throwable ignored) {
            return false;
        }
    }

    private static Object findOrientField(Object obj, int depth) {
        if (obj == null || depth > 10) return null;
        Class<?> cls = obj.getClass();
        while (cls != null && cls != Object.class) {
            Field[] fs;
            try { fs = cls.getDeclaredFields(); } catch (Throwable t) { break; }
            for (Field f : fs) {
                try {
                    if ("tv.danmaku.biliplayerv2.DisplayOrientation".equals(f.getType().getName())) {
                        f.setAccessible(true);
                        Object v = f.get(obj);
                        if (v != null) return v;
                    }
                } catch (Throwable ignored) {
                }
            }
            cls = cls.getSuperclass();
        }
        if (obj instanceof ViewGroup) {
            ViewGroup g = (ViewGroup) obj;
            for (int i = 0; i < g.getChildCount(); i++) {
                Object r = findOrientField(g.getChildAt(i), depth + 1);
                if (r != null) return r;
            }
        }
        return null;
    }

    private static int sLastInnerH = -1;

    public static void setPortraitVideoHeight(Activity activity, int newH) {
        if (activity == null || newH <= 0) return;
        try {
            sCustomVideoH = newH;
            sVideoH = newH;
            sLastInnerH = newH;
            View coord = activity.findViewById(ID_COORD);
            View content = activity.findViewById(ID_CONTENT);
            if (coord == null || content == null) return;
            applyInnerVideoHeight(coord, newH);
            applyPortraitLp(coord, content);
        } catch (Throwable ignored) {
        }
    }

    private static void applyInnerVideoHeight(View coord, int newH) {
        int[] ids = new int[] { 0x7f093e42, 0x7f093e4b, 0x7f093e43 };
        for (int id : ids) {
            View v = coord.findViewById(id);
            if (v == null) continue;
            ViewGroup.LayoutParams lp = v.getLayoutParams();
            if (lp != null) {
                lp.height = newH;
                v.setLayoutParams(lp);
            }
            v.requestLayout();
        }
        View va = coord.findViewById(0x7f093e42);
        if (va != null && va.getWidth() > 0) {
            float ratio = va.getWidth() / (float) newH;
            try {
                Method m = va.getClass().getMethod("setAspectRatio", float.class);
                m.invoke(va, Float.valueOf(ratio));
            } catch (Throwable ignored) {
            }
            va.requestLayout();
        }
    }
'''

OLD_APPLY = '''            if (portrait) {
                if (!sEntered) {
                    enter(activity, coord, content);
                } else if (!lpIsPortrait(coord, content)) {
                    applyPortraitLp(coord, content);
                }
            } else if (sEntered) {'''

NEW_APPLY = '''            if (portrait) {
                // hdUi18Fix: do not fight native fullscreen layout while in fullscreen.
                if (isFullscreenMode(activity)) {
                    return;
                }
                if (!sEntered) {
                    enter(activity, coord, content);
                }
                boolean vertVid = isVerticalVideoInActivity(activity);
                if (vertVid && sCustomVideoH > 0) {
                    sVideoH = sCustomVideoH;
                } else if (!vertVid && sCustomVideoH != 0) {
                    sCustomVideoH = 0;
                    sVideoH = defaultPortraitVideoH(activity);
                }
                if (sLastInnerH != sVideoH) {
                    sLastInnerH = sVideoH;
                    applyInnerVideoHeight(coord, sVideoH);
                }
                if (!lpIsPortrait(coord, content)) {
                    applyPortraitLp(coord, content);
                }
            } else if (sEntered) {'''

OLD_GUARD = '''            public void onGlobalLayout() {
                if (!sEntered || sCoordRef == null || sContentRef == null) {
                    return;
                }
                Activity a = ref != null ? ref.get() : null;
                if (a == null || a.isFinishing()) {
                    return;
                }
'''
NEW_GUARD = OLD_GUARD + '''                if (isFullscreenMode(a)) {
                    return;
                }
'''

NATIVE_M = '''    public static boolean isNativeFullscreen(Activity activity) {
        try {
            Object repo = findRepo(activity);
            if (repo != null) {
                Object st = repo.getClass().getMethod("h").invoke(repo);
                return st != null && st.toString().contains("isFullscreen=true");
            }
        } catch (Throwable ignored) { }
        return false;
    }
'''

CLEAN_SMALI_METHOD = '''.method public dispatchTouchEvent(Landroid/view/MotionEvent;)Z
    .locals 3

    invoke-static {p0, p1}, Ltv/danmaku/bilibilihd/ui/HDVideoHeightDragHelper;->onTouch(Landroid/app/Activity;Landroid/view/MotionEvent;)Z

    move-result v0

    if-nez v0, :cond_ui19_drag_consumed

    invoke-static {p0, p1}, Ltv/danmaku/bilibilihd/ui/HDIntroSwipeHelper;->onTouch(Landroid/app/Activity;Landroid/view/MotionEvent;)Z

    move-result v0

    if-eqz v0, :cond_ui3_super_dispatch

    invoke-static {}, Ltv/danmaku/bilibilihd/ui/HDIntroSwipeHelper;->nextReplay()Landroid/view/MotionEvent;

    move-result-object v1

    :cond_ui3_replay_loop
    if-nez v1, :cond_ui3_replay_body

    goto :cond_ui3_consumed

    :cond_ui3_replay_body
    invoke-super {p0, v1}, Lcom/bilibili/ship/theseus/hd/detail/d;->dispatchTouchEvent(Landroid/view/MotionEvent;)Z

    invoke-virtual {v1}, Landroid/view/MotionEvent;->recycle()V

    invoke-static {}, Ltv/danmaku/bilibilihd/ui/HDIntroSwipeHelper;->nextReplay()Landroid/view/MotionEvent;

    move-result-object v1

    goto :cond_ui3_replay_loop

    :cond_ui19_drag_consumed
    const/4 v0, 0x1

    return v0

    :cond_ui3_consumed
    const/4 v0, 0x1

    return v0

    :cond_ui3_super_dispatch
    invoke-super {p0, p1}, Lcom/bilibili/ship/theseus/hd/detail/d;->dispatchTouchEvent(Landroid/view/MotionEvent;)Z

    move-result v0

    return v0
.end method'''

pa = os.path.join(ROOT, ANIM_REL)
ph = os.path.join(ROOT, HELPER_REL)
pd = os.path.join(ROOT, DRAG_REL)
ps = os.path.join(ROOT, SMALI_REL)
pdiag = os.path.join(ROOT, DIAG_REL)

sa = open(pa, encoding='utf-8').read()
sh = open(ph, encoding='utf-8').read()
ss = open(ps, encoding='utf-8').read()

drag_ok = os.path.exists(pd) and DRAG_MARKER in open(pd, encoding='utf-8').read()
smali_ok = SMALI_FIX_MARKER in ss and 'if-nez v0, :cond_ui19_drag_consumed' in ss and 'HDTouchDiag' not in ss
helper_ok = HELPER_MARKER in sh and 'sLastInnerH' in sh
anim_ok = ANIMATOR_MARKER in sa
diag_gone = not os.path.exists(pdiag)

if drag_ok and smali_ok and helper_ok and anim_ok and diag_gone:
    print('SKIP [ui18/ui19] already clean and applied')
    sys.exit(0)

if not anim_ok:
    anchor = '    private static Object findRepo(Activity act) {'
    assert anchor in sa, 'findRepo anchor missing'
    open(pa, 'w', encoding='utf-8').write(sa.replace(anchor, NATIVE_M + anchor, 1))

if HELPER_MARKER not in sh:
    assert 'private static int sVideoH;' in sh
    sh = sh.replace('private static int sVideoH;', 'private static int sVideoH;\n    private static int sCustomVideoH;', 1)
    assert OLD_APPLY in sh, 'OLD_APPLY not found'
    sh = sh.replace(OLD_APPLY, NEW_APPLY, 1)
    assert OLD_GUARD in sh, 'OLD_GUARD not found'
    sh = sh.replace(OLD_GUARD, NEW_GUARD, 1)
    anchor_lp = '    private static void applyPortraitLp(View coord, View content) {'
    assert anchor_lp in sh
    sh = sh.replace(anchor_lp, HELPER_METHODS + anchor_lp, 1)
    open(ph, 'w', encoding='utf-8').write(sh)
elif 'sLastInnerH' not in sh:
    s0 = sh.index('    // --- ui18 helpers ---')
    e0 = sh.index('    private static void applyPortraitLp(View coord, View content) {', s0)
    sh = sh[:s0] + HELPER_METHODS + sh[e0:]
    if 'if (sLastInnerH != sVideoH)' not in sh:
        old_chunk = '''                if (!lpIsPortrait(coord, content)) {
                    applyPortraitLp(coord, content);
                }'''
        new_chunk = '''                if (sLastInnerH != sVideoH) {
                    sLastInnerH = sVideoH;
                    applyInnerVideoHeight(coord, sVideoH);
                }
                if (!lpIsPortrait(coord, content)) {
                    applyPortraitLp(coord, content);
                }'''
        assert old_chunk in sh, 'apply lp chunk missing for upgrade'
        sh = sh.replace(old_chunk, new_chunk, 1)
    open(ph, 'w', encoding='utf-8').write(sh)

if not drag_ok:
    open(pd, 'w', encoding='utf-8').write(DRAG_JAVA)
    print('Wrote HDVideoHeightDragHelper.java')

if os.path.exists(pdiag):
    os.remove(pdiag)
s_start = ss.index('.method public dispatchTouchEvent(Landroid/view/MotionEvent;)Z')
s_end = ss.index('.end method', s_start) + len('.end method')
ss = ss[:s_start] + CLEAN_SMALI_METHOD + ss[s_end:]
open(ps, 'w', encoding='utf-8').write(ss)
print('APPLIED [ui18/ui19] fixed touch hook (if-nez) + safe vertical-video height drag')
