---
name: bilibili-hd-reverse
description: |
  Reconstruct the complete BiliBili HD reverse-engineering patch set (package tv.danmaku.bilibilihd, version 2.0.1 / versionCode 2001100, base APK iBiliPlayer-bili.apk) from the original APK to a signed blue APK: pink-to-blue recolor, libbili.so anti-exit patch, frosted-glass capsule bottom navigation, and the v2–v9 UI / gesture / responsive / stability fixes, using the bundled idempotent Python + smali patch scripts, apktool build, zipalign and apksigner. Load this skill whenever the user asks to 复现 or 重建 the 哔哩哔哩 HD 逆向改动, wants to turn the original iBiliPlayer-bili.apk into the blue modified package, asks 哔哩哔哩 HD 逆向怎么复现 or 蓝版 APK 怎么从原版做出来, or wants to re-apply the recolor / capsule / apply_ui* patch pipeline. Do NOT use it for the explainer or screen-recording videos (video_explainer*, video_ops), for theming or patching other apps, or for reading smali without rebuilding the APK.
---

# BiliBili HD 逆向改动复现（v1–v9）

把原版 `iBiliPlayer-bili.apk`（哔哩哔哩 HD 2.0.1）重新做成蓝版交付包：全局粉→蓝改色、`libbili.so` 防退出补丁、底部毛玻璃胶囊悬浮导航、「我的」页远程图标蓝着色、以及 ui2–ui9 共 8 轮 UI / 手势 / 横竖屏适配 / 稳定性修复（12 处可见改动）。除 `patch_libbili.py`（打 `libbili.so`，只可在新解码树上跑一次）外，所有补丁脚本幂等，顺序固定。

## Inputs to collect

- **工作区根目录**：运行补丁的工作区，内含 `tools/`（apktool jar、keystore）与 `work/`。默认取 skill 所在 `<ws>/.minimax/skills/bilibili-hd-reverse/` 的上四层；skill 放在别处时用 `WORKSPACE=<dir>` 指定；仍有歧义再问用户。
- **原版 APK**：`iBiliPlayer-bili.apk`，包名 `tv.danmaku.bilibilihd`，versionName 2.0.1 / versionCode 2001100。基准文件：128,166,430 字节，MD5 `62d4004381583d5c188b5bd354956132`。MD5 对不上时脚本会打印警告；此时先停下来向用户确认拿到的是基准包——补丁脚本对原始内容做精确匹配，非基准包会中途失败，不要硬跑。
  - **用户未提供原版 APK 时**：可用官方源地址下载（仅记录在 skill 内部，不外贴到公开 README）：`https://dl.hdslb.com/mobile/latest/android_hd/iBiliPlayer-bili.apk?t=20261230`。注意该 CDN 会拒绝裸 `curl`/HEAD 请求（返回 403），**必须带浏览器 User-Agent 做 GET**，下载后先核对 MD5：
    ```bash
    curl -fL -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36" -o "$HOME/Downloads/iBiliPlayer-bili.apk" "https://dl.hdslb.com/mobile/latest/android_hd/iBiliPlayer-bili.apk?t=20261230"
    md5 -q "$HOME/Downloads/iBiliPlayer-bili.apk"   # Linux 用 md5sum；须等于 62d4004381583d5c188b5bd354956132
    ```
    2026-12-30 实测该地址完整下载为 128,166,430 字节、MD5 `62d4004381583d5c188b5bd354956132`（与基准完全一致）。`latest` 路径未来若更新，MD5 校验会拦住非基准包。
- **工具链**（不替用户安装）：
  - `tools/apktool_3.0.3.jar`（必须 3.0.3；3.x 才能还原 AndResGuard 混淆资源名）
  - JDK 17（`javac`；`build_apk.sh` 优先 `/opt/homebrew/opt/openjdk@17/bin/javac`，否则用 PATH 里的 `javac`）
  - Android SDK：`build-tools/36.1.0`（`d8`、`zipalign`、`apksigner`）+ `platforms/android-36` 或 `android-35` 的 `android.jar`
  - Python 3 跑标准库脚本；另需一个带 Pillow 的解释器跑 `recolor_png_hue.py`（`reproduce_all.sh` 会自动在 `$PYTHON`、`/usr/bin/python3`、`python3` 中探测；也可手动指定 `PILLOW_PYTHON=/usr/bin/python3`）
  - 磁盘 ≥ 8 GB（解码后 `work/apktool-out` 约 2.5 GB）
