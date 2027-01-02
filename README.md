# BiliBili HD 蓝版补丁集（本地补丁脚本 + MiniMax Code Skill）

> **重要声明（请务必先读）**
> - 本仓库**只包含补丁脚本、我们自己编写的 Java 辅助类和说明文档**。
> - 本仓库**不包含、也不提供下载**任何哔哩哔哩 HD 的 APK、安装包、dex/smali 反编译产物、图片、字体或其它受版权保护的原包资源。
> - 请用户**自行从官方渠道获取原版 APK**，并在**你自己的电脑/设备上**运行脚本完成本地修改与重打包，生成仅供自己使用的 APK。
> - 仅限**个人学习、研究逆向工程与 Android 适配技术交流**，不得用于商业用途，不得分发你本地生成的修改版安装包。原应用及其商标、代码、美术资源的全部权利归原权利人（上海宽娱数码科技有限公司 / bilibili）所有。使用者需自行遵守适用法律、法规及原 App 的用户协议。
> - 本项目为**非官方第三方补丁**，与 bilibili 官方无任何隶属或授权关系。重签名后的客户端无法通过官方签名校验，**登录、会员、付费/版权内容等线上功能不保证可用**。

---

## 1. 改动内容概览

针对哔哩哔哩 HD **2.0.1（versionCode 2001100，包名 `tv.danmaku.bilibilihd`）** 的原版 APK，本补丁集在本地自动完成 2 项基础改动（全局粉 → 蓝改色、`libbili.so` 防退出），并叠加 `ui2`–`ui38` 共 36 个补丁脚本（序号不含 ui23）。可归纳为以下 **12 项体验改动**：

