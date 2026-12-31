# 复现流水线细则（v1–v9）

工作区内一切命令都在**工作区根目录**执行；`apply_ui*` 脚本按自身位置解析 ROOT（`<ws>/scripts/apply_uiN_fixes.py` → ROOT=`<ws>`），所以脚本必须放在 `<ws>/scripts/` 下。

## 1. 环境与目录

| 依赖 | 位置 / 默认路径 | 说明 |
|---|---|---|
| apktool 3.0.3 | `<ws>/tools/apktool_3.0.3.jar` | 必须 3.x（还原 AndResGuard 资源名）；缺失时从 Apktool 官方 release 取 `apktool_3.0.3.jar` |
| 签名 keystore | `<ws>/tools/mod.keystore` | alias `bilibili-mod`，storepass/keypass `android`；**不在仓库分发私钥**，首次构建时 `build_apk.sh` 用 `keytool` 在本机自动生成 |
| JDK 17 | `/opt/homebrew/opt/openjdk@17/bin/javac`，否则 PATH 的 `javac` | 编译 `scripts/java/**.java`（`-source 8 -target 8`） |
| Android build-tools 36.1.0 | `~/Library/Android/sdk/build-tools/36.1.0/{d8,zipalign,apksigner}` | `build_apk.sh` 写死该路径（另有 `BT=` 变量） |
| android.jar | `~/Library/Android/sdk/platforms/android-36/android.jar`，回退 `android-35` | 编译与 `d8 --lib` 用 |
| Python 3 | `python3`（标准库） | `recolor*.py`、`apply_*.py`、`patch_*.py` |
| Pillow 解释器 | `PILLOW_PYTHON=/usr/bin/python3`（macOS 自带 Pillow；一键脚本会自动探测） | 只有 `recolor_png_hue.py` 需要 |
| 源 APK | 默认 `~/Downloads/iBiliPlayer-bili.apk` 或首个参数 | 128,166,430 字节，MD5 `62d4004381583d5c188b5bd354956132`，只读；缺失时可从下方官方源下载 |

**官方源 APK 下载（自动获取基准包）**：官方链接为 `https://dl.hdslb.com/mobile/latest/android_hd/iBiliPlayer-bili.apk?t=20261230`。**不要直接裸跑 `curl`**——该 CDN（Tengine）默认拦截 curl UA / HEAD 请求返回 `403 Forbidden`；带浏览器 User-Agent 即可正常下载（已实测返回完整文件且 MD5 等于基准）：

```bash
curl -fL -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36" \
  -o "$HOME/Downloads/iBiliPlayer-bili.apk" \
  "https://dl.hdslb.com/mobile/latest/android_hd/iBiliPlayer-bili.apk?t=20261230"
# 校验：macOS `md5 -q ...`，Linux `md5sum ...`，应输出 62d4004381583d5c188b5bd354956132（128,166,430 字节）
```

下载后务必核对 MD5 再跑 `reproduce_all.sh`；`latest` 链接若日后指向新版本导致 MD5 不符，停下请用户提供 2.0.1 基准包。

目录布局：

```
<ws>/
├── scripts/          # 来自 skill 的 scripts/（apply_ui*、recolor*、patch_*、java/、build_apk.sh、reproduce_all.sh）
├── tools/            # apktool_3.0.3.jar、mod.keystore
├── work/apktool-out/ # apktool 解码后的工程（改动都落在这里）
└── out/              # iBiliPlayer-bilibili-blue-{unsigned,aligned,signed}.apk
```

## 2. 手工执行的完整命令序列（与 `reproduce_all.sh` 等价）

> 顺序必须一致；任何一步失败都从 [0] 重新开始，不要跳过或插队。

**[0] 解码**（约 2.5 GB）：

```bash
java -Xmx6g -jar tools/apktool_3.0.3.jar d -f -o work/apktool-out ~/Downloads/iBiliPlayer-bili.apk
```

**[1] 粉 → 蓝改色 + 防退出补丁**