- **合规**：仅限个人学习研究，不分发、不商用；源 APK 全程只读；不要改动原始源 APK（全程只读）。

## Procedure

1. **跑一键脚本**（自动把 skill 的 `scripts/` 铺到 `<ws>/scripts/`，再按固定顺序执行）：
   `bash <skill目录>/scripts/reproduce_all.sh /path/to/iBiliPlayer-bili.apk`
   工作区已有脚本时也可 `bash scripts/reproduce_all.sh <apk>`。常用开关：`SKIP_BUILD=1` 只打补丁不打包；`REDECODE=1` 强制删掉 `work/apktool-out` 重新解码；`WORKSPACE=` 指定工作区。
   顺序不能换：`ui4` 依赖 `ui2`/`capsule`/`ui3` 改过的布局与 smali；`ui6`/`ui8` 在 `ui3`/`ui4` 生成的 `HDIntroPanelSwipeHelper.smali` 等文件上继续改；`ui9` 依赖 `ui2–ui8` 之后的 `HDResponsiveUi.java` 与 `DynamicHomeTabFragment.smali`。手工分步命令见 `references/pipeline.md`。
2. **看脚本输出**：每个脚本打印 `PATCHED / APPLIED / already applied / SKIP`；`[4/5]` 步核对 26 个关键 marker（对应输出 27 行 `ok`（其中备份目录那项打印两行）），全部 `ok` 才继续；`build_apk.sh` 末尾应出现 `Verifies`、`Verified using v1/v2/v3 scheme … true`、`MD5 (…) = …`。
3. **独立复核**（不信脚本自述，跑 `references/pipeline.md`「校验」一节的命令）：marker grep 清单、`apksigner verify --verbose`、`unzip -l … | grep classes25.dex`、`aapt2 dump badging`（包名 / 版本号未变）。
4. **真机冒烟**（有 adb 设备时；命令见 `references/pipeline.md`「真机」）：卸载官方版 → 安装 → 冷启动存活 60 秒 → 按 12 处改动逐项检查（见 `references/changes.md`）→ `logcat -d -b crash` 为空。
5. **汇报**：APK 路径、字节数、MD5、验签方案结果、`classes.dex…classes25.dex` 数量、26 个 markers 通过情况。判据是 markers 全 ok + v1/v2/v3 全 `true` + 25 个 dex（含 约 58–60 KB 的 `classes25.dex`）+ 字节数 134,756,560；不同次构建 MD5 实测会变（`8ad8f073…`、`ceaaceec…`，推测因 zip 时间戳/签名随机性，未深究），且全新复现比 v9 归档 `aa6bb2f3…` 多恢复 3 处 ui3 改动（见 `references/pipeline.md` §5），不要把 MD5 不一致当失败。

## Output contract

- `<ws>/work/apktool-out/`：打完 v1–v9 全部补丁的 apktool 工程（可继续迭代）
- `<ws>/out/iBiliPlayer-bilibili-blue-signed.apk`（另有 `-unsigned.apk`、`-aligned.apk`）
- 汇报必须包含：MD5、字节数、`apksigner` 校验的方案、dex 数（到 `classes25.dex`）、26 个 markers 结果；未做真机验证时明确写「未在设备上验证」。
- 每次构建的 zip 时间戳/签名不同，最终 APK 的 MD5 会变化；只要 26 项 markers 全 ok、验签 v1/v2/v3 全 true、dex 数 25，即为成功。不要修改源 APK。
- 用户要**新增改动**时：不改已有脚本；新建 `scripts/apply_uiN_fixes.py`（幂等、带 `MARK` 或重复执行可跳过），追加到顺序末尾再 `bash scripts/build_apk.sh`，并在 `references/changes.md` 末尾补一节。
- 不要修改用户提供的源 APK 或 skill 自带的补丁脚本（除非用户明确要求改）。