1. **解锁竖屏（不再强制横屏）**：`apply_ui3_fixes.py` 将 `MainActivityV2` / `AuthorSpaceActivity` 在 Manifest 中由强制横屏改为 `fullUser`，去掉 `BaseAppCompatActivity` 与 spy mixin 的 `USER_LANDSCAPE` 请求；新增 `HDUiOrientationHelper`（方向判定、网格列数、侧栏宽度）与 `values-port/dimens.xml` 竖屏尺寸；`apply_ui4_fixes.py` 给 455 个 Activity 补 `configChanges`，旋转时由 `HDResponsiveUi.onConfigChanged` 原地重排、不重建页面。竖屏下首页/直播 3 列、追番/影视 2 列、我的页侧栏收窄，短剧等场景可直接竖屏使用。
2. **竖屏下播放竖屏视频，播放尺寸自定义调节**：`HDPlayerPortraitHelper` 在竖屏把播放器压成顶部区域、下方同屏展示简介与评论；竖屏（9:16）视频非全屏时，`HDVideoHeightDragHelper`（`apply_ui21_fixes.py`，`HDUnitedBizDetailsActivity.dispatchTouchEvent` 钩子）支持在视频底边 ±24dp 单指上下拖动调节播放区高度（最小 280dp、最大屏高 78%，按 vsync 合并写入、点击不误触）；`apply_ui20_fixes.py` 保证进入全屏时播放区四边贴满窗口、退出全屏恢复竖屏或自定义高度。
3. **支持评论区发图片**：`apply_ui13_fixes.py` 强制评论编辑器工具栏显示图片图标（`comment3/input/e.k()` 返回 `IconState.ENABLE`）；`apply_ui15_fixes.py` + `HDCommentImageUploader` 补齐 HD 包缺失的 `com.bilibili.following.e` 图片上传服务（动态代理走 `/x/dynamic/feed/draw/upload_bfs`），并对带 `pictures` 的评论发布请求把 `mobi_app` 改为 `android`、`build` 改为 `8000000`（保留 HD appkey 与签名），解决「只能选图、发不出图片 / 提示不支持发送图片」。
4. **竖屏下评论区双栏布局**：`HDPlayerPortraitHelper.buildSlots` 把简介与评论两页搬到播放器下方左右两列（各 0.5 权重 + 2px 竖向分隔线），两页面 View 原位搬迁不重建；`apply_ui22_fixes.py` 让内容区跟随分隔线与屏幕底部；`apply_ui27_fixes.py` 修正竖屏点 UP 主头像时内嵌主页被双栏盖住的层级问题。
5. **平板播放手势优化（单指滑动，告别双指捏合）**：`HDIntroSwipeHelper`（`HDUnitedBizDetailsActivity.dispatchTouchEvent` 钩子）单指左滑唤出简介、右滑收起；收起/全屏时视频区任意位置左滑即可唤出（不再限右侧 20%）；`apply_ui17_fixes.py` 让横屏下方 1/5 区域手势只用于拖动进度条；`apply_ui11_fixes.py` 恢复非全屏长按 2x 倍速；`apply_ui24_fixes.py` 加旋转过渡期方向守卫；`apply_ui26_fixes.py` 保留 ui11 初版 280ms translationX 抽屉动画；`apply_ui33_fixes.py` 让右滑收起简介卡片（伪全屏）后右下角全屏按钮显示「收起 / 切回半屏」图标，点击该按钮恢复简介卡片而不是进入原生全屏（控制条再次显示时图标仍保持「收起」）。
6. **透明胶囊导航栏**：`apply_capsule_nav.py` 把底部导航改为居中的圆角渐变胶囊（`bili_nav_capsule_bg` + `NavCapsuleBlurView` 实时模糊 + TabHost 透明化 + 列表底部留白）；页面内容里有可见 WebView 时（如「我的关注」「我的客服」）自动跳过模糊重录、回落到半透明底，避免 Chromium 瓦片预算溢出导致页面闪烁（ui29），`patch_tabhost_clear_bg.py` 清掉 TabHost 内部白底，`patch_mine_icon_tint.py` 统一侧栏图标着色；释放底部屏幕空间，横屏可视面积更大。
7. **直播播放手势优化，统一手势逻辑**：`HDLiveRecommendSwipeHelper`（`LiveRoomActivityV3.dispatchTouchEvent` 钩子）统一横竖屏手势——横屏右半屏左滑唤出「更多直播」面板、面板内右滑收起；竖屏默认隐藏、右半屏左滑覆盖式唤出；纵向滑动与点击回放给播放器。抽屉为 280ms Decelerate 动画，收起后播放器真正全屏铺满（`apply_ui8_fixes.py` 经 Chronos 下发播放区尺寸）。
8. **「我的」页左侧栏支持展开 / 收起**：`apply_ui2_fixes.py` 把侧栏重写为左缘浮动卡片 + 收起/展开按钮，`HdMineSidebarController` 做 220ms translationX 动画；`HDMineSidebarSwipeHelper`（`apply_ui5_fixes.py`）支持左缘右滑展开、侧栏左滑收起（带系统返回手势避让）；`apply_ui10_fixes.py` 切出再进入「我的」页默认恢复展开；`HDResponsiveUi` 在旋转后按方向重算收起态位移与内容留白；`apply_ui31_fixes.py` 让收起按钮贴回卡片右缘、竖屏内容让位 280→244dp（去掉按钮单独占据的深色竖列）；`apply_ui32_fixes.py` 展开时按当前方向实时计算内容让位（修复横竖屏旋转后复用旧让位导致的竖屏空列 / 横屏内容被侧栏遮挡）。
9. **全局页面边距统一**：`apply_ui2_fixes.py` 统一首页/热门/直播/追番/影视等 Tab 页面 16dp/24dp 视觉边距与底部导航高度（52→80dp）；`apply_ui3_fixes.py` 让卡片宽度按方向列数（横屏 4/6 列、竖屏 2/3 列）计算；`apply_ui8_fixes.py` 修直播卡片行内对齐；`apply_ui9_fixes.py` 用 `HDResponsiveUi.bindDynamic` 让动态页边距随真实宽高重算，消除跨页面观感撕裂；`apply_ui32_fixes.py` 把热门卡片封面 193×122dp 缩小 25% 至 145×92dp，给右侧标题 / UP / 播放量留出空间。
10. **修复解锁竖屏带来的一系列样式 / 交互问题**：`apply_ui4`–`apply_ui27` 逐轮处理，如旋转不重建、竖屏点全屏真正转横屏并可退出回两列（`ui6`/`ui7`）、竖屏转横屏简介面板不再卡半屏（`ui6`）、3 列网格 span 越界闪退（`ui7`）、竖屏直播抽屉与全屏铺满（`ui5`/`ui8`）、动态页被压成 310px 窄列（`ui9`）、侧栏展开让位随方向实时重算（`ui32`）、关注/客服页闪烁与 WebView UA 补 `Mobile`（`ui4`，`ui29` 修复胶囊模糊重录造成的闪烁回归）、深色模式默认跟随系统与开屏夜间深色背景（`ui30`）、隐私协议弹窗竖屏过窄（`ui11`）、陀螺仪方向与过渡状态同步（`ui24`）、竖屏内嵌 UP 主主页与简介/评论重叠（`ui27`）、右滑收起伪全屏后右下角全屏按钮图标与点击逻辑跟全屏态一致（`ui33`）、横屏半屏与抽屉收起伪全屏底部控制条增加原生清晰度切换入口（`ui36`）、搜索结果页补回原生「专栏」页签（`ui37`）。
11. **支持多账号切换**：`apply_ui28_fixes.py` + `HDAccountSwitchHelper` 在「我的」页菜单插入「切换账号 ›」行；弹窗列出已登录账号（昵称 + UID，当前账号标「当前」、其它账号为蓝色「切换」按钮），点击调用包内 `com.bilibili.lib.accounts.c.switchAccount(...)` 走 `/x/passport-login/account/switch` 切换，成功后侧栏与内容自动刷新；底部「＋ 登录其他账号」走原生登录路由，并解除 `LoginActivityV2` 已登录时的自动拦截，登录新账号后旧账号仍保留、可随时切回；`apply_ui29_fixes.py` 把设置页底部原「退出登录」改为「切换登录」入口（打开同一账号切换弹窗，弹窗底部新增「退出当前账号」保留退出能力），并给设置列表加底部留白避免被悬浮胶囊遮挡。
12. **竖屏模式（上下滑刷视频）**：`apply_ui38_fixes.py` + `HDStoryModeHelper` / `HDStoryEntryView` 在竖屏普通视频详情页的半屏播放器控制条中（「倍速」与全屏按钮之间）加入与手机端同款的「竖屏」图标（半透明胶囊 + 竖向四角取景框），点击进入竖屏模式：视频铺满竖屏、隐藏简介/评论两栏与顶栏，叠加返回箭头、「竖屏模式」标签、底部标题+UP 主+播放量信息与上滑提示；上滑通过公开 `related` 接口取推荐队列并用 `bilibili://video/<bvid>` 压栈切换下一个视频，下滑返回上一个，返回键退出会话恢复两栏详情；期间原生屏幕状态切全屏重算视口、方向锁定竖屏（不受陀螺仪/自动旋转影响，无法横屏），退出时恢复原方向与布局。