```bash
python3 scripts/recolor.py work/apktool-out
#   res/**/*.xml 全部 hex 颜色 + 指定 smali（Compose 主题 5 文件等）的 0xff 粉常量；HSL 条件 S>=12,3<=L<=99,327<=H<=352 或资源名含 pink/Pi<n>；排除 b00020/cf6679；色相旋到 198°，保持 S/L/A
python3 scripts/recolor_theme_map.py work/apktool-out/smali_classes7/o81/c.smali work/apktool-out/smali_classes16/iw2/a.smali
python3 scripts/fix_const16.py work/apktool-out/smali_classes7/o81/c.smali
#   recolor_theme_map 把部分粉常量换成蓝色后超出 const/16 范围，这一步升级为 const
/usr/bin/python3 scripts/recolor_png_hue.py \
  work/apktool-out/res/mipmap-*/ic_launcher*.png \
  work/apktool-out/res/drawable-xxhdpi/ic_logo_default.png \
  work/apktool-out/res/drawable-xxhdpi/default_share_image.png \
  work/apktool-out/res/drawable-xxhdpi/ic_brand_splash_mode_select.png
python3 scripts/recolor_png.py apply work/apktool-out/res/drawable-xxhdpi/bili_nologin_avatar.png
python3 scripts/patch_libbili.py work/apktool-out/lib/arm64-v8a/libbili.so
#   文件偏移 0x8da0：ff8300d1 fd7b01a9 → 52800000 d65f03c0（mov w0,#0; ret），绕过重签名触发的延迟退出
```

**[2] ui2 + 毛玻璃胶囊导航 + 侧栏图标**

```bash
python3 scripts/apply_ui2_fixes.py                       # 问题 1/2/4/6 + 历史 Tab 过渡（ui2）
python3 scripts/apply_capsule_nav.py work/apktool-out     # 布局/颜色/drawable，并插入 NavCapsuleBlurView
python3 scripts/patch_tabhost_clear_bg.py work/apktool-out # TabHost.M() 条件清掉 container 白底
python3 scripts/patch_mine_icon_tint.py work/apktool-out   # 我的页远程侧栏图标蓝 ColorFilter
```

**[3] ui3 → ui9**（每个都是幂等脚本；ui4 起用到 `scripts/java/**.java` 里的 helper，最后在构建时统一编译注入）

```bash
python3 scripts/apply_ui3_fixes.py   # 简介面板手势 + 解除强制横屏 + 竖屏自适应（HDUiOrientationHelper.smali、values-port）
python3 scripts/apply_ui4_fixes.py   # v2：竖屏简介评论同屏/闪烁三因/动态页/旋转不重建/直播更多直播手势
python3 scripts/apply_ui5_fixes.py   # v3：直播抽屉动画+全屏铺满、竖屏直播隐藏、播放页两列、我的页侧栏手势、胶囊模糊重写（Java）
python3 scripts/apply_ui6_fixes.py   # v4：竖屏点全屏强制横屏 + 退出回竖屏
python3 scripts/apply_ui7_fixes.py   # v5：GridLayoutManager.getSpanSize 钳制 mSpanCount，修 3 列网格闪退
python3 scripts/apply_ui8_fixes.py   # v7：直播首页卡片顶距 a→d；简介面板手势接 isPanelExpandedForSwipe/onPanelSwipe
python3 scripts/apply_ui9_fixes.py   # v9：动态页注入 HDResponsiveUi.bindDynamic(p1,p2)
python3 scripts/apply_ui10_fixes.py  # ui10：「我的」页侧栏切出再进入默认展开
python3 scripts/apply_ui11_fixes.py  # ui11：竖屏隐私弹窗边距 + 播放页手势改走 HDIntroSwipeHelper + 非全屏长按 2x
python3 scripts/apply_ui12_fixes.py  # ui12：全屏按钮滑出动画 + 修复滑动收起后点全屏按钮卡死 + 收起/展开宽度逐帧动画 + 全屏左滑唤出修复
python3 scripts/apply_ui13_fixes.py  # ui13：评论编辑器发图片图标强制显示（k() 直接返回 ENABLE）
python3 scripts/apply_ui14_fixes.py  # ui14：简介卡片滑出/收起动画改硬件变换（scaleX + translationX，不再逐帧重排），slop 32dp→18dp
python3 scripts/apply_ui15_fixes.py  # ui15：评论发图上传回退代理（HDCommentImageUploader）+ 带图评论请求 mobi_app/build 改写
```

**[4] 标记校验**：`reproduce_all.sh` 自动跑；手工清单见 §4。

**[5] 回编译 + 对齐 + 签名（含 Java helper dex 注入）**

```bash
bash scripts/build_apk.sh
# = apktool b work/apktool-out → out/...-unsigned.apk
#   → javac 编译 scripts/java/**/*.java（JDK17，-source 8 -target 8，classpath android.jar）
#   → d8 --min-api 21 → 探测 unsigned APK 里已有 classesN.dex 最大编号 → 追加 classes(N+1).dex（基准是 classes25.dex，57,836 字节）
#   → zipalign -f -p 4 → apksigner sign (tools/mod.keystore) → apksigner verify → md5
```

## 3. 幂等与副作用