## Failure handling

- **解码失败**：检查 `tools/apktool_3.0.3.jar`（不是 2.x）与 JDK 17；磁盘不足先清空间（`work/apktool-out` 约 2.5 GB）。
- **脚本抛 `FAIL … 期望匹配 N 次，实际 M 次` / `找不到待替换片段` / `expected 1 match`**：解码树不是基准版本，或脚本被乱序 / 跳过 / 旧树污染。删 `work/apktool-out`（`REDECODE=1`）按顺序全量重跑；不要手改 smali 凑匹配。
- **`patch_libbili.py` 断言 `orig bytes` 不匹配**：`libbili.so` 已打过补丁或不是基准包。从新解码重来且只跑一次；该补丁是重签包能存活的前提。
- **`javac` / `d8` / `android.jar` 报错**：`build_apk.sh` 会自动探测 `ANDROID_SDK_ROOT`/`ANDROID_HOME`、`build-tools`（36.1.0 优先，否则最新）和 `platforms`（36/35 优先），也可用 `ANDROID_SDK_ROOT`、`BUILD_TOOLS_DIR`、`JAVAC`、`ANDROID_JAR` 环境变量覆盖；先用预检确认路径齐全。
- **重签包装不上**（签名不一致 / `INSTALL_FAILED_UPDATE_INCOMPATIBLE`）：`adb uninstall tv.danmaku.bilibilihd` 后再装；Honor 平板安装器有安全模式弹窗，注意事项见 `references/pipeline.md`。
- **重跑与已打补丁的树**：`apply_ui2_fixes.py` 会重写与 ui3 共享的 3 个 smali，`apply_ui3_fixes.py` 的部分 Manifest 断言在 ui4 之后不支持二次运行，所以**不要在已打完补丁的树上单独乱序重跑 `apply_*.py`**。`reproduce_all.sh` 的行为：若检测到树已完整打过补丁（ui9 标记存在且 libbili 已改），只复验 26 项 markers 后直接重新打包签名（适合改了 Java 后重出包）；若树是半残/乱序状态会中止并提示 `REDECODE=1` 全新解码重跑。`recolor.py` 每次运行会重写本地的 `work/recolor-report.json`，属正常。
- **markers 有缺失**：逐项查对应脚本是否执行、顺序是否对；若缺的是 17b/17c/17d（`mineContentPadDp` / `LiveHomeFragment` 的 `isPortrait` / `$f` 的 `isPortraitApp`），就是因为 ui2 被单独重跑过而没重跑 ui3。不要绕过校验宣称完成。

## Examples

- `bash .minimax/skills/bilibili-hd-reverse/scripts/reproduce_all.sh ~/Downloads/iBiliPlayer-bili.apk` → 26 项检查全 `ok`、`Verified using v1/v2/v3 scheme … true`、dex 数 25；字节数约 134,756,560（MD5 每次构建浮动）。
- 用户只要「胶囊导航那部分」：仍按全序从原版跑（或基于已跑完的 `work/apktool-out` 重跑 `bash scripts/build_apk.sh`）；胶囊与 `ui2–ui9` 共用 `bili_app_fragment_main_hd.xml`、`HDResponsiveUi` 等文件，单独跑某一脚本会破坏后续匹配。

## Windows (win32) platform notes

- 这条流水线是 bash + Python3 + apktool jar + Android SDK CLI，原生 Windows 无 bash/python3：在 WSL2（推荐）或 Git Bash 中运行，把 `python3` 换成 `python`，用 `PYTHON=` / `PILLOW_PYTHON=` 指定解释器；把 `build_apk.sh` 的 SDK 路径换成 Windows 侧对应路径（`d8.bat` 等），或直接在 WSL2 内装 Android SDK。不要把 bash 片段直接翻译成 PowerShell 执行。
