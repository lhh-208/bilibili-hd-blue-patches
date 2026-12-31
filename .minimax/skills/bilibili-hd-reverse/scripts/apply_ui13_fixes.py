#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ui13 fix: 恢复「评论发图片」入口图标（不依赖服务端对 mobi_app=android_hd 下发的 HIDE）。

背景（已实测验证）：
  B 站 gRPC SubjectDescription 接口在元数据 mobi_app=android_hd 时，对任意 build 版本号
  统一下发 input.editorIconConfig.uploadPictureIconState = HIDE(3)；而 mobi_app=android
  时下发 ENABLE(1)。客户端 comment3/input/e.smali 的 k()（ICommentLightPublishConfig
  的发图图标状态方法）据此返回 IconState.HIDE，导致编辑器工具栏根本不添加图片图标
  （CommentLightPublishDialog 构建工具列表时跳过 k()==HIDE 的项）。

做法：
  仅将 comment3/input/e.smali 的公开方法 k() 改为直接返回 IconState.ENABLE。
  不动评论总开关（input.disabled）、不动截图/充电/投票等其他图标的状态判断。
幂等：通过方法体内的标记注释 hdUi13ForcePicIcon 检测跳过；首次运行备份原 smali 到 work/orig_ui13_backup/。
"""
import os, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "work", "apktool-out")
BACKUP = os.path.join(ROOT, "work", "orig_ui13_backup")
MARK = "hdUi13ForcePicIcon"

REL = "smali_classes23/com/bilibili/app/comment3/input/e.smali"
METHOD_SIG = ".method public k()Lcom/bilibili/app/comm/opus/lightpublish/page/comment/ICommentLightPublishConfig$IconState;"

p = os.path.join(OUT, REL)
with open(p, encoding="utf-8") as f:
    txt = f.read()

if MARK in txt:
    print("SKIP [ui13] comment upload-picture icon force ENABLE already applied")
    sys.exit(0)

start = txt.find(METHOD_SIG)
if start < 0:
    raise SystemExit("FAIL [ui13] cannot find method signature k() in comment3/input/e.smali")
end_tag = ".end method"
end = txt.find(end_tag, start)
if end < 0:
    raise SystemExit("FAIL [ui13] cannot find end of k() method")
end += len(end_tag)

old_block = txt[start:end]
if old_block.count("return-object") != 1:
    raise SystemExit(f"FAIL [ui13] unexpected k() shape (return-object count={old_block.count('return-object')}), expected 1")
if "CommentSubjectDescription$b;->l()" not in old_block or "ICommentLightPublishConfig$IconState;->HIDE" not in old_block:
    raise SystemExit("FAIL [ui13] k() does not reference uploadPicIconState getter l() and IconState HIDE; abort to avoid wrong method")

backup = os.path.join(BACKUP, REL)
if not os.path.exists(backup):
    os.makedirs(os.path.dirname(backup), exist_ok=True)
    shutil.copy2(p, backup)

NEW_BLOCK = f"""{METHOD_SIG}
    .locals 1

    # MARK: {MARK} - server returns HIDE for mobi_app=android_hd; force pic icon visible & enabled
    sget-object v0, Lcom/bilibili/app/comm/opus/lightpublish/page/comment/ICommentLightPublishConfig$IconState;->ENABLE:Lcom/bilibili/app/comm/opus/lightpublish/page/comment/ICommentLightPublishConfig$IconState;

    return-object v0
{end_tag}"""

txt2 = txt[:start] + NEW_BLOCK + txt[end:]
assert txt2.count(MARK) == 1
with open(p, "w", encoding="utf-8") as f:
    f.write(txt2)
print("APPLIED [ui13] comment3 k() upload-picture icon forced to ENABLE")
