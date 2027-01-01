#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ui22: Keep intro & comment module glued to the moving video divider and screen bottom.

During height drag:
- content_container top stays constrained to ID_COORD bottom (moves 1:1 with video bottom),
- content_container height is fixed once at drag start to full parent height (bottomToBottom=UNSET)
  so its bottom always extends past screen bottom and is clipped -> white module always fills
  to screen bottom with zero black gap, while its height never changes (no per-frame measure
  of RecyclerViews / ComposeViews, layout-only repositioning at finger speed).
- apply() and onGlobalLayout guard do not touch LP during active drag.
On UP, restores standard height=0 + bottomToBottom=PARENT once.
Idempotent via marker hdUi22ContentFollowDivider.
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# hdUi30Gate: committed scripts/java/*.java are already the post-ui26-revert state. These historical
# panel-animation experiments assume pre-revert Java sources and would overwrite / re-slice them
# (e.g. ui22 drops ~33KB of HDPlayerPortraitHelper, ui16 looks for a removed defer block), breaking
# fresh rebuilds. Skip when ui26 revert is present; final Java sources are shipped as-is.
_ANIM_JAVA_GATE = os.path.join(ROOT, 'scripts/java/com/bilibili/ship/theseus/hd/detail/HDPanelAnimator.java')
try:
    if 'hdUi26RevertAnim' in open(_ANIM_JAVA_GATE, encoding='utf-8').read():
        print('SKIP [ui22] obsolete panel-animation experiment (ui26 revert already present in Java sources)')
        sys.exit(0)
except OSError:
    pass

HELPER_REL = 'scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java'
MARKER = 'hdUi22ContentFollowDivider'

BEGIN_DRAG_BLOCK = '''    public static void beginHeightDrag(Activity activity) {
        sHeightDragging = true; // hdUi22ContentFollowDivider
        try {
            View coord = activity != null ? activity.findViewById(ID_COORD) : null;
            View content = activity != null ? activity.findViewById(ID_CONTENT) : null;
            if (coord != null) applyInnerVideoHeight(coord, sVideoH);
            if (content != null && content.getParent() instanceof View) {
                int ph = ((View) content.getParent()).getHeight();
                if (ph <= 0) {
                    ph = content.getHeight() + sVideoH;
                }
                Object olp = content.getLayoutParams();
                if (isConstraintLp(olp) && ph > 0) {
                    ViewGroup.LayoutParams vglp = (ViewGroup.LayoutParams) olp;
                    vglp.width = 0;
                    vglp.height = ph;
                    setIntField(olp, "leftToLeft", PARENT);
                    setIntField(olp, "leftToRight", UNSET);
                    setIntField(olp, "rightToRight", PARENT);
                    setIntField(olp, "rightToLeft", UNSET);
                    setIntField(olp, "topToTop", UNSET);
                    setIntField(olp, "topToBottom", ID_COORD);
                    setIntField(olp, "bottomToBottom", UNSET);
                    setIntField(olp, "bottomToTop", UNSET);
                    resolveLp(content, olp);
                    content.setLayoutParams(vglp);
                }
                if (content.getTranslationY() != 0f) {
                    content.setTranslationY(0f);
                }
                if (content.getVisibility() != View.VISIBLE) {
                    content.setVisibility(View.VISIBLE);
                }
            }
        } catch (Throwable ignored) {
        }
    }

    public static void endHeightDrag() {
        sHeightDragging = false;
        try {
            Activity a = sActivity != null ? sActivity.get() : null;
            if (a != null && !a.isFinishing() && isActivityPortraitLocal(a) && !isFullscreenMode(a)) {
                View coord = a.findViewById(ID_COORD);
                View content = a.findViewById(ID_CONTENT);
                if (coord != null && content != null) {
                    if (content.getTranslationY() != 0f) {
                        content.setTranslationY(0f);
                    }
                    applyPortraitLp(coord, content);
                }
            }
        } catch (Throwable ignored) {
        }
    }

    public static boolean isHeightDragging() {'''

GUARD_SKIP = '''                if (sHeightDragging || HDVideoHeightDragHelper.isDragging()) {
                    return;
                }
'''

p = os.path.join(ROOT, HELPER_REL)
sh = open(p, encoding='utf-8').read()

if MARKER in sh:
    print('SKIP [ui22] already applied')
    sys.exit(0)

# 1. Replace beginHeightDrag..endHeightDrag block (up to isHeightDragging())
s0 = sh.index('    public static void beginHeightDrag(Activity activity) {')
e0 = sh.index('    public static boolean isHeightDragging() {', s0)
sh = sh[:s0] + BEGIN_DRAG_BLOCK + sh[e0 + len('    public static boolean isHeightDragging() {'):]

# 2. Guard pure return during height drag
g0 = sh.index('                if (sHeightDragging || HDVideoHeightDragHelper.isDragging()) {')
g1 = sh.index('                maintainNonFullscreenHeight(a, sCoordRef);', g0)
sh = sh[:g0] + GUARD_SKIP + sh[g1:]

# 3. apply() skip LP work during active drag in portrait non-fullscreen
anchor_apply = '''                if (isFullscreenMode(activity)) {
                    applyFullscreenLp(activity, coord, content);
                    return;
                }
'''
assert anchor_apply in sh, 'apply fs block missing'
sh = sh.replace(anchor_apply, anchor_apply + '                if (sHeightDragging || HDVideoHeightDragHelper.isDragging()) {\n                    return;\n                }\n', 1)

open(p, 'w', encoding='utf-8').write(sh)
print('APPLIED [ui22] content module follows divider 1:1 and stays glued to screen bottom')
