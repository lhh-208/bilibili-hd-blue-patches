#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui19: Idempotent touch-safety guard on top of ui18.
- Ensures HDVideoHeightDragHelper.java is the hardened self-resetting version
  (marker hdUi19VideoHeightDragSafe) and writes canonical source if missing/stale.
- Ensures HDUnitedBizDetailsActivity.dispatchTouchEvent consumes height-drag touches ONLY
  when the helper returns true (if-nez v0, :cond_ui19_drag_consumed), never on false.
- Removes any temporary HDTouchDiag probe source/class reference.
SKIP on already-clean trees.
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRAG_REL = 'scripts/java/tv/danmaku/bilibilihd/ui/HDVideoHeightDragHelper.java'
DIAG_REL = 'scripts/java/tv/danmaku/bilibilihd/ui/HDTouchDiag.java'
SMALI_REL = 'work/apktool-out/smali_classes9/com/bilibili/ship/theseus/hd/detail/HDUnitedBizDetailsActivity.smali'
DRAG_MARKER = 'hdUi19VideoHeightDragSafe'
DRAG_JAVA = 'package tv.danmaku.bilibilihd.ui;\n\nimport android.app.Activity;\nimport android.view.MotionEvent;\nimport android.view.View;\n\nimport java.lang.reflect.Field;\n\n/**\n * Portrait-mode bottom-edge height drag for VERTICAL (9:16) videos only.\n * hdUi19VideoHeightDragSafe\n *\n * Touch policy (critical):\n *  - Returns true ONLY for events belonging to an active edge drag gesture whose ACTION_DOWN\n *    started inside +-24dp of the video bottom edge on a vertical video in non-fullscreen portrait.\n *  - Returns false for EVERYTHING else so normal player, intro and comment touches flow untouched.\n *  - Always resets drag state on ACTION_DOWN, on non-portrait/fullscreen switch and on UP/CANCEL,\n *    so a stale drag can never swallow subsequent touches.\n */\npublic final class HDVideoHeightDragHelper {\n\n    private static boolean sDragging;\n    private static float sStartY;\n    private static int sStartH;\n    private static int sLastAppliedH;\n\n    private HDVideoHeightDragHelper() {\n    }\n\n    public static boolean onTouch(Activity activity, MotionEvent ev) {\n        try {\n            return handle(activity, ev);\n        } catch (Throwable t) {\n            sDragging = false;\n            return false;\n        }\n    }\n\n    private static boolean handle(Activity activity, MotionEvent ev) {\n        if (activity == null || ev == null) {\n            sDragging = false;\n            return false;\n        }\n        int action = ev.getActionMasked();\n        if (action == MotionEvent.ACTION_DOWN) {\n            sDragging = false; // never carry stale drag across gestures\n        }\n        if (!HDResponsiveUi.isPortrait() || HDPlayerPortraitHelper.isFullscreenMode(activity)) {\n            sDragging = false;\n            return false;\n        }\n        View coord = activity.findViewById(0x7f090978);\n        if (coord == null) {\n            sDragging = false;\n            return false;\n        }\n\n        if (action == MotionEvent.ACTION_DOWN) {\n            int[] loc = new int[2];\n            coord.getLocationInWindow(loc);\n            float edgeY = loc[1] + coord.getHeight();\n            float y = ev.getY();\n            float density = activity.getResources().getDisplayMetrics().density;\n            float slop = 24f * density;\n            // Cheap coordinate check FIRST: avoids reflection walk on 99.9% of touches.\n            if (Math.abs(y - edgeY) > slop) {\n                return false;\n            }\n            if (!isVerticalVideo(coord)) {\n                return false;\n            }\n            int curH = coord.getLayoutParams() != null ? coord.getLayoutParams().height : coord.getHeight();\n            if (curH <= 0) curH = coord.getHeight();\n            sDragging = true;\n            sStartY = y;\n            sStartH = curH;\n            sLastAppliedH = curH;\n            return true;\n        }\n\n        if (!sDragging) {\n            return false;\n        }\n\n        if (action == MotionEvent.ACTION_MOVE) {\n            float density = activity.getResources().getDisplayMetrics().density;\n            int minH = Math.round(280f * density);\n            int maxH = Math.round(activity.getResources().getDisplayMetrics().heightPixels * 0.78f);\n            int newH = Math.round(sStartH + (ev.getY() - sStartY));\n            if (newH < minH) newH = minH;\n            if (newH > maxH) newH = maxH;\n            if (Math.abs(newH - sLastAppliedH) >= 3) {\n                sLastAppliedH = newH;\n                HDPlayerPortraitHelper.setPortraitVideoHeight(activity, newH);\n            }\n            return true;\n        }\n\n        if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {\n            sDragging = false;\n            return true;\n        }\n        return true;\n    }\n\n    private static boolean isVerticalVideo(View root) {\n        Object orient = findOrientationField(root, 0);\n        return orient != null && "VERTICAL".equals(orient.toString());\n    }\n\n    private static Object findOrientationField(Object obj, int depth) {\n        if (obj == null || depth > 10) return null;\n        Class<?> cls = obj.getClass();\n        while (cls != null && cls != Object.class) {\n            Field[] fs;\n            try { fs = cls.getDeclaredFields(); } catch (Throwable t) { break; }\n            for (Field f : fs) {\n                try {\n                    if ("tv.danmaku.biliplayerv2.DisplayOrientation".equals(f.getType().getName())) {\n                        f.setAccessible(true);\n                        Object v = f.get(obj);\n                        if (v != null) return v;\n                    }\n                } catch (Throwable ignored) {\n                }\n            }\n            cls = cls.getSuperclass();\n        }\n        if (obj instanceof android.view.ViewGroup) {\n            android.view.ViewGroup g = (android.view.ViewGroup) obj;\n            for (int i = 0; i < g.getChildCount(); i++) {\n                Object r = findOrientationField(g.getChildAt(i), depth + 1);\n                if (r != null) return r;\n            }\n        }\n        return null;\n    }\n}\n'

pd = os.path.join(ROOT, DRAG_REL)
ps = os.path.join(ROOT, SMALI_REL)
pdiag = os.path.join(ROOT, DIAG_REL)

changed = False
if not (os.path.exists(pd) and DRAG_MARKER in open(pd, encoding='utf-8').read()):
    open(pd, 'w', encoding='utf-8').write(DRAG_JAVA)
    changed = True
    print('ui19: rewrote hardened HDVideoHeightDragHelper.java')

ss = open(ps, encoding='utf-8').read()
if 'HDTouchDiag' in ss or 'if-eqz v0, :cond_ui3_consumed' in ss.split('.method public dispatchTouchEvent(Landroid/view/MotionEvent;)Z')[1].split('.end method')[0]:
    # Delegate canonical dispatchTouchEvent rewrite to ui18 repair logic by importing it via runpy
    import runpy
    u18 = os.path.join(ROOT, 'scripts', 'apply_ui18_fixes.py')
    # Remove smali marker temporarily in memory not needed: ui18 skips only when smali_ok True.
    # Here smali is dirty, so running ui18 script rewrites CLEAN_SMALI_METHOD cleanly.
    runpy.run_path(u18, run_name='__main__')
    changed = True

if os.path.exists(pdiag):
    os.remove(pdiag)
    changed = True

if not changed:
    print('SKIP [ui19] touch-safety guard already satisfied')