- `recolor*.py` 只看「当前仍是粉色」才替换，重复跑不会二次改色；`apply_ui2/3` 用 `orig_ui2_backup` / `orig_ui3_backup` 只备份一次原始文件；`apply_ui4–ui9`、`apply_capsule_nav.py`、`patch_tabhost_clear_bg.py`、`patch_mine_icon_tint.py` 都带 marker 或已应用检测，重复跑输出 `already applied / SKIP`。
- `recolor.py` 每次运行（含 `--dry`）都会重写 `work/recolor-report.json`；原始映射存档是 `work/recolor-report.json`，**不要覆盖**。
- `patch_libbili.py` **不幂等**：直接重复运行会 `AssertionError`（orig bytes 不匹配）；只在新解码的树上跑一次。`reproduce_all.sh` 会先读 `libbili.so` 偏移 36256（0x8da0）的 8 字节：`00008052c0035fd6` 已打过就跳过，`ff8300d1fd7b01a9` 才调 `patch_libbili.py`，其它值报错要求 `REDECODE=1`。
- `apply_ui2_fixes.py` / `apply_ui3_fixes.py` 解析 ROOT=`脚本父目录的父目录`；`recolor.py`/`patch_libbili.py` 用命令行传入路径；`apply_capsule_nav.py`/`patch_tabhost_clear_bg.py`/`patch_mine_icon_tint.py` 接受 `apktool-out` 目录参数（默认 `work/apktool-out`）。
- **单独重跑 `apply_ui2_fixes.py` 会回退 3 处 ui3 改动**：它用 `base_text()` 从 `work/orig_ui2_backup` 的原始文件重建文本，会把 `HdMineSidebarController.smali`（`mineContentPadDp` 调用）、`LiveHomeFragment.smali`（`isPortrait` 分支）、`BangumiBaseModularFragmentV4$f.smali`（`isPortraitApp` 偏移）写回 ui2 基线。修法：用 `REDECODE=1 bash scripts/reproduce_all.sh <apk>` 全新解码按全序重跑（不要指望直接重跑 ui3–ui9，因为 ui4 改过的 Manifest 属性会让 ui3 的幂等断言失配）。
- **ui2 阈值片段已修**：`apply_ui2_fixes.py` 的 `issue1()` 原来写死 `const/16 v4, 0x3 → const/16 v4, 0x64`，这个 `const/16` 只在「曾被 ui2 通用循环改过的历史树」上存在，全新解码是 `const/4 v4, 0x3`，会直接 `FAIL 找不到待替换片段`。现已改为 `const/4 v4, 0x3 → const/16 v4, 0x64`，对原始树和已补丁树都幂等（工作区 `scripts/` 与 skill 内副本一致）。
- `build_apk.sh` 每次清空 `work/java-build` 重编并注入一个 `classes(N+1).dex`；重复构建不会重复注入旧 dex（它只往本次 unsigned APK 里加一份）。

## 4. 工作树标记校验（`[4/5]`，33 项）

路径都相对 `work/apktool-out/`，关键词用 `grep -qF`：

