#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ui15 fix: 评论发图片「选图能选，但发出去只有文字 / 提示不支持发送图片」——补上传服务 + 改写带图评论请求身份。

根因（真机日志 + smali 证实）：
  1) CommentLightPublishDialog 提交时 CommentSubmitReducerKt.uploadImages() 先取
       BLRouter.get(com.bilibili.following.e.class, "following")
     该接口（following 模块的图片上传服务）在 HD 包里没有任何实现类/注册（手机版由 following 模块提供），
     get 返回 null 后 uploadImages 直接 return null → 已选图片列表被静默丢弃，最后只发出文字。
  2) 补上传后服务端 /x/v2/reply/add 返回错误「不支持发送图片」：okretro 的
     DefaultRequestInterceptor.addCommonParam() 给所有请求统一塞入 mobi_app=android_hd（以及 HD appkey/build），
     B 站服务端对 android_hd 不开放图片评论。

做法：
  A) 在 uploadImages 取完 BLRouter 服务后插入
       invoke-static {p1}, Ltv/danmaku/bilibilihd/ui/HDCommentImageUploader;->ensure(Ljava/lang/Object;)Ljava/lang/Object;
       move-result-object p1
     Java helper HDCommentImageUploader 在服务为 null 时用动态代理实现 com.bilibili.following.e：
     a(r, ctx, ignoreWatermark, cont) 解析 content:// / file:// 选图 URI 到本地缓存文件；
     b(file, ctx, index, ignoreWatermark, cont) 走应用内已有的 followingcard 图片上传接口
     （com.bilibili.bplus.followingcard.net.c.W -> /x/dynamic/feed/draw/upload_bfs，
      参数与包内 ImageUploader 相同：biz=draw、category=daily、pos=index、access_key），
     把响应包装成 com.bilibili.following.r(url,width,height,size,mime) 返回给 FollowingPublishKt。
  B) 在 DefaultRequestInterceptor.addCommonParam() 末尾插入：当参数 Map 同时含 pictures 与 oid
     （即带图评论 /x/v2/reply/add 请求）时，把公共参数里的 mobi_app/appkey/build 覆盖为手机 Android 版
     （mobi_app=android、appkey=LibBili.getAppKey("android")、build=8000000），之后 signQuery(map) 会按
     覆盖后的 appkey 重新签名。其它请求（普通文字评论、动态、播放等）完全不受影响。

幂等：两个补丁各自用标记（HDCommentImageUploader / hdUi15PicIdentity）检测跳过；
首次运行备份原文件到 work/orig_ui15_backup/。
"""
import io
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "work", "apktool-out")
BACKUP = os.path.join(ROOT, "work", "orig_ui15_backup")
PREFIX = "[ui15] "

REL_SUBMIT = "smali_classes23/com/bilibili/app/comm/opus/lightpublish/page/comment/reducer/CommentSubmitReducerKt.smali"
REL_INTERCEPTOR = "smali_classes8/com/bilibili/okretro/interceptor/DefaultRequestInterceptor.smali"

MARK_A = "HDCommentImageUploader"
MARK_B = "hdUi15PicIdentity"

OLD_A = """    invoke-virtual {p1, v4, v1}, Lcom/bilibili/lib/blrouter/BLRouter;->get(Ljava/lang/Class;Ljava/lang/String;)Ljava/lang/Object;

    .line 74
    .line 75
    .line 76
    move-result-object p1

    .line 77
    check-cast p1, Lcom/bilibili/following/e;"""

NEW_A = """    invoke-virtual {p1, v4, v1}, Lcom/bilibili/lib/blrouter/BLRouter;->get(Ljava/lang/Class;Ljava/lang/String;)Ljava/lang/Object;

    .line 74
    .line 75
    .line 76
    move-result-object p1

    invoke-static {p1}, Ltv/danmaku/bilibilihd/ui/HDCommentImageUploader;->ensure(Ljava/lang/Object;)Ljava/lang/Object;

    move-result-object p1

    .line 77
    check-cast p1, Lcom/bilibili/following/e;"""

OLD_B = """    .line 87
    invoke-interface {p1, v0, v1}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;

    .line 88
    .line 89
    .line 90
    return-void
.end method"""

NEW_B = """    .line 87
    invoke-interface {p1, v0, v1}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;

    # MARK: hdUi15PicIdentity - picture comment requests must look like the Android phone app
    const-string v0, "pictures"

    invoke-interface {p1, v0}, Ljava/util/Map;->containsKey(Ljava/lang/Object;)Z

    move-result v0

    if-eqz v0, :cond_hd15_pic_0

    const-string v0, "oid"

    invoke-interface {p1, v0}, Ljava/util/Map;->containsKey(Ljava/lang/Object;)Z

    move-result v0

    if-eqz v0, :cond_hd15_pic_0

    const-string v0, "mobi_app"

    const-string v1, "android"

    invoke-interface {p1, v0, v1}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;

    const-string v0, "build"

    const-string v1, "8000000"

    invoke-interface {p1, v0, v1}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;

    :cond_hd15_pic_0

    .line 88
    .line 89
    .line 90
    return-void
.end method"""


def patch(rel, name, old, new, marker):
    p = os.path.join(OUT, rel)
    if not os.path.exists(p):
        raise SystemExit(PREFIX + "FAIL missing " + rel)
    txt = io.open(p, "r", encoding="utf-8").read()
    if marker in txt:
        print(PREFIX + "SKIP " + name + " already applied")
        return
    if txt.count(old) != 1:
        raise SystemExit("%sFAIL %s anchor count=%d (expected 1)" % (PREFIX, name, txt.count(old)))
    backup = os.path.join(BACKUP, rel)
    if not os.path.exists(backup):
        os.makedirs(os.path.dirname(backup), exist_ok=True)
        shutil.copy2(p, backup)
    txt2 = txt.replace(old, new, 1)
    assert txt2.count(marker) == 1, "marker count != 1 after patch: " + name
    io.open(p, "w", encoding="utf-8", newline="\n").write(txt2)
    print(PREFIX + "APPLIED " + name)


def main():
    patch(REL_SUBMIT, "comment uploadImages fallback uploader", OLD_A, NEW_A, MARK_A)
    patch(REL_INTERCEPTOR, "picture comment request identity", OLD_B, NEW_B, MARK_B)


if __name__ == "__main__":
    main()
