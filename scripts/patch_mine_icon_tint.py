#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tint server-provided "mine" sidebar menu icons (\uff08\u5173\u6ce8/\u6d88\u606f/\u8bfe\u7a0b/\u9752\u5c11\u5e74/\u5ba2\u670d/\u8bbe\u7f6e\uff09from brand pink to Bilibili blue.

Those entries come from AccountMine.recommendSectionList / moreSectionList; the icons are
remote PNGs (#FF6699 line icons) loaded in yu2/b.u1 via BiliImageLoader. Local items
(offline/history/favorite/watch-later) have icon == null and are skipped so their already
recolored blue drawables are untouched.

Usage: python3 scripts/patch_mine_icon_tint.py [apktool_out_dir]
Idempotent.
"""
import os, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else 'work/apktool-out'
P = os.path.join(ROOT, 'smali_classes16/yu2/b.smali')
MARK = 'bili-mine-icon-blue-tint'

s = open(P, encoding='utf-8').read()
if MARK in s:
    print('SKIP (already applied)')
    sys.exit(0)

old_locals = '''
.method public u1(Lcom/bilibili/lib/homepage/mine/MenuGroup$Item;)V
    .locals 2'''
new_locals = '''
.method public u1(Lcom/bilibili/lib/homepage/mine/MenuGroup$Item;)V
    # ''' + MARK + '''
    .locals 3'''
assert s.count(old_locals) == 1, s.count(old_locals)
s = s.replace(old_locals, new_locals)

anchor = '''    invoke-virtual {v0, v1}, Lcom/bilibili/lib/image2/ImageRequestBuilder;->into(Lcom/bilibili/lib/image2/view/BiliImageView;)V

    .line 73
    .line 74
    .line 75
    iget-object v0, p0, Lyu2/b;->g:Landroid/widget/TextView;'''
assert s.count(anchor) == 1, s.count(anchor)
inject = '''    invoke-virtual {v0, v1}, Lcom/bilibili/lib/image2/ImageRequestBuilder;->into(Lcom/bilibili/lib/image2/view/BiliImageView;)V

    # ''' + MARK + ''': tint remote pink (#FF6699) sidebar icons to brand blue (#66D1FF)
    iget-object v0, p1, Lcom/bilibili/lib/homepage/mine/MenuGroup$Item;->icon:Ljava/lang/String;

    if-eqz v0, :cond_2

    invoke-static {v0}, Lkotlin/text/StringsKt;->isBlank(Ljava/lang/CharSequence;)Z

    move-result v0

    if-nez v0, :cond_2

    iget-object v0, p0, Lyu2/b;->f:Lcom/bilibili/lib/image2/view/BiliImageView;

    const v1, -0x992e01

    sget-object v2, Landroid/graphics/PorterDuff$Mode;->SRC_IN:Landroid/graphics/PorterDuff$Mode;

    invoke-virtual {v0, v1, v2}, Landroid/widget/ImageView;->setColorFilter(ILandroid/graphics/PorterDuff$Mode;)V

    :cond_2

    .line 73
    .line 74
    .line 75
    iget-object v0, p0, Lyu2/b;->g:Landroid/widget/TextView;'''
s = s.replace(anchor, inject)
open(P, 'w', encoding='utf-8').write(s)
print('PATCHED', P)