| # | 说明 | 文件 | 关键字符串 / 检查 |
|---|---|---|---|
| 1 | 胶囊背景 drawable | `res/drawable/bili_nav_capsule_bg.xml` | `bili_nav_capsule_bg_top` |
| 2 | 布局注入模糊层 | `res/layout/bili_app_fragment_main_hd.xml` | `bili_nav_blur` |
| 3 | 搜索框宽度自适应 | `res/layout/bili_app_fragment_main_hd.xml` | `bili_home_search_width` |
| 4 | 竖屏资源 | `res/values-port/dimens.xml` | `bili_home_search_width` |
| 5 | TabHost 清白底 | `smali_classes7/com/bilibili/lib/homepage/widget/TabHost.smali` | `bili-capsule-clear-unit-bg` |
| 6 | 我的页远程图标着色 | `smali_classes16/yu2/b.smali` | `bili-mine-icon-blue-tint` |
| 7 | 我的页侧栏控制器（ui2） | `smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController.smali` | `OnClickListener` |
| 8 | 首页 tab 阴影色（ui2） | `res/values/colors.xml` | `bili_tab_shadow_start` |
| 9 | 方向助手（ui3+ui4） | `smali_classes16/tv/danmaku/bilibilihd/ui/HDUiOrientationHelper.smali` | `HDResponsiveUi;->onConfigChanged` |
| 10 | 简介面板手势 helper（ui3+ui8） | `smali_classes9/com/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper.smali` | `isPanelExpandedForSwipe` |
| 11 | 播放页手势入口（ui3+ui11） | `smali_classes9/com/bilibili/ship/theseus/hd/detail/HDUnitedBizDetailsActivity.smali` | `HDIntroSwipeHelper` |
| 11b | 隐私弹窗竖屏边距（ui11） | `res/values-port/dimens.xml` | `bili_user_protocol_dialog_margin_h` |
| 11c | 隐私弹窗布局 dimen（ui11） | `res/layout/bili_app_dialog_user_protocol.xml` | `@dimen/bili_user_protocol_dialog_margin_h` |
| 11d | 我的页侧栏再进默认展开（ui10） | `smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController.smali` | `hdUi10ExpandIfCollapsed` |
| 12 | 直播抽屉手势（ui4） | `smali_classes4/com/bilibili/bililive/room/ui/roomv3/LiveRoomActivityV3.smali` | `HDLiveRecommendSwipeHelper;->onTouch` |
| 13 | 直播状态钩子（ui5） | 同上 | `HDLiveRecommendSwipeHelper;->onHostState` |
| 14 | H5 UA 补 Mobile（ui4） | `smali_classes6/com/bilibili/lib/biliweb/j.smali` | `withMobileUa` |
| 15 | 我的页侧栏手势（ui5） | `smali_classes16/tv/danmaku/bili/MainActivityV2.smali` | `HDMineSidebarSwipeHelper` |
| 16 | 全屏按钮强制横屏（ui6） | `smali_classes23/com/bilibili/app/gemini/player/widget/story/GeminiPlayerFullscreenWidget.smali` | `onPlayerFullscreenClick` |
| 16b | 全屏按钮点击包装（ui12） | `smali_classes23/com/bilibili/app/gemini/player/widget/story/GeminiPlayerFullscreenWidget.smali` | `hdClickImpl` |
| 17 | 退出全屏恢复方向（ui6） | `smali_classes9/nq1/a.smali` | `onScreenStateFullscreen` |
| 17b | 我的页侧栏让位随方向（ui3） | `smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController.smali` | `mineContentPadDp` |
| 17c | 直播首页竖屏 3 列（ui3） | `smali_classes4/com/bilibili/bililive/videoliveplayer/ui/live/home/LiveHomeFragment.smali` | `HDUiOrientationHelper;->isPortrait` |
| 17d | 追番影视竖屏偏移（ui3+ui8） | `smali_classes8/com/bilibili/ogv/operation/modular/base/BangumiBaseModularFragmentV4$f.smali` | `isPortraitApp` |
| 18 | Grid span 钳制（ui7） | `smali/androidx/recyclerview/widget/GridLayoutManager.smali` | `hdclamp_getSpanSize` |
| 19 | 动态页绑定重排（ui9） | `smali_classes5/com/bilibili/bplus/followinglist/home/DynamicHomeTabFragment.smali` | `HDResponsiveUi;->bindDynamic` |
| 20 | 解除横屏锁定（ui3） | `AndroidManifest.xml` | `screenOrientation="fullUser"` |
| 21 | 旋转不重建（ui3） | `AndroidManifest.xml` | `uiMode|orientation|screenSize` |
| 21b | 评论发图图标强制显示（ui13） | `smali_classes23/com/bilibili/app/comment3/input/e.smali` | `hdUi13ForcePicIcon` |
| 21c | 评论图片上传回退（ui15） | `smali_classes23/com/bilibili/app/comm/opus/lightpublish/page/comment/reducer/CommentSubmitReducerKt.smali` | `HDCommentImageUploader` |
| 21d | 带图评论请求身份改写（ui15） | `smali_classes8/com/bilibili/okretro/interceptor/DefaultRequestInterceptor.smali` | `hdUi15PicIdentity` |
| 22 | libbili.so 防退出补丁 | `lib/arm64-v8a/libbili.so` | `od -An -tx1 -j 36256 -N 8` = `00008052c0035fd6` |
| 23 | 备份目录 | `work/orig_ui2_backup`、`work/orig_ui3_backup` | 目录存在 |

## 5. 构建产物校验

```bash
# 验签（v1/v2/v3 应为 true）
~/Library/Android/sdk/build-tools/36.1.0/apksigner verify --verbose out/iBiliPlayer-bilibili-blue-signed.apk | head -n 8
# dex 数量：应含 classes.dex … classes25.dex（classes25.dex 是注入的 Java helper dex，约 57 KB）
unzip -l out/iBiliPlayer-bilibili-blue-signed.apk | grep -E 'classes([0-9]+)?\.dex$' | wc -l
unzip -l out/iBiliPlayer-bilibili-blue-signed.apk | grep classes25.dex
# 包名 / 版本未改
~/Library/Android/sdk/build-tools/36.1.0/aapt2 dump badging out/iBiliPlayer-bilibili-blue-signed.apk | head -n 3
# 应有 tv.danmaku.bilibilihd / versionCode 2001100 / versionName 2.0.1
```