**基础改动**：
- **全局粉 → 蓝改色**：XML 颜色字面量、MagicaSakura 主题映射表（`o81/c.smali`、`iw2/a.smali`）、Compose 主题常量表、品牌启动图标/Logo 位图；排除 Material 错误红 `#B00020/#CF6679`。
- **`libbili.so` 防退出补丁**：绕过 App 对重签名客户端的延迟退出检测。

详细的逐轮根因与改动清单见 [`docs/CHANGES.md`](docs/CHANGES.md)。

## 2. 仓库目录结构

```
├── scripts/                        # 一键复现入口与全部补丁脚本（可直接在任意电脑上运行）
│   ├── reproduce_all.sh            # ★ 一键：预检环境 → 解码 → 改色/补丁 → 65 项标记校验 → 打包签名
│   ├── fetch_apktool.sh            # 从 apktool 官方 GitHub Release 下载 apktool_3.0.3.jar
│   ├── build_apk.sh                # 回编译 + javac/d8 编译 Java helper 并注入 classes25.dex + zipalign + apksigner
│   ├── verify_apk.sh               # 只读验收：签名、25 个 dex、包名/版本号
│   ├── java/                       # 本项目原创的 Java 辅助类源码（含 HDCommentImageUploader 等）
│   ├── install_device.py          # ★ 一键装机：自动确认荣耀/华为「安装保护」弹窗，adb install 无需手工点
│   └── apply_*.py / recolor*.py / patch_*.py / fix_const16.py
├── docs/CHANGES.md                 # v1–v9 及 ui10–ui33 逐轮改动详解、已知边界
└── .minimax/skills/bilibili-hd-reverse/   # 可直接拷进任意工作区的 MiniMax Code Skill
    ├── SKILL.md
    ├── references/                 # pipeline.md（分步命令/排障）+ changes.md（改动说明）
    └── scripts/                    # 与根目录 scripts/ 同步的补丁脚本副本（不含 keystore）
```

## 3. 环境准备（在你自己的电脑上）

支持 **macOS、Linux（Ubuntu/Debian 等）、Windows（推荐在 WSL2 Ubuntu 中运行）**。所有补丁、编译、打包都在你本机完成。

### 必需组件