**成功判据：** 33 项 markers 全部 `ok`；`apksigner` 的 v1/v2/v3 均为 `true`；APK 内 25 个 dex 且含 `classes25.dex`（约 57 KB，注入的 Java helper dex）；`aapt2 dump badging` 显示包名 `tv.danmaku.bilibilihd`、versionCode `2001100`、versionName `2.0.1`。**MD5 不作相等判据**（zip 时间戳/签名差异导致每次构建 MD5 不同，实测两次分别为 `8ad8f073…`、`ceaaceec…`，字节数同为 134,756,560）。

**关于重跑：** `reproduce_all.sh` 识别到工作树已完整打过 ui9 补丁时，只复验 markers 并重跑 `build_apk.sh`（适合改了 Java 后重出包）；若工作树被半途中断或单独重跑某个 `apply_ui*.py` 污染，会中止并提示用 `REDECODE=1` 全新解码重跑。


## 6. 真机冒烟（adb，可选）

```bash
adb uninstall tv.danmaku.bilibilihd                      # 自签名与官方不同，必须先卸官方版
adb install out/iBiliPlayer-bilibili-blue-signed.apk
adb shell am start -n tv.danmaku.bilibilihd/tv.danmaku.bili.MainActivityV2
sleep 60; adb shell pidof tv.danmaku.bilibilihd            # 60 秒后进程仍在 = libbili 防退出补丁生效
adb logcat -d -b crash | tail -n 5                        # 应为空
# 收尾还原（若测试时锁过旋转/开过调试日志）
adb shell wm user-rotation free
adb shell settings put global log.tag.ui4dbg INFO
```

真机逐项检查对应 `references/changes.md` 的 12 处改动（竖屏简介评论同屏、竖屏全屏、横屏简介面板、更多直播手势、直播全屏铺满、直播列表 3 列不闪退+对齐、旋转不刷新、动态页+通讯录、我的页侧栏手势、追番影视对齐、胶囊实时模糊、关注客服不闪烁）；也可对照 `references/changes.md` 中 12 处可见改动的预期表现。

## 7. 常见失败

| 现象 | 原因 | 处理 |
|---|---|---|
| 解码报错 / 后续脚本大量 assert | apktool 不是 3.0.3，或不是基准 APK | 换 `apktool_3.0.3.jar`、核对源 MD5 `62d4004381583d5c188b5bd354956132` |
| `[uiN] FAIL … 期望匹配 N 次，实际 M 次` | 解码树被旧补丁污染 / 乱序 / 跳步 | `REDECODE=1 bash scripts/reproduce_all.sh <apk>` 全量重跑 |
| `patch_libbili.py` AssertionError | 已打过补丁或 libbili.so 非基准 | 新解码后只跑一次 |
| `javac`/`d8`/`android.jar` 找不到 | 未找到 `d8`/`zipalign`/`apksigner`/`android.jar` | 设置 `ANDROID_SDK_ROOT`（或 `BUILD_TOOLS_DIR`/`ANDROID_JAR`），并用 `sdkmanager` 安装 build-tools;36.1.0 与 platforms;android-36 |
| `adb install` 报签名冲突 | 官方版仍在 / 旧自签包 | `adb uninstall tv.danmaku.bilibilihd` 再装 |
| Honor 平板安装弹「开启安全模式」 | 系统安全模式防诈拦截 | 依次点「继续」→ 勾选授权 →「继续安装」→ 弹窗里点「取消」；**不要点「安装新版本」**（会跳应用市场装官方包） |
| 接口/登录不可用 | 重签名绕过官方校验 | 说明已知限制，不属于补丁失败 |
| 不同次构建产物 MD5 不同但 33 项 markers 全 ok | zip 时间戳/签名差异使 MD5 每次浮动 | 以 markers + 验签 + dex 数为准，不要判失败 |
| markers 缺 17b/17c/17d | 单独重跑过 `apply_ui2_fixes.py` 或树状态不完整 | `REDECODE=1 bash scripts/reproduce_all.sh <apk>` 全新解码全量重跑 |

## 8. 仓库内参考资料

- `docs/CHANGES.md`（skill 内 `references/changes.md`）：逐轮根因、改动文件与验证要点。
- `scripts/reproduce_all.sh`：一键预检、解码、补丁顺序与 33 项 markers 校验的唯一编排入口。