| 组件 | 要求 | 检查 / 安装命令 |
|---|---|---|
| JDK | **JDK 17**（需要 `java`、`javac`、`keytool`） | macOS: `brew install openjdk@17`；Ubuntu/WSL: `sudo apt install openjdk-17-jdk` |
| Android SDK | `build-tools`（推荐 `36.1.0`）+ `platforms;android-36`（或 `35`） | 用 [Android commandline tools](https://developer.android.com/studio#command-tools) 安装后运行：<br>`sdkmanager "build-tools;36.1.0" "platforms;android-36"` |
| 环境变量 | 让脚本能找到 SDK | macOS 默认 `~/Library/Android/sdk`、Linux 默认 `~/Android/Sdk` 会自动探测；其它路径请 `export ANDROID_SDK_ROOT=/path/to/sdk` |
| Python | **Python 3**（仅标准库）+ 一个**带 Pillow** 的 Python 解释器（仅改 PNG 用） | `python3 -m pip install Pillow`（或 Ubuntu: `sudo apt install python3-pil`）；脚本会自动探测带 Pillow 的 python |
| apktool | **3.0.3**（必须 3.x，用于还原混淆资源名） | 不用手动装：一键脚本发现 `tools/apktool_3.0.3.jar` 缺失时会调用 `scripts/fetch_apktool.sh` 自动从官方 Release 下载 |
| 其它 CLI | `bash`、`unzip`、`zip`、`od` | macOS / Linux 默认自带 |
| 磁盘空间 | **≥ 8 GB 空闲**（解码目录约 2.5 GB + 多份中间包） | 建议放在 SSD 上，速度更快 |

> **Windows 用户**：不要直接用 PowerShell/CMD 跑 `.sh`。请安装 WSL2 + Ubuntu，在 WSL2 里安装上述 `openjdk-17-jdk`、`python3`、`python3-pil`、Android SDK Linux 版（`sdkmanager` 装 Linux build-tools），然后按下面 Linux 命令执行。如果你只有 Windows 原生环境且熟悉 bash，也可在 Git Bash 中尝试并指定 `ANDROID_SDK_ROOT`。

## 4. 获取原版 APK（由用户自行准备）

请通过官方渠道获取哔哩哔哩 HD **2.0.1（versionCode 2001100）** 的 Android 安装包（arm64-v8a），保存在你本机任意位置，例如 `~/Downloads/iBiliPlayer-bili.apk`。

基准文件的指纹（用于确认补丁脚本能精确匹配）：

- 文件大小：`128166430` 字节
- MD5：`62d4004381583d5c188b5bd354956132`

如果你的 APK 哈希不同（例如渠道包或系统商店重打包），脚本会先给出警告；补丁脚本内部采用精确字符串匹配，不匹配会直接报错中止，**不会静默生成坏包**。请换用匹配的基准版本。

## 5. 在你自己的设备上一键打包

```bash
git clone https://github.com/lhh-208/bilibili-hd-blue-patches.git
cd bilibili-hd-blue-patches

# 如果本机没下载过 apktool，可先执行（一键脚本也会自动帮你执行）：
bash scripts/fetch_apktool.sh

# 一键复现：传入你本地原版 APK 的路径
bash scripts/reproduce_all.sh /path/to/iBiliPlayer-bili.apk
```

脚本会自动完成以下步骤：

1. **环境预检**：JDK 17、SDK build-tools（`d8`/`zipalign`/`apksigner`）、`android.jar`、apktool 3.0.3、Pillow 解释器、本地签名 keystore（缺失时用 `keytool` 在你本机自动生成 `tools/mod.keystore`，不会从仓库下载任何私钥）。
2. **解码**：`apktool d` 到 `work/apktool-out`（已解码过会复用；想完全重来可加 `REDECODE=1`）。
3. **按固定顺序打补丁**：全局改色 → MagicaSakura 表 → `const/16` 修正 → 品牌 PNG → `libbili.so`（已打过自动跳过）→ `ui2` → 胶囊导航 → TabHost 白底/侧栏图标着色 → `ui3 … ui38`。
4. **60 项关键标记校验**：全部 `ok` 才会进入打包。
5. **回编译与签名**：`build_apk.sh` 自动把 `scripts/java/` 编译成 dex 追加为 `classes25.dex`，`zipalign` 对齐后用你本机的 `tools/mod.keystore` 签名。

产物在你本机的：

```text
out/iBiliPlayer-bilibili-blue-signed.apk
```

### 常用环境变量

| 变量 | 作用 |
|---|---|
| `ANDROID_SDK_ROOT` | 指定 Android SDK 根目录（非默认路径时必设） |
| `JAVA_HOME` / `JAVAC` | 指定 JDK 路径（推荐 JDK 17） |
| `WORKSPACE=<dir>` | 让补丁输出到另一个工作区目录（默认仓库根目录） |
| `REDECODE=1` | 强制删除旧解码树重新解码（打补丁报错时首选） |
| `SKIP_BUILD=1` | 只打补丁 + 校验标记，不打包 |
| `PILLOW_PYTHON` / `PYTHON` | 指定带 Pillow 的解释器 / 标准 Python3 |

### 验收产物

```bash
bash scripts/verify_apk.sh
```

通过标准：
- `apksigner` 的 **v1 / v2 / v3** 均为 `true`；
- dex 总数为 **25**，包含 `classes25.dex`（约 57 KB 的 Java helper dex）；
- `aapt2` 显示包名 `tv.danmaku.bilibilihd`、`versionCode=2001100`、`versionName=2.0.1`；
- 注意：**每次打包的 MD5 都会变**（zip 时间戳/签名差异），不要拿 MD5 和别人的包比相等。

## 6. 安装到平板测试

重签名后的包与官方包签名不同，必须先卸载官方版：

```bash
adb uninstall tv.danmaku.bilibilihd
adb install out/iBiliPlayer-bilibili-blue-signed.apk
adb shell am start -n tv.danmaku.bilibilihd/tv.danmaku.bili.MainActivityV2

# 观察 60 秒：进程仍在 = libbili.so 防退出补丁生效
sleep 60; adb shell pidof tv.danmaku.bilibilihd
adb logcat -d -b crash | tail -n 5
```

> **荣耀 / 华为平板注意**：安装器可能弹「来历不明的应用 / 安全模式」提示，等待安全扫描结束后按提示点「继续」→ 勾选授权 →「继续安装」，最后若再弹应用市场推荐框请点「取消」，**不要点「安装新版本」**（否则会跳应用市场装回官方版）。

后续如果你只改了 Java 辅助类并重新运行 `reproduce_all.sh`（`tools/mod.keystore` 保持不变，脚本检测到树已打满补丁会跳过重打补丁直接重打包），签名保持一致，可以直接 `adb install -r out/iBiliPlayer-bilibili-blue-signed.apk` 覆盖安装保留数据。

## 7. 作为 MiniMax Code Skill 使用

仓库已内置完整的 skill：`.minimax/skills/bilibili-hd-reverse/`。

两种用法任选：

1. **直接克隆本仓库到本地工作区**：在该目录里启动 MiniMax Code 会话，agent 会自动发现项目级 skill `bilibili-hd-reverse`（自带 `SKILL.md`、`references/` 与 `scripts/`）。
2. **拷进已有逆向工程工作区**：
   ```bash
   mkdir -p /path/to/your-ws/.minimax/skills
   cp -R .minimax/skills/bilibili-hd-reverse /path/to/your-ws/.minimax/skills/
   ```
   之后对 agent 说「复现 BiliBili HD 蓝版」或「蓝版 APK 怎么从原版做出来」，或直接运行：
   ```bash
   bash /path/to/your-ws/.minimax/skills/bilibili-hd-reverse/scripts/reproduce_all.sh /path/to/iBiliPlayer-bili.apk
   ```

## 8. 常见问题与已知边界

- **脚本报 `FAIL … 期望匹配 N 次` / `找不到待替换片段`**：几乎都是 APK 版本不对、乱序执行或旧解码树残留。使用 `REDECODE=1 bash scripts/reproduce_all.sh <你的原版APK>` 全量重跑，不要手动改 smali 凑匹配。
- **不要单独在已打完补丁的树上重跑某个 `apply_ui*.py`**：`ui2` 会覆盖部分 `ui3` 改过的共享 smali，且 `ui3` 的部分 Manifest 断言在 `ui4` 之后不支持二次运行。改代码或重出包请重跑 `bash scripts/reproduce_all.sh <APK>`（检测到已完整打补丁时只复验标记并重打包）；补丁顺序搞乱或半途中断时用 `REDECODE=1 bash scripts/reproduce_all.sh <APK>` 从零重来。
- **在线下发的粉色图片/封面/广告不会变蓝**：只改本地资源；744 个含粉色板的 PNG 里只改了品牌相关的少量位图（避免把插画人物肤色刷蓝）。
- **重签名后线上功能受限**：属于官方签名校验机制限制，非补丁 bug。
- 更多细节与排障表见 [`docs/CHANGES.md`](docs/CHANGES.md) 和 `.minimax/skills/bilibili-hd-reverse/references/pipeline.md`。

## 9. License

本仓库原创的脚本与文档以 [MIT License](LICENSE) 发布（详见文件末尾的非许可范围说明）。哔哩哔哩的名称与图标商标归原权利人所有，此处仅作兼容性说明（nominative use）。

全部补丁（基础改色、防退出、胶囊导航与 `ui2`–`ui38`）均已接入 `reproduce_all.sh` 按序自动执行；逐轮根因与验证记录见 [`docs/CHANGES.md`](docs/CHANGES.md)。
