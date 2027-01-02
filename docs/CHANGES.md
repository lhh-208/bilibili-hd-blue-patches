# 改动全集（v1–v9 及后续修复 ui10/ui11）

各轮改动内容与脚本对照（最后一列为原始内部归档章节编号，本仓库未附带归档文件；产物每次构建 MD5 都会变化）：

| 轮次 | 内部构建 MD5（仅历史参考） | 内容 | 脚本 / 主要文件 | 原归档记录 |
|---|---|---|---|---|
| v1（+胶囊/UI 迭代） | 见下 | 粉→蓝全局改色、libbili 防退出、胶囊悬浮导航、ui2（问题 1/2/4/6 + 历史 Tab）、ui3（问题 3/5） | `recolor*.py`、`patch_libbili.py`、`apply_capsule_nav.py`、`patch_tabhost_clear_bg.py`、`patch_mine_icon_tint.py`、`apply_ui2_fixes.py`、`apply_ui3_fixes.py`、`scripts/java/*.java` | §2–§3、§8–§10 |
| v2 | `4e7abe3d9f5901e67b5f84fef6ac03aa` | 播放页竖屏简介+评论同屏、关注/客服闪烁三因修复、动态页竖屏留白/滚动条、旋转不刷新、解除强制横屏（后续被 ui3 承接）、直播横屏「更多直播」手势 | `apply_ui4_fixes.py` + `HDPlayerPortraitHelper.java`、`HDResponsiveUi.java`、`HDLiveRecommendSwipeHelper.java`、`NavCapsuleBlurView.java`、`HDPanelAnimator.java` | §11 |
| v3 | `c9e5c3e2b3370c94e88544f73bd45f32` | 直播抽屉动画+全屏铺满、竖屏直播隐藏/覆盖唤出、播放页竖屏两列、我的页侧栏手势、胶囊实时高斯模糊 | `apply_ui5_fixes.py` + `HDLiveRecommendSwipeHelper.java`、`HDMineSidebarSwipeHelper.java`、`NavCapsuleBlurView.java` | §12 |
| v4 | `648beee32b17fdc5547910c2c1318fe2` | 竖屏点全屏真正进横屏全屏、退出回竖屏两列 | `apply_ui6_fixes.py` + `HDPlayerPortraitHelper.java` | §13 |
| v5 | `b9c5cd045eee5fc3f16dd66cafc4e031` | 直播列表/首页 3 列网格闪退（span 越界） | `apply_ui7_fixes.py` | §14 |
| v6 | `f02712d74358314c771590593180a91f` | 竖屏转回横屏时简介面板卡半屏 | `HDPlayerPortraitHelper.java`（仅 Java） | §15 |
| v7 | `00c739252442eb24110d76c13473a160` | 直播首页卡片行内错位、直播全屏画面真正铺满、竖屏点全屏后滑出简介卡片 | `apply_ui8_fixes.py` + `HDPlayerPortraitHelper.java`、`HDLiveRecommendSwipeHelper.java` | §16 |
| v8 | `d1548f1b2b97023822fed2670e581317` | 追番/影视竖屏卡片宽度按竖屏列数（2/3 列）计算，左右对齐 | `apply_ui3_fixes.py`（重跑 `issue5_card_widths()`，仅 smali） | §17 |
| v9 | `aa6bb2f3b18d8e44e32e6fabeefda057` | 动态页被压成 310px 窄列（横屏比例残留） | `apply_ui9_fixes.py` + `HDResponsiveUi.java` | §18 |

## v1 基线（改色、防退出、胶囊、ui2、ui3）

### 粉 → 蓝改色（`recolor.py` 等）
- 规则见 `recolor.py` 文件头：HSL 下仅旋转色相到 198°（B站蓝同族），保持 S/L/A；命中粉色区间或资源名含 `pink/Pi<n>`，显式排除 Material 错误红 `b00020/cf6679`。
- 覆盖：`res/**/*.xml` 颜色字面量（编译后资源表实际变化 color 444 / string 23 / style 4）、MagicaSakura 主题表（`iw2/a.smali`、`o81/c.smali`，用 `recolor_theme_map.py` + `fix_const16.py`）、Compose 主题（`BiliColorsSourceKt$dayColorsMap$2/$nightColorsMap$2` 等 5 文件）、品牌 PNG（`recolor_png_hue.py` 28 张真彩 + `recolor_png.py` 索引色 `bili_nologin_avatar.png`）。
- `patch_libbili.py`：`lib/arm64-v8a/libbili.so` 偏移 `0x8da0` 原字节 `ff8300d1fd7b01a9` → `52800000d65f03c0`，让检测重签名的函数恒返回 0（否则首页 5–14 秒后延迟退出）。

### 胶囊悬浮导航 + 「我的」页图标（§8）
- `apply_capsule_nav.py`：`bili_app_fragment_main_hd.xml` 内容 marginBottom 46dp→0、`bottom_fl` 透明 wrap_content 居中 marginBottom 12dp、TabHost 300×52dp + `@drawable/bili_nav_capsule_bg` + clipToOutline + elevation、隐藏 1px 分割线；插入 `NavCapsuleBlurView`（`@+id/bili_nav_blur`，实时模糊 `@id/content`）；`bili_app_layout_tab_host.xml` 隐藏 tab_background/divider、container minHeight 52dp；列表底部 paddingBottom 80dp + clipToPadding=false；写 `res/drawable/bili_nav_capsule_bg.xml` 与日/夜三色（`#A6FFFFFF/#73FFFFFF/#24000000`，夜 `#B3262830/#80191B21/#33FFFFFF`）。
- `patch_tabhost_clear_bg.py`：`TabHost.M()` 里仅当 `TabHost.getBackground()!=null`（HD 胶囊布局）时把内部 `container` 的 `Wh0` 白底清成透明，否则白底会盖住胶囊；手机布局保持原样。标记 `bili-capsule-clear-unit-bg`。
- `patch_mine_icon_tint.py`：`yu2/b.u1(MenuGroup$Item)` 对远程下发的侧栏图标加 `ColorFilter(0xFF66D1FF, SRC_IN)`；本地 `icon==null` 条目跳过。标记 `bili-mine-icon-blue-tint`。

### ui2（`apply_ui2_fixes.py`，问题 1/2/4/6 + 历史 Tab）
- 问题1 顶部导航：pager 下加 8dp 渐变阴影 View、`bili_tab_bottom_shadow` + `bili_tab_shadow_start`；styles/layout 的 `pstsTabBackground` 改 `@null`；14 个 `*TabStrip*` 点击处理器平滑滚动阈值 `0x3 → 0x64`（点击都走 smooth）。
- 问题2「我的」页侧栏：重写 `bili_app_fragment_hd_mine.xml` 为左缘浮动卡片（300dp、圆角、elevation）+ 收起/展开按钮；新增 `HdMineSidebarController.smali`（translationX 220ms 收起/展开）与 `HdMineFragment.onViewCreated` 装配；新增 drawable/colors。
- 问题4 五个 tab 页内边距：`homepage_bottom_navigation_garb_height` 52→80dp；热门/直播/追番/影视/首页各 smali 边距统一到 16dp/24dp 视觉边距（`issue4_extra()` 后续返工）。
- 问题6 热门页三个入口 → 右侧竖排窄栏（`IndexHotFragment.Kq()`、`HotPageEntranceHelper.i()/h()`、`HotRankCard$HotRankCardHolder`、`bili_app_promo_hot_layout.xml`、`bili_pegasus_list_item_hot_rank.xml`、`bili_hot_entrance_col_width=76dp`），并修 NPE。
- `issue9_history_tab()`：`DisableScrollViewPager.setSmoothScroll(Z)` 恒写 true，历史记录 Tab 切换有平滑滑动。

### ui3（`apply_ui3_fixes.py`，问题 3/5）
- 问题3 播放页简介面板手势：新增 `smali_classes9/.../HDIntroPanelSwipeHelper.smali`（`onTouch/setCollapsed`；`resolveLayoutDirection` 重新解析 ConstraintLayout 私有约束字段，这是关键坑）+ `HDUnitedBizDetailsActivity.dispatchTouchEvent` 拦截。
- 问题5 解除强制横屏 + 竖屏自适应：Manifest `MainActivityV2`/`AuthorSpaceActivity` → `fullUser`，`MainActivityV2` 加 `configChanges=uiMode|orientation|screenSize|screenLayout|smallestScreenSize`；`BaseAppCompatActivity.onCreate` 与 spy mixin 对这两个 Activity 豁免 `setRequestedOrientation(0xb)`；新增 `smali_classes16/.../HDUiOrientationHelper.smali`（`isPortrait/pegasusSpanCount/mineContentPadDp`）与 `res/values-port/dimens.xml`（`bili_home_search_width=120dp`、`bili_mine_sidebar_width=220dp`）；推荐/直播/追番影视网格列数按方向（首页 3/4、直播 3/4、追番影视 6/12 span、热门仍 2）；我的页侧栏宽度与内容让位（竖屏 244dp）。
- `issue5_card_widths()`：`rf1/c.a1(Z)V` 与 `HomeCardViewModel.V0` 的卡片宽度改用 `cardCols4/6`、`cardGaps4/6`（v8 重新应用）。

## v2（ui4，`apply_ui4_fixes.py` + 新增 Java）

1. **竖屏播放页简介+评论同屏**：`HDPlayerPortraitHelper.java` 把 `coordinator_layout` 压成 16:9 顶部、`content_container` 余高，内部插上下两槽（v3 改左右两列），两页面 View 原位搬迁不重建；隐藏 `tabs/shadow/bottom/underplayer_container`（广告条）；反射 `setUserVisibleHint(true)` 触发评论加载；150ms 节流 `OnGlobalLayoutListener` 守 LP；播放器方向请求统一改写 `FULL_USER`，竖屏下 `HDPanelAnimator` 跳过、`HDIntroPanelSwipeHelper` 不拦截。
2. **关注/客服闪烁**：`HdThemeObserverWebFragment` 单次加载（关自动首载、`onResume` 用字段 `f` 只加载一次、根视图不透明背景、删过渡动画 `setTransition(0x1001)`）；`NavCapsuleBlurView` 去掉预绘制每帧 invalidate 的 60fps 自绘（改按内容变化重录，v3 又重写为按需 + ticker 的 RenderEffect 实时模糊）；`HDResponsiveUi.withMobileUa` 给 WebView UA 补 `Mobile`。
3. **动态页竖屏**：左 UP 栏 150dp、左右 24dp、无偏移（`HDResponsiveUi.dynamicPad/Side/LeftGap`）；`dy_list` 滚动条 none。
4. **旋转不刷新**：Manifest 455 个 `<activity>` 补 `configChanges`；`HDUiOrientationHelper.onConfigChanged` 不再 recreate，改 `HDResponsiveUi.onConfigChanged` 原地重排。
5. **解除强制横屏**：删 `BaseAppCompatActivity` 与 spy mixin 的两处 `USER_LANDSCAPE`；13 个 `nosensor` Web 容器改 `behind`。
6. **直播横屏左右滑「更多直播」**：`HDLiveRecommendSwipeHelper.java` + `LiveRoomActivityV3.dispatchTouchEvent`；右半屏（x≥55%）左滑唤出、面板内右滑收起，纵向/点击事件回放给播放器；调试日志受 `log.tag.ui4dbg` 控制默认静默。

已知折中：个别 Activity 未自行实现 `onConfigurationChanged` 重排时旋转会保留旧朝向布局。

## v3（ui5，`apply_ui5_fixes.py` + Java 更新）

1. **横屏直播抽屉动画 + 收起全屏**（`HDLiveRecommendSwipeHelper.java` 重写）：280ms Decelerate 抽屉，仅改 `recommendContainer`/标题的 translationX；收起时容器 MATCH_PARENT 并强制 `player_view_container`/`player_biz_container`/`fl_play_controller` 全宽，对播放器内 `SurfaceView` 做居中裁切（scale≈1.538、ty≈-378，v7 改为向 Chronos JS 下发尺寸）；展开恢复 1664×1532。
2. **竖屏直播默认隐藏**：默认 `GONE`，隐藏态右半屏左滑覆盖式唤出（不改正片尺寸），面板内右滑收起，280ms 动画。
3. **播放页竖屏左右两列**：`HDPlayerPortraitHelper.buildSlots` 改 `LinearLayout.HORIZONTAL`，简介/评论各 `0.5` 权重 + 2px 竖向分隔线。
4. **「我的」页侧栏手势**：`HDMineSidebarSwipeHelper.java` + `MainActivityV2.dispatchTouchEvent` 拦截；收起态热区、展开态右边界、`performClick()` 复用原生动画、`setSystemGestureExclusionRects` 避让系统返回。
5. **胶囊高斯模糊**（`NavCapsuleBlurView.java` 重写）：每次 `onDraw` 重录 `@id/content`（RECORD_SCALE=0.35）+ `RenderEffect.createBlurEffect(20dp×density×0.35, CLAMP)` 裁 26dp 圆角；`OnGlobalLayout/OnScrollChanged` 失效 + 300ms ticker。代价：空闲约 3fps 重绘。

## v4（ui6，`apply_ui6_fixes.py` + `HDPlayerPortraitHelper.java`）

- 根因：v2 把全屏按钮的 landscape 请求也映射成 `FULL_USER`，且设备门控导致 `requestOrientation` 未被调用，横屏视频在竖屏页点全屏不旋转。
- 修复：`onPlayerFullscreenClick(View)` 读控件 `DisplayOrientation`——横屏视频且当前竖屏时锁 `SCREEN_ORIENTATION_LANDSCAPE`；`onScreenStateFullscreen(boolean)` 在退出全屏时先切回竖屏、450ms 后恢复 `FULL_USER`；`requestOrientation` 在强制横屏期间映射 `LANDSCAPE`、退出过渡映射 `PORTRAIT`。smali 注入点：`nq1/a.v(d$a)` 前调 `onScreenStateFullscreen`、`GeminiPlayerFullscreenWidget.onClick` 内调 `onPlayerFullscreenClick`；`HDResponsiveUi.applyNow` 改用 Activity 自身 Configuration 判竖屏。竖屏视频仍走原生竖屏全屏。

## v5（ui7，`apply_ui7_fixes.py`）

- 根因：竖屏把 `GridLayoutManager/SafeGridLayoutManager` span 从 4 改 3，但条目请求仍是 4（`Ref$IntRef.element` 未同步）→ `layoutChunk` 抛 `IllegalArgumentException: Item at position N requires 4 spans but GridLayoutManager has only 3 spans`（直播页/首页 3 列滚动闪退）。
- 修复：`GridLayoutManager.getSpanSize(...)` 三条返回路径把 span 钳到 `mSpanCount`（标记 `hdclamp_getSpanSize`）；超宽条目按整行渲染（竖屏 3/3、横屏 4/4）。

## v6（Java 仅，`HDPlayerPortraitHelper.java`）

- 根因：横屏先收起面板（或动画中途）再进竖屏，`sCoordSnap` 记录了收起态 LP，退出竖屏恢复后 coordinator 保持全宽、`content_container` 卡在右缘只露半张。
- 修复：新增 `applyExpandedLandscapeLp()`（规范化展开态 LP）与 `abortPanelAnim()`；`enter()` 拍快照前、`exit()` 恢复后都先中止动画并规范化为展开态。行为约定：竖屏转回横屏统一恢复「面板展开贴右」。

## v7（ui8，`apply_ui8_fixes.py` + Java 更新）

1. **直播首页卡片对齐**：`LiveHomeFragment$b` `:cond_10` 分支 top 偏移 `a`(1dp) → `d`(8dp)，修 3 列下每行第一列被误判组内末项的 15px 错位。
2. **直播全屏真正铺满**（`HDLiveRecommendSwipeHelper.java`）：根因是 Chronos JS 仍按 1664×1532 绘制；新增 `syncChronosVideoArea/publishChronosVideoSize` 经 `LiveRoomPlayerChronosView.getChronosController()` → `h40.e.d()` → `h40.d.m(PlayerSizeInfo)` 下发 2560×1600（展开时下发 1664×1532，竖屏恢复 1664×1532），去掉旧 surface scale 叠乘。
3. **竖屏点全屏后滑出简介卡片**：`HDIntroPanelSwipeHelper` 的 `expanded` 改由 `HDPlayerPortraitHelper.isPanelExpandedForSwipe(Activity)` 判定（内容在屏内才算展开），收起委托改 `HDPlayerPortraitHelper.onPanelSwipe(Activity,boolean)`；全屏态左滑经 `onBackPressed()` 正常退出全屏并保留横屏，600ms 兜底 `HDPanelAnimator.setCollapsed(false)`。

## v8（`apply_ui3_fixes.py` 的 `issue5_card_widths()`）

- 根因：追番/影视（`BangumiBaseModularFragmentV4`）竖屏 span 已改 6，但 `rf1/c.a1(Z)V` 与 `HomeCardViewModel.V0` 仍按横屏 4/6 列算宽 → 卡片窄、右侧留白。
- 修复：重新应用 `issue5_card_widths()`（幂等）——宽度改用 `cardCols4/6`、`cardGaps4/6`；竖屏 2 列（gap1）/3 列（gap2），横屏维持 4/6 列原公式。仅 smali，无 Java 改动。

## v9（ui9，`apply_ui9_fixes.py` + `HDResponsiveUi.java`）

- 根因：`DynamicHomeTabFragment.bp(...)` 只在建视图时算一次比例，且 `HDResponsiveUi.dynamicPad/Side/LeftGap` 用 `Resources.getSystem()`（可能滞后）与旧 metrics → 横屏冷启动/后台恢复后创建时永久写入 435/419/855 横屏值，竖屏被压成约 310px。
- 修复：方向与宽高改从传入 `Context`/视图真实尺寸判定；新增 `HDResponsiveUi.bindDynamic(View,Context)` 注册 `OnLayoutChangeListener`，每次布局后按真实宽高重算 `dy_list` padding、`up_list` 宽度/左边距、`right_line` marginEnd（值相同不触发重排）；`applyDynamic` 优先用 `dy_list` 实际宽高。`apply_ui9_fixes.py` 在 `bp` 开头注入 `invoke-static {p1, p2}, Ltv/danmaku/bilibilihd/ui/HDResponsiveUi;->bindDynamic(Landroid/view/View;Landroid/content/Context;)V`（标记 `HDResponsiveUi;->bindDynamic`）。

## 12 处可见改动 ↔ 轮次 / 验证截图

| # | 改动 | 引入 | 验证要点 |
|---|---|---|---|
| 01 | 竖屏简介评论同屏/左右两列 | v2/v3 | 未随仓库附截图，按页面预期表现核对 |
| 02 | 竖屏点全屏真转横屏、退出回两列、全屏左滑出简介 | v4/v7 | 未随仓库附截图，按页面预期表现核对 |
| 03 | 横屏简介面板完整贴右（转回横屏不再卡半屏） | v6 | 未随仓库附截图，按页面预期表现核对 |
| 04 | 直播横屏左右滑「更多直播」+ 竖屏左滑唤出 | v2/v3 | 未随仓库附截图，按页面预期表现核对 |
| 05 | 直播收起面板后全屏铺满 | v3/v7 | 未随仓库附截图，按页面预期表现核对 |
| 06 | 直播列表 3 列不闪退 + 卡片对齐 | v5/v7 | 未随仓库附截图，按页面预期表现核对 |
| 07 | 旋转不刷新（原地重排） | v2 | 未随仓库附截图，按页面预期表现核对 |
| 08 | 动态页竖屏铺满 + 通讯录竖屏 | v2/v9 | 未随仓库附截图，按页面预期表现核对 |
| 09 | 我的页侧栏手势（左缘右滑展开、侧栏左滑收起） | v3 | 未随仓库附截图，按页面预期表现核对 |
| 10 | 追番/影视竖屏卡片对齐 | v8 | 未随仓库附截图，按页面预期表现核对 |
| 11 | 底部胶囊实时模糊 | v3 | 未随仓库附截图，按页面预期表现核对 |
| 12 | 关注/客服页面不闪烁 | v2 | 未随仓库附截图，按页面预期表现核对 |

## 复现差异与脚本修正记录（整理 skill 时实测）

- **修正 `apply_ui2_fixes.py` 的 Tab 阈值片段**：`issue1()` 原写死 `const/16 v4, 0x3 → const/16 v4, 0x64`，只对历史工作树成立；全新解码的 `SecondaryPagerSlidingTabStrip$b.smali` 是 `const/4 v4, 0x3`，会 `FAIL 找不到待替换片段`。改为 `const/4 v4, 0x3 → const/16 v4, 0x64` 后，原始树与已补丁树都幂等；产物与归档里该文件一致（MD5 `9a4e4fe90cc2d7a9583a2e0e66680fe1`）。
- **`reproduce_all.sh` 增强**：Pillow 解释器自动探测；`libbili.so` 已打过补丁时跳过 `patch_libbili.py`（可安全重跑）；markers 由 23 项扩到 26 项，新增 17b `HdMineSidebarController` 的 `mineContentPadDp`、17c `LiveHomeFragment` 的 `isPortrait`、17d `BangumiBaseModularFragmentV4$f` 的 `isPortraitApp`。
- **全新复现 vs v9 归档**：从原版 APK 从零按序复现可完整跑到签名（26 项 markers 全 ok、v1/v2/v3 true、25 dex、134,756,560 字节）。产物比 v9 归档多恢复 3 处 ui3 改动（`HdMineSidebarController` 让位随方向、`LiveHomeFragment` 竖屏 3 列、`BangumiBaseModularFragmentV4$f` 竖屏偏移）——推断是 12-30 10:36 前后工作树里 `apply_ui2_fixes.py` 的 `base_text()` 重建覆写了这 3 个文件且之后没有重跑 ui3（同分钟 `MainActivityV2`/`LiveRoomActivityV3` 也被改写，确切顺序未留记录，未完全确认）；README §10.2.3/§12/§17 记录的期望行为就是全新复现的版本。其余差异仅颜色追加顺序、空行、`HotPageEntranceHelper` 一处 const/4 vs const/16（等价）与 httpdns 文件名大小写；MD5 不同次构建实测不同，不作判据。

## 最新修复：我的页侧栏收起后旋转漏出一半（已并入本仓库）

- 现象：侧栏在收起状态下横竖屏互转后，卡片左缘会露出一段（实测竖屏收起转横屏露出 146px），「展开」按钮也偏离左缘约 178px。
- 根因：`HdMineSidebarController` 点击收起时按当前宽度计算 `translationX` 与按钮位移；旋转时 `HDResponsiveUi.applyHomeAndMine` 只把宽度从 220dp 改成 300dp（或反向），没重算位移，仍沿用旧宽度算出的负偏移。
- 修复：在 `scripts/java/tv/danmaku/bilibilihd/ui/HDResponsiveUi.java` 的 `applyHomeAndMine` 中识别收起态（toggle 文本为「展开」或负 translationX），按新目标宽度立即重算 `sidebar` 与 `toggle` 的 `translationX`，并注册一次性 `OnLayoutChangeListener` + 350ms 兜底精修；展开态同时保证内容 `paddingLeft` 切换为对应方向目标值（竖屏 280dp / 横屏 324dp）。纯 Java 层改动，只重新编译 Java helper dex 即可生效。
- 验证：真机横屏(2560×1600)→竖屏(1600×2560)收起→转回横屏，侧栏完全离屏、「展开」按钮位于左缘 x=8..86；展开态旋转后宽度与内容留白恢复正常。

## v10 之后真机修复：ui10 / ui11

### ui10：「我的」页侧栏切出再进入默认展开（`apply_ui10_fixes.py`）
- 行为：在「我的」页点收起或左滑收起后，切到底部其它页再切回（hide/show、ViewPager 切换、Fragment 重新 onResume）时自动展开回卡片态（恢复卡片位置、按钮文案「收起」与右侧内容左边距）。
- 实现：`HdMineSidebarController` 追加 `hdUi10ExpandIfCollapsed()`（只在收起态 `c=true` 时调用原 `onClick` 展开，已展开时不动）；`HdMineFragment` 持控制器引用并在 `onResume` / `onHiddenChanged(false)` / `setUserVisibleHint(true)` 中调用 `hdUi10ResetSidebarOnEnter()`（带 `!isHidden()`）。
- 幂等：`hdUi10ExpandIfCollapsed` / `hdUi10ResetSidebarOnEnter` 标记检测；首次运行备份到 `work/orig_ui10_backup/`。

### ui11：竖屏隐私弹窗尺寸 + 播放页手势范围 + 非全屏长按 2x 加速（`apply_ui11_fixes.py` + `HDIntroSwipeHelper.java`）
1. **首次安装用户协议弹窗竖屏被挤成 90px 宽**：`res/layout/bili_app_dialog_user_protocol.xml` 内层 `LinearLayout` 左右固定 `150dp` margin，竖屏弹窗窗口约 383dp 时正文列只剩 ~90px。改为 `@dimen/bili_user_protocol_dialog_margin_h`：`values/dimens.xml` 默认 `150.0dp`（横屏不变）、`values-port/dimens.xml` `24.0dp`。真机竖屏实测正文列约 600px，标题/正文/协议链接/「同意并继续」排版正常；横屏保持原样。
2. **播放页滑动唤出简介只有屏幕右侧 20% 生效**：旧 `HDIntroPanelSwipeHelper` 收起态只跟踪 `downX > 0.8×width`。新增 Java helper `tv.danmaku.bilibilihd.ui.HDIntroSwipeHelper`（`HDUnitedBizDetailsActivity.dispatchTouchEvent` 钩子改调它，替换 smali helper 的调用）：
   - 收起态 / 全屏：视频播放区域内任意位置左滑均可唤出简介（不再限右侧 20%）；
   - 展开态：仅视频区（`content_container` 简介卡片左侧）可右滑收起；简介卡片内触摸仍归卡片自身（滚动 / 切 Tab）；
   - 方向判定（8dp 方向阈值、32dp 触发阈值）与旧实现一致；展开态左滑、收起态右滑仍交还播放器。
3. **非全屏播放无法长按视频加速（2x）**：旧实现把视频区 DOWN/MOVE 扣留到松手才回放，播放器手势层收不到连续 DOWN，无法计时长按。新实现在 DOWN 后 150ms 内未判定方向时，把已扣留事件按原序回放给播放器（之后直接透传），长按计时恢复正常。真机非全屏（简介展开态）长按视频约 1 秒出现「▶▶ 倍速播放中」。

### ui12：播放页全屏按钮动画 + 修复滑动手势收起后按全屏按钮卡死（`apply_ui12_fixes.py` + `HDPlayerPortraitHelper` / `HDPanelAnimator`）
- **卡死（简介只露一半）根因**：滑动手势收起（`HDPanelAnimator`）把 `coordinator_layout` 改成全宽、`content_container` 置 GONE；此时点全屏按钮（`gemini_halfscreen_expand`）进入全屏，再点右下角返回半屏（`bbplayer_fullscreen_half`），App 把 `content_container` 设回 VISIBLE，但它仍带原有 `leftToRightOf coordinator` 约束 → 被居中到 `2162..2959`（一半在屏外）→ 简介栏显示一半（实测 2560×1600：coordinator 0,0-2560,1532；content_container 2162,0-2959,1532）。
- **修复**：
  - `GeminiPlayerFullscreenWidget.onClick` 改名为 `hdClickImpl`，新增 `onClick` 包装先调 `HDPlayerPortraitHelper.interceptFullscreenClick(widget)`：
    - 横屏 + 面板已展开：先跑 280ms 收起滑出动画，300ms 后反射调用 `hdClickImpl` 再进全屏（全屏时面板滑出不再突兀）；
    - 横屏 + 面板处于滑动收起态：先 `HDPanelAnimator.expandInstant()` 恢复标准展开布局，再立刻走原点击 → App 从标准状态进入/退出全屏，退出后简介栏正常展开；
    - 竖屏 / 竖屏视频：行为不变。
  - `HDPlayerPortraitHelper.onScreenStateFullscreen(false)`（退全屏钩子）兜底：若面板仍为 GONE（收起态），恢复标准展开布局（`expandInstant`）。
- 真机验证（HEY2-W09）：① 展开态点放大按钮 → 先看到面板滑出（全宽视频中间态）→ 进入全屏 → 点右下返回 → 简介栏正常展开；② 右滑收起 → 点放大进全屏 → 再点右下返回 → 简介栏正常展开（不再半截）；③ 滑动收起/唤出、长按 2x 加速（「▶▶ 倍速播放中」）均正常。

- **ui12 追加（2026-12-31 深夜：简介收起/展开宽度逐帧动画 + 全屏左滑唤出修复）**：
  - **宽度逐帧动画**（`HDPanelAnimator.java` 重写）：`setCollapsed` 改为 `ValueAnimator`（280ms，`DecelerateInterpolator`）逐帧改 `coordinator_layout` 宽度 —— 动画期间 LP 为「左侧锚定（leftToLeft=0）+ 固定像素宽」，收起 1763→2560px（视频区逐渐变大）、展开 2560→1763px；`content_container` 保持固定宽 797px 并以 `translationX=(w-startW)/2` 跟随滑出/滑入；结束 `applyStable` 恢复原稳定 LP（展开：weight 5 + rightToLeft=content、content VISIBLE；收起：全宽 weight 0、content GONE）。`expandInstant` / `abort` / 中途反向续播（`sCurW`）保留。录屏抽帧（1280×800，0.05s/帧）实测：收起时面板左边界 882→1127→1183→1238→1258→1276→完全滑出（约 0.9–1.15s 完成）；展开 1259→1216→1164→1124→1092→1083→882，逐帧渐进无瞬间跳变。
  - **全屏左滑唤出简介瞬间收起/失效（手势收起简介 → 点放大进全屏 → 全屏左滑）根因**：从「滑动手势收起」态点放大进全屏时，`interceptFullscreenClick` 已先 `expandInstant` 恢复标准展开；但 App 真正进入全屏后把 `content_container` 置为 `GONE`（不是推到屏外）。旧 `onPanelSwipe(false)` 只用 `isPanelOffscreen()`（要求 VISIBLE 且位于屏外）判定 → 判 false → 误走半屏展开动画 `HDPanelAnimator.setCollapsed(false)`：在全屏里做展开动画（`updateViewPort` 宽度在 2560 与动画值之间抖动），面板闪一下随即消失（即用户看到的「唤出简介瞬间收起」）。
  - **修复**：`HDPlayerPortraitHelper` 新增 `sFullscreenActive`（由 `onScreenStateFullscreen` 钩子同步）；`onPanelSwipe(false)` 改为 `sFullscreenActive || isPanelOffscreen(activity)` 即走 `revealPanelFromFullscreen()`（`onBackPressed()` 退出全屏 → `onScreenStateFullscreen(false)` 里 `restorePanelLayoutAfterFullscreen()` 恢复标准展开布局，300ms 后 `scheduleExpandDelayed()` 再校正）；同时修正 `onScreenStateFullscreen` 先把 `sPanelRevealPending` 清掉再判断、导致 pending 分支（保留横屏 / 延时展开）永远进不去的顺序 bug。
  - **诊断日志**：`HDIntroSwipeHelper` / `HDPlayerPortraitHelper` 增加 `HDResponsiveUi.dbg(...)`（`swipe down …` / `onPanelSwipe … fullscreen=…` / `fs state=…` / `panel reveal from fullscreen`），仅在 `setprop log.tag.ui4dbg DEBUG` 时输出，默认 INFO 静默。
  - **真机验证**（HEY2-W09，2560×1600 横屏，`out/iBiliPlayer-bilibili-blue-signed.apk` MD5 `a624fe3854d0189379f9d08db31c0657`、134,760,656 字节、25 dex、v1/v2/v3 true、30 markers 全过）：路径 B（右滑收起 → 点屏幕唤出控制栏 → 点放大进全屏 → 全屏左滑）日志 `onPanelSwipe collapse=false offscreen=false fullscreen=true` → `panel reveal from fullscreen` → `fs state=false pending=true` → `fullscreen exit: restore standard expanded panel`，恢复半屏展开（不再闪退）；路径 A（展开态点放大 → 面板滑出动画 → 全屏 → 左滑唤出）同样正常；收起/展开宽度动画录屏抽帧确认逐帧渐进。

### ui13：评论编辑器发图片图标恢复（`apply_ui13_fixes.py`）
- 根因：gRPC SubjectDescription 在 `mobi_app=android_hd` 下对任意 build 统一下发 `input.editorIconConfig.uploadPictureIconState = HIDE(3)`；`comment3/input/e.smali` 的 `k()`（ICommentLightPublishConfig 的 pictureIconState）据此返回 `IconState.HIDE`，CommentLightPublishDialog 构建工具栏时跳过图片图标。
- 修复：`k()` 直接返回 `IconState.ENABLE`（方法体标记 `hdUi13ForcePicIcon`，首次备份 `work/orig_ui13_backup/`）；不动评论总开关（input.disabled）与其他图标状态。
- 真机验证：评论编辑器工具栏图片/相册图标恢复显示（证据截图 `out/ui13_comment_pic_restored.png`）。

### ui14：简介面板滑出/收起动画改为硬件变换（`apply_ui14_fixes.py`）
- 问题：手势拉出/收起简介卡片先慢后快、一顿一顿掉帧（gfxinfo 实测 Slow UI thread 494、中位帧 42ms；根因是 `HDPanelAnimator` 每帧改 `coordinator_layout` 的 LayoutParams.width，触发整树 measure/layout 与 Surface resize）。
- 修复：动画开始一次性设好布局，动画期间只更新硬件层属性 `coord.setScaleX`（pivotX=0）与 `content.setTranslationX`，结束 `scaleX=1`/`translationX=0` 无缝复原；`HDIntroSwipeHelper` 触发阈值 `slop` 32dp→18dp。脚本直接写入 `scripts/java/.../HDPanelAnimator.java` 与 `HDIntroSwipeHelper.java`（标记 `hdUi14SmoothPanel`，备份 `work/orig_ui14_backup/`）。
- 真机验证：gfxinfo 中位帧耗时 42ms→9ms、Missed Vsync 25→0、95 分位 53ms→29ms；展开/收起末态布局坐标与原版一致、零崩溃。

### ui15：评论发图片「选图能选，但只发出文字 / 提示不支持发送图片」（`apply_ui15_fixes.py` + `HDCommentImageUploader`）
- **根因 1（图片被静默丢弃）**：`CommentSubmitReducerKt.uploadImages()` 通过 `BLRouter.get(com.bilibili.following.e.class, "following")` 取图片上传服务，HD 包里没有任何 `com.bilibili.following.e` 的实现类/注册（手机版由 following 模块提供）→ 返回 null → uploadImages 返回 null → 图片列表为空，只发出文字（真机日志无任何上传请求，评论却发送成功）。
- **根因 2（补上传后服务端拒绝）**：`DefaultRequestInterceptor.addCommonParam()` 给所有请求统一塞入 `mobi_app=android_hd`（以及 HD appkey/build）；补上上传后 `/x/v2/reply/add` 被服务端以 `不支持发送图片` 拒绝（该文案不在 APK 资源里，来自 `BiliApiException.message`，`PublisherReducer$handlePublishError` 将其 Toast 出来并退出编辑器）。另实测：把 appkey 也改成手机版会因 HD 的 access_key 与 android appkey 不匹配被判 -663「鉴权失败，请联系账号组」。
- **修复**：
  - 新增 Java helper `tv.danmaku.bilibilihd.ui.HDCommentImageUploader`：`ensure(service)` 在 BLRouter 返回 null 时用动态代理实现 `com.bilibili.following.e`：`a(r, ctx, ignoreWatermark, cont)` 把 content:// / file:// 选图 URI 复制到缓存文件；`b(file, ctx, index, ignoreWatermark, cont)` 调应用内已有的 `com.bilibili.bplus.followingcard.net.c.W` → `/x/dynamic/feed/draw/upload_bfs`（参数与包内 ImageUploader 一致：biz=draw、category=daily、pos=index、access_key），结果包装为 `com.bilibili.following.r(url,width,height,size,mime)` 返回给 FollowingPublishKt（调试日志走 `ui4dbg`）。`apply_ui15_fixes.py` 在 `CommentSubmitReducerKt.uploadImages()` 取完 BLRouter 服务后插入 `HDCommentImageUploader.ensure(Object)` 调用。
  - `DefaultRequestInterceptor.addCommonParam()` 末尾：当参数 Map 同时含 `pictures` 与 `oid`（带图评论 `/x/v2/reply/add` 请求）时，把 `mobi_app` 改为 `android`、`build` 改为 `8000000`，**保留 HD appkey**（access_key 与 `LibBili.signQuery` 签名保持匹配）；普通文字评论/其它请求不受影响。
- **真机验证**（HEY2-W09，2560×1600）：选图→输入文字→发布，日志 `image uploader: ok PublishImageItem(input=true, filePath=http://i0.hdslb.com/bfs/new_dyn/....png, width=2560, height=1600, size=866.6, id=image/png)` → `/x/v2/reply/add` 返回 `biz_code=0` → Toast「发送成功」；评论列表顶部出现新评论（文字 + 图片），评论数 120→121。

## 已知残留与边界（v9 之后）

- 在线下发的图片/广告/封面不会改色；744 个含粉色板的索引 PNG 只改了 5 个品牌相关；Compose 错误红保留；smali 零散 hardcode 粉未逐一处理（个别隐藏入口可能仍见粉色）。
- 夜间模式仅首页/动态/我的实测；直播、会员购、漫画/专栏、离线缓存、投屏等低频页未逐页截图验证。
- 455 个 Activity 都不再因旋转重建；个别页面未自行实现 `onConfigurationChanged` 重排时会保留旧朝向布局。
- `NavCapsuleBlurView` 300ms ticker 带来空闲约 3fps 重绘（换取滚动实时模糊）。
- 重签名客户端未登录验证；登录/付费/版权内容线上功能不保证可用。
- 本 skill 只覆盖 APK 改动复现；讲解视频/录屏/PPT（`video_explainer*`、`video_ops`）不在范围内。

## ui16 / ui17（后续真机反馈补充）

- **ui16（`apply_ui16_fixes.py`）面板切换稳定版**：替代旧 ui14 的容器缩放动画。播放画面位于独立 `SurfaceView` 并由播放器自身视口计算，自绘缩放或逐帧改宽度会互相干扰。本补丁在 `apply_ui15` 之后执行，把 `HDPanelAnimator.setCollapsed` 切到原生屏幕状态仓库 `screenstate/d`（`e()` 全宽沉浸播放、`g()` 半屏两列），视频内容严格等比无拉伸；收起前用普通卡片 View 快照在原位置短暂遮盖并在扩宽后淡出，消除原生先藏卡片后扩宽视频之间 1–2 帧的黑坑闪烁；点全屏按钮去掉 300ms 前置假收起动画直接走原生全屏。幂等标记 `hdUi14NativeRepoV5` / `hdUi14NativeRepoV4`。
- **ui17（`apply_ui17_fixes.py`）底部 1/5 手势专用于进度条**：横屏（含全宽与全屏播放）下，手指按下起点位于屏幕下方 `1/5`（`y >= 0.8 * 屏高`）时，`HDIntroSwipeHelper` 直接返回 `false`，不扣留事件也不延迟回放，完整交给播放器进度条/seek 逻辑；上方 4/5 区域侧滑拉出/收起简介保持不变。幂等标记 `hdUi17BottomQuarterSeek`（阈值 `0.8f`）。
- 真机验证：上述两项均已合并到同一蓝版构建（含 ui13 发图入口图标与 ui15 发图上传）并在荣耀 HEY2-W09 平板上实测通过；`reproduce_all.sh` 已接入按序执行与对应 markers。

## ui26（2027-01-01 傍晚）：横屏侧滑卡片动画回退到初版（`apply_ui26_fixes.py`）

- 背景：用户反馈 01-01 各版面板动画（宽度逐帧、硬件缩放、原生状态机 repo、跟手拖动）都不如初版顺滑。实测原生 `repo.e()/g()` 同步阻塞主线程 ~320–444ms，是「卡卡的」根因。
- 撤销的动画相关提交（12-31 ~ 01-01）：`226fd05` / `1b0f0d1`（ui12 宽度动画 + 全屏按钮包装）、`fc0c7c3`（ui14 硬件变换 + 18dp slop 部分）、`b2bbc63`（ui16 原生 repo 面板切换部分）、`d18806f`（ui24 面板防重入 / debounce / 冷却部分）、`46a1eba`（ui25 跟手拖动）。保留这些提交中与动画无关的功能：ui13 评论发图图标、ui15 上传器、ui17 底部 1/5 手势放行、ui18-22 竖屏分栏 / 全屏视口 / 竖屏 9:16 拖高、ui24 陀螺仪方向守卫与 HDResponsiveUi 方向冷却。
- 回退结果：
  - `HDPanelAnimator.java` 恢复 ui11 初版 translationX-only 280ms Decelerate 抽屉动画（不改 LP 宽度、不调原生 repo、无 ghost 层）；仅保留只读 `isNativeFullscreen` 供 ui18-22 竖屏布局判断。
  - `HDIntroSwipeHelper.java` 恢复初版 32dp slop 触发侧滑（保留 ui17 底部 1/5 放行与 ui24 旋转过渡保护；无跟手拖动）。
  - `HDPlayerPortraitHelper.java` 恢复初版 `onScreenStateFullscreen` / `onPanelSwipe` / `revealPanelFromFullscreen`（仅在全屏时发送 BACK，600ms 兜底）；保留 ui20 全屏退出后的竖屏布局恢复循环、ui24 物理方向判断与 ui18-22 全部竖屏拖高代码。
  - smali `GeminiPlayerFullscreenWidget.smali` 去掉 ui12 的 `onClick` wrapper，`hdClickImpl` 改回 `onClick`（ui6 `onPlayerFullscreenClick` 保留）。
  - `apply_ui26_fixes.py` 幂等（标记 `hdUi26RevertAnim`），在 `reproduce_all.sh` 主循环与增量段最后执行；增量段检测到 ui26 标记后跳过 ui16–ui25 旧动画脚本重新覆盖；markers 16b / 21e / 21k / 21l 更新并新增 21m。
- 真机验证（HEY2-W09，2560×1600 横屏，`out/iBiliPlayer-bilibili-blue-ui26-signed.apk` MD5 `552cb756753e0b2d5eabb84591092dd1`）：横屏展开态右滑收起（`coordinator_layout` 1763→2560、`content_container` 消失），中途抓帧可见卡片向右滑出；左滑再展开恢复 `[0,68][1763,1600]` + `[1763,68][2560,1600]`；32dp 以下小滑与点击不误触发；竖屏 `[0,68][1600,968]` 分栏、拖动视频底边后 `coordinator_layout` 增高到 y=1192 且简介区跟随；转回横屏恢复展开；崩溃日志 0 条。`SKIP_BUILD=1 reproduce_all.sh` 全部 markers 通过。

## ui27（2027-01-01 晚）：竖屏播放页点击 UP 主头像，内嵌主页与底部简介/评论重叠（`apply_ui27_fixes.py`）
- **根因**：播放页点击 UP 主头像不会启动 `AuthorSpaceActivity`，而是在同一 Activity 的 `content_container` 里显示应用自带的“内嵌 UP 主主页/嵌套详情页”容器 `fl_tab_pager_container`（id `0x7f09117c`，`theseus_hd_united_video_details.xml` 中位于 `UnitedViewPager` 之后，子页 `bili_player_owner_panel_fragment_person_detail_root.xml` 的 `pager_layout` 是白底）。横屏时该容器排在 pager 之后，正常盖住右侧面板；竖屏时 `HDPlayerPortraitHelper.buildSlots` 把简介/评论页搬进新建的 `sSlots`，而 `sSlots` 用 `addView` 追加在 `content_container` 最末、排在 `fl_tab_pager_container` 之后，后绘制的子视图在上层 → `sSlots` 把内嵌主页盖在下面，两者叠在一起（实测视图树：`fl_tab_pager_container` 与自定义 `LinearLayout` 同时 VISIBLE，前者 bounds 0,0-1080,1187）。
- **修复**：`HDPlayerPortraitHelper.buildSlots` 改为把 `sSlots` 插入到 `fl_tab_pager_container` 之前（新增 `addSlotsBelowNestedPage`，找不到该容器时仍追加末尾）；`ID_NESTED_PAGER=0x7f09117c`。内嵌主页/嵌套详情页展开时白底完整盖住简介/评论（同横屏层级），点击右上角关闭后恢复竖屏简介+评论两栏。标记 `hdUi27NestedPageOnTop`，幂等，首次备份 `work/orig_ui27_backup/`。
- **验证**：Pixel2 模拟器 1080×1920 竖屏：播放页点 UP 头像 → 内嵌主页完整显示（头像/粉丝/关注/查看个人空间/播放全部/投稿列表/关闭按钮，无重叠）→ 点关闭恢复竖屏两栏；`apply_ui27_fixes.py` 在修复前文件上重跑生成结果与修复后文件逐字节一致，再次运行 SKIP。

## ui28（2027-01-01 晚）：多账号切换功能（`apply_ui28_fixes.py` + `HDAccountSwitchHelper`）
- **需求**：登录多个账号后可随时切换账号。
- **包内已有基础（此前未暴露 UI）**：`com.bilibili.lib.accounts.BiliAccounts.fetchAvailableAccounts()` 返回已保存账号的 mid 列表；每个账号的 token/refresh_token 存在账号库（`lib.accounts.n/d` 的 `LinkedList<AccountStorageInfo>`，登录新账号时 `d.p()` 压入并保留旧账号，超 `maxUserSize` 才裁剪）；`requestAccountInfos(List<Long>)` 取昵称等（`SimpleAccountItem(mid,name,face)`）；`com.bilibili.lib.accounts.c.switchAccount(mid, fromSpmID, extend, loginSessionID, ?, Continuation)` → `POST /x/passport-login/account/switch`，切换成功后写回当前 token 并通知 `Topic.ACCOUNT_SWITCH`（我的页 `HdHomeUserCenterFragment` 是 `PassportObserver`，会自动刷新昵称/头像）。
- **实现**：新增 Java helper `tv.danmaku.bilibilihd.ui.HDAccountSwitchHelper`（全反射，只依赖 Android SDK）：
  - `apply_ui28_fixes.py` 在 `HdHomeUserCenterFragment.onViewCreated` 后调用 `attach()`，往“我的”页菜单列表（`hd_mine_recycle` 之前）插入“切换账号 ›”行；
  - 点击弹出自绘对话框：列出已保存账号（先显示 `UID xxx`，后台 `requestAccountInfos` 取到昵称后更新为 `昵称（UID xxx）`，当前账号标 `· 当前`）；点其它账号调用 `c.switchAccount(mid, "", "", "", "", Continuation)`（动态代理 `kotlin.coroutines.Continuation` 接收协程结果，`kotlin.ResultKt.throwOnFailure` 判成败），成功 Toast「已切换账号：…」、失败 Toast 异常信息；「＋ 登录其他账号」按原生登录按钮相同方式 `BLRouter.routeTo(activity://main/login/ {scene=main, key_prompt_scene=main.my-information.my-login.0.click}, activity)` 打开登录页，登录后新账号成为当前账号、旧账号仍留在账号库可随时切回。
  - 调试日志走 `ui4dbg`（`account switch dialog mids=… current=…`、`account switch ok/failed …`）。
- **验证**：Pixel2 模拟器（1080×1920 竖屏，未登录）：我的页出现“切换账号 ›”行；弹窗显示“暂无已保存的账号，请先登录”+“＋ 登录其他账号”；点击“登录其他账号”走原生登录路由（与我的页“登录/注册”按钮打开同一 `LoginOriginalActivityV2`；模拟器上该页黑屏，原生按钮同样黑屏，属环境问题）。已登录平板上的账号列表展示与真实双账号切换尚未验证（操作时平板 adb 断开，未装包）。
- **补充（已登录时打开登录页的守卫）**：`LoginActivityV2$c.intercept`（路由拦截器）与 `LoginActivityV2.onCreate` 都会在 `BiliAccounts.isLogin()` 为真时 Toast「已登录」后返回 `already logged` / `finish()`，导致已登录状态下无法进入登录页（“登录其他账号”取不到页面）。`apply_ui28_fixes.py` 在这两处 `move-result` 后各插入 `const/4 … 0x0` 强制走未登录分支（标记 `hdUi28AllowLogin`）；未登录用户本来 isLogin=false 就走进该分支，无影响。
- **真机验证（平板 1600×2560 竖屏，已登录 UID 27285320）**：“我的”页出现“切换账号 ›”行；点开弹窗日志 `account switch dialog mids=[27285320] current=27285320`，显示“搞前端的装机猿（UID 27285320） · 当前”与“＋ 登录其他账号”；点“登录其他账号” → `login route resp=Response Code: OK` → 进入 `LoginActivityV2` → `LoginOriginalActivityV2` 登录弹窗（“登录 / 手机扫码登录或注册 / 短信登录 / 密码登录 / 查看帮助” 正常显示），返回键可回到我的页。真实双账号切换（登录第二个账号后点选切换）待用户实际操作验证。
- **UI 改进与真机双账号切换验证**：账号行右侧增加显式按钮——非当前账号为蓝色“切换”胶囊（整行也可点），当前账号为灰色“当前”胶囊，标题下加提示“点右侧「切换」切换账号，或点下方登录新账号”。平板真机（1600×2560 竖屏，账号 687323456 与 27285320 均已登录）：弹窗列出两账号（昵称 + UID）与各自“当前/切换”按钮；点另一账号的“切换” → 日志 `account switch ok UID …` → Toast「已切换账号：UID …」→ 侧栏昵称/头像与右侧内容立即刷新为该账号；两个方向（687323456 ↔ 27285320）均切换成功，切回后停在 687323456。

## ui29（2027-01-02 凌晨）：关注/客服页闪烁回归修复 + 设置页「切换登录」（`NavCapsuleBlurView.java`、`HDAccountSwitchHelper.java`、`apply_ui29_fixes.py`）

### 1) 「我的关注」「我的客服」页面周期闪烁
- **现象**（荣耀 HEY2-W09，2560×1600）：两个页面内容区约每 0.3s 在「完整内容 ↔ 空白」之间切换；空闲帧率仍约 62fps、App CPU 约 140%；Chromium 渲染进程持续报 `tile memory limits exceeded, some content may not draw`（3.5 秒 300+ 条）。
- **根因**：ui4 的「单次加载 + 不透明底 + 去过渡」仍有效（实测 WebView 只 `loadUrl` 一次），问题来自 ui5 重写后的 `NavCapsuleBlurView`：每 300ms（ticker + OnGlobalLayout/OnScrollChanged）把 `@id/content` 整棵内容树以 `RECORD_SCALE=0.35` 重录进 RenderNode 做高斯模糊。这两个页面是同一 Activity 内的 `HdThemeObserverWebFragment`（Chromium WebView），把 WebView 以另一种缩放录进另一张显示列表，会迫使渲染器反复栅格化瓦片，超出瓦片内存预算后丢瓦片 → 页面周期空白。
- **修复**：`NavCapsuleBlurView` 新增 `hasVisibleWebView(View)`（递归遍历内容树，沿父类链匹配 `android.webkit.WebView` 与 `com.tencent.smtt.sdk.WebView`，要求 `isShown()`）；命中时 `onDraw` 直接返回（不重录、不绘制），300ms ticker 也跳过 `invalidate()`，胶囊回落到自身半透明白底（与 API < 31 降级一致）。原生页面（首页、我的常用功能等）模糊不受影响。
- **验证**：关闭重录的对照包两页立即稳定、tile 警告 0；最终包「我的关注」6 连帧稳定、「我的客服」6 连帧逐字节一致（462065 字节），tile 警告 0，「我的客服」空闲 3 秒 0 帧；首页/我的常用功能胶囊模糊正常。「我的关注」空闲仍约 30fps（H5 页面自身动画，未深究），画面稳定不闪。

### 2) 设置页底部「退出登录」改为「切换登录」
- **原因**：ui28 只在「我的」页侧栏插入了「切换账号 ›」行；设置页底部仍是原生 `pref_key_logout`（布局 `bili_app_layout_preference_logout.xml`，文案 `@string/pref_title_logout` = 退出登录，点击监听 lambda `cz2/p0` → `HdPreferenceFragment.ko` → `Qo`：青少年/课堂模式拦截 + 退出确认 + `BiliAccounts.logoutByUser()`），与多账号功能无关。
- **改动**（`apply_ui29_fixes.py`，幂等）：
  - `res/values/strings.xml` 新增 `hd_pref_title_switch_login`（切换登录）、`hd_pref_title_account_category`（账号）；布局文案与偏好分类标题改用新串；
  - `cz2/p0.onPreferenceClick` 的 `invoke-static` 目标由 `HdPreferenceFragment.ko` 改为 `HDAccountSwitchHelper.settingsClick(Object,Object,Object)Z` → 打开同一个账号切换弹窗；
  - `HDAccountSwitchHelper` 弹窗底部新增「退出当前账号」行：确认框「确定要退出当前账号吗？」→ `BiliAccounts.logoutByUser()`（此路径不含原生 `Qo` 的青少年/课堂模式拦截与 spm 埋点）；
  - `HDResponsiveUi.applySettingsListInset(View)`（`hdUi29`）+ `HdPreferenceFragment.onCreateView` 注入：设置页 RecyclerView（`@id/recycler_view`）加 80dp 底部 padding + `clipToPadding=false`，最后一行不再被悬浮胶囊遮住；
  - `reproduce_all.sh` 接入 `apply_ui29_fixes.py`，markers 新增 24 / 25（共 46 项）。
- **验证**：设置页底部完整显示「切换登录」；点击弹出「切换账号」弹窗（当前账号 +「当前」胶囊、「＋ 登录其他账号」、「退出当前账号」）；点「退出当前账号」弹出确认框（测试时点了取消，未实际退出）。


### ui27 回归修复（2027-01-02 凌晨）：竖屏点 UP 主头像弹出的内嵌主页变成“透明浮层”（内容与简介/评论叠在一起）
- **现象**（荣耀 HEY2-W09，1600×2560 竖屏）：播放页点 UP 主头像后，内嵌主页（头像/粉丝/关注/查看个人空间/播放全部/投稿列表）出现，但白底没有盖住下面的简介/评论两栏——两层内容叠在一起，看起来像透明浮层。
- **根因**：ui27 只在 `scripts/java/.../HDPlayerPortraitHelper.java` 里加了 `addSlotsBelowNestedPage`（把竖屏 `sSlots` 插到 `fl_tab_pager_container` 之前）。而 `apply_ui26_fixes.py` 会用自己内嵌的模板**整文件覆盖** `HDPlayerPortraitHelper.java`（模板不含 ui27 改动），且 `reproduce_all.sh` 把 `apply_ui26_fixes.py` 放在主循环（含 ui27）之后执行 → ui27 的 Java 改动每次都被打回；增量分支又不再重跑 ui27，后续构建的 `classes25.dex` 里干脆没有 `addSlotsBelowNestedPage`（dex 字符串计数 0），内嵌页容器又回到 `sSlots` 之下。
- **修复**：`reproduce_all.sh` 在 `apply_ui26_fixes.py` 之后立即重跑 `apply_ui27_fixes.py`（幂等，已应用则 SKIP）；新增 marker 26（检查 `HDPlayerPortraitHelper.java` 含 `hdUi27NestedPageOnTop` 与 `addSlotsBelowNestedPage`），共 46 项。
- **验证**（真机 1600×2560 竖屏，APK MD5 `31936d9ab2c10d3494b2982b90637495`，`classes25.dex` 含 `addSlotsBelowNestedPage`）：点 UP 头像 → 内嵌主页白底完整覆盖，头像/昵称/粉丝/关注/获赞/+关注/查看个人空间/播放全部/投稿列表/关闭按钮正常，无重叠；点右上角关闭恢复竖屏简介+评论两栏；连续开关两次一致，崩溃日志 0 条，tile memory 警告 0；`SKIP_BUILD=1 reproduce_all.sh` 46 项 marker 全过。


## ui30（2027-01-02 凌晨）：深色模式默认跟随系统 + 开屏夜间背景（`apply_ui30_fixes.py` + `HDNightModeHelper`）
- **需求**：app 深色模式默认跟随系统；开屏图标后的背景夜间仍纯白很亮。
- **默认跟随系统的坑**：
  - 原逻辑：`MultipleThemeUtils.isNightFollowSystem(ctx)` → `y71.a.b(ctx).g(false)` → `settings2.a$d.g(Z)Z`（未设置时回退到入参 false；`settings2/a.e()` 重置默认配置也写 false；`migration/c$c.d()` 首次迁移旧键缺失时默认 false 写入）。
  - 更关键：模拟器实测，即使把代码默认改成 true（`a$d.g`、迁移默认值），全新安装联网后服务端下发的 distribution 配置会把 `isNightFollowSystem` 写回 false，深色设置页又变回「深色跟随系统 关 + 深色模式 关」（离线全新安装默认开；联网重启后变关，可对照复现）。
  - 修复：新增 Java helper `tv.danmaku.bilibilihd.ui.HDNightModeHelper`（本地 SharedPreferences `hd_night_mode_prefs/follow_system`，未选择过默认 true）；`MultipleThemeUtils.isNightFollowSystem` 末尾改为调用 `HDNightModeHelper.isFollowSystem(ctx)`（忽略服务端/默认配置值；SDK≤26 仍返回 false 的分支保留）；6 处 `MultipleThemeUtils.setNightFollowSystem(ctx, bool)` 调用点后注入 `HDNightModeHelper.rememberFollowSystem(ctx, bool)`（深色设置页两个开关、我的页小月亮、HdCommonBaseFragment / ThemeStoreActivity 主题选择、MainActivityV2 启动检查），显式选择照常持久生效；`a$d.g` 与迁移默认值仍改为 true 兜底。
- **开屏夜间背景**：`res/drawable/layerlist_splash.xml`（`HDSplash` / `AppTheme.Splash` / `AppTheme.HotSplash` 的 `windowBackground`）是白底 + 底部居中 `ic_logo_default`，没有 night 变体 → 夜间开屏仍是纯白。新增 `res/drawable-night/layerlist_splash.xml`：同 layer-list，底色 `#17181a`（夜间 Wh0）。
- **验证**（Pixel2 模拟器 + 荣耀 HEY2-W09 平板，APK MD5 `9ce0d3659c37c97e1730653c1c06a74b`）：
  - 模拟器：离线全新安装 / 已有数据联网启动，深色设置都只显示「深色跟随系统」开；`cmd uimode night yes/no` app 立即深/浅切换；点开关关掉后出现「深色模式」开关，重启后 `cmd uimode night yes` 仍保持浅色（显式选择被记住）。
  - 平板：系统 auto（夜间）冷启动开屏图标背景为深色 `#17181a`；`cmd uimode night no` 冷启动为白底（日间）；APP 打开为深色；深色设置页显示「深色跟随系统」开。
  - `SKIP_BUILD=1 reproduce_all.sh` markers 全过（ui30 新增 27–31 共 5 项）。

## ui31（2027-01-02 凌晨）：「我的」页收起按钮贴回侧栏卡片右缘，不再单独占一列（`apply_ui31_fixes.py`）
- **现象**（竖屏夜间模式）：侧栏卡片右缘（12+220=232dp）到内容区左起（`mineContentPadDp`=280dp）之间露出 48dp 的 `bili_mine_page_bg`(#0A0B0C) 竖列，收起按钮（`layout_toRightOf`+4dp）悬在列中，与内容区 #17181A 背景不一致、割裂。
- **修复**：
  - `res/layout/bili_app_fragment_hd_mine.xml`：按钮 `layout_toRightOf+marginLeft=4dp` → `layout_alignRight="@id/hd_home_user_center"`（右缘贴卡片右边框、叠在卡片内），`elevation` 8→12dp（高于卡片 10dp，不被卡片盖住）；
  - `HDUiOrientationHelper.mineContentPadDp` 竖屏 280dp → 244dp（12+220+12，与横屏 324dp=12+300+12 一致），深色竖列 48dp→12dp，与卡片左 12dp 边距对称；
  - 收起动画沿用 `-(getLeft()-8px)`，按钮收起后仍停到屏幕左缘 8px 显示「展开」。
- **验证**（荣耀 HEY2-W09 1600×2560@340dpi，APK MD5 `9ce0d3659c37c97e1730653c1c06a74b`）：竖屏卡片右缘 x=492，按钮 416..493 贴边，间隙 25px≈12dp，内容 x=518；收起→按钮停 x=8..85、内容满宽，展开复原；日间 / 横屏 / 左右滑手势均正常；`apply_ui31_fixes.py` 幂等（重复运行 SKIP）。

## ui32（2027-01-02 凌晨）：「我的」页横竖屏侧栏/让位互相串扰 + 热门卡片封面缩小 25%（`apply_ui32_fixes.py` + `HDResponsiveUi.java`）

### 1) 横竖屏侧栏互相影响
- **现象**：横屏进入「我的」→ 收起 → 转竖屏 → 展开，内容让位仍是 324dp（竖屏多出 92dp 空列）；竖屏进入 → 收起 → 转横屏 → 展开，内容让位仍是 244dp（内容被 300dp 侧栏盖住约 68dp）；展开态从横屏转回竖屏时让位被改回 280dp（ui31 的 244dp 失效）。
- **根因**：`HdMineSidebarController` 展开时复用构造时缓存的字段 `e:I`（按创建时方向算一次）；`HDResponsiveUi.applyHomeAndMine` 展开分支还写着旧的 `padPortrait = 280f`。
- **修复**：`HDResponsiveUi` 新增 `minePadPx(Context)`（按当前方向实时返回 244/324dp），`applyHomeAndMine` 展开分支改用它；`HdMineSidebarController` 展开分支改为 `HDResponsiveUi.minePadPx(content.getContext())` 实时计算（标记 `hdUi32DynamicMinePad`）。
- **验证**（真机 1600×2560@340dpi）：横屏冷启动→收起→转竖屏→展开：卡片 220dp、内容 x=519（244dp）；竖屏冷启动→收起→转横屏→展开：卡片 300dp、内容 x=689（324dp）；展开态横→竖旋转：内容 x=519（244dp）。

### 2) 热门页卡片封面过大、文案截断
- **根因**：`res/layout/hd_bili_pegasus_list_item_small_cover_base_v5.xml` 封面取 `hd_pegasus_large_cover_width_hot=193dp` / `_height_hot=122dp`（仅该布局使用），竖屏单卡 325dp 宽时右侧标题 / UP / 播放量仅剩 100dp。
- **修复**：两个 dimen 各缩小 25% → 145dp / 92dp（标记 `hdUi32HotCoverShrink`）。
- **验证**：竖屏封面 410×259px→308×196px，标题区 100→148dp（+48%），副文案 67→115dp，卡片高 151.5→122dp；横屏同布局生效（卡片 550dp，标题 374dp）。`reproduce_all.sh` 接入 ui31/ui32，共 56 项 markers 全过；APK MD5 `b453d0feb6d9833586b7ce5e4d609859`（134,777,125 字节）。

## ui33（2027-01-02 凌晨）：横屏右滑收起简介卡片（伪全屏）后，右下角全屏按钮应为「收起 / 切回半屏」（`apply_ui33_fixes.py` + `HDPlayerPortraitHelper` / `HDPanelAnimator` + `GeminiPlayerFullscreenWidget`）
- **现象**（荣耀 HEY2-W09，2560×1600 横屏）：在视频区右滑收起右侧简介卡片（视频铺满全屏）后，点视频唤出控制条，右下角仍显示「进入全屏（展开）」图标，且点击它会走原生全屏而不是把简介卡片收回来。
- **回归原因**：ui16 曾把面板切换委托给原生屏幕状态仓库 `screenstate/d` 的 `e()/g()`，原生 ScreenState 变化会同步切换全屏/半屏控制条（全屏控制条右下角是 `bbplayer_fullscreen_half`「切回半屏/收起」）；ui26 为顺滑抽屉动画回退到纯 translationX 的 `HDPanelAnimator`（不再调 `repo.e()/g()`）后，抽屉收起只改了 `coordinator_layout` / `content_container` 布局，App 的 ScreenState 仍是「半屏」——半屏控制条的 `GeminiPlayerFullscreenWidget(gemini_halfscreen_expand)` 图标与点击逻辑都还是「展开」。
- **修复**（不调原生 repo，避免 300~400ms 主线程阻塞，也不触发布局）：
  - `HDPlayerPortraitHelper.java`：新增 `isDrawerPseudoFullscreen(activity)`（横屏 + 非原生全屏 + 简介面板被抽屉隐藏 / 正朝收起动画中）、`onFullscreenWidgetIcon(widget)`（伪全屏时把按钮图标换成 `ic_player_fullscreen_switch_halfscreen` 0x7f08103d，与原生全屏控制条右下角同款）、`onDrawerFullscreenButtonClick(widget)`（伪全屏时点击 = `HDPanelAnimator.setCollapsed(false)` 把简介卡片滑回来并消费点击，不进原生全屏）、`onDrawerPanelState(activity, collapsed)`（抽屉稳定态刷新图标：展开时反射控件自带 `b2()` 按横/竖视频恢复原生展开图标）；
  - `HDPanelAnimator.java`：记录当前 Activity；新增 `isCollapsingDrawer()`；`applyStable()` 末尾回调 `onDrawerPanelState`；
  - `GeminiPlayerFullscreenWidget.smali`：`b2()` 末尾调用 `onFullscreenWidgetIcon(p0)`（控件每次激活 `onWidgetActive` 都会重走 `b2()`，控制条再次显示时图标仍是「收起」）；`onClick()` 开头调用 `onDrawerFullscreenButtonClick(p0)`，返回 true 直接 return。
  - 注意：`apply_ui26_fixes.py` 每次都会整文件重写 `HDPanelAnimator.java` / `HDPlayerPortraitHelper.java`（模板不含本补丁），故 `apply_ui33_fixes.py` 放在 ui26 之后（`reproduce_all.sh` 主循环与增量段末尾）；方法名避开 `interceptFullscreenClick` 子串以免误触 ui26 的 21m marker。
- **真机验证**（APK MD5 `00739b3adc253b388c104edd9c4b912c`，134,777,125 字节，设备 base.apk 同 MD5）：右滑收起 → 控制条右下角图标变为「切回半屏 / 收起」（截图放大与 `ic_player_fullscreen_switch_halfscreen` 字形一致，`gemini_halfscreen_expand` 仍是同一控件）→ 点击该按钮：`coordinator_layout` 回到 0,0-1763,1532、`content_container` VISIBLE 1763..2560（简介卡片恢复），图标恢复「展开」字形；面板展开态点右下角按钮仍走原生全屏（`bbplayer_fullscreen_half` 出现、`coordinator_layout` 0,0-2560,1600），再点原生半屏按钮可正常回到两列。`reproduce_all.sh` 59 项 markers 全过。


### ui30 补充（2027-01-02）：开屏页（2233 插画 + 底部 logo）夜间仍白底
- 现象：夜间模式冷启动时，`MainActivityV2` 里显示的 `SplashModDownloadFragment` 仍是白底——它用布局 `bili_layout_fragment_splash_mod_download.xml`（根 `LinearLayout android:background="@color/white"` + 居中 `ic_splash_default` 插画 + 底部 `ic_logo_default`），没有 night 变体；之前的 `drawable-night/layerlist_splash.xml` 只覆盖了窗口/图标开屏。
- 修复：`apply_ui30_fixes.py` 新增 `splash_pages()`，把 5 个开屏页根布局的 `@color/white` 背景改为 `@color/Wh0`（日间 #ffffffff / 夜间 #17181a，取 `values-night/colors.xml`）：`bili_layout_fragment_splash_mod_download.xml`、`bili_app_fragment_splash.xml`、`bili_app_layout_brand_splash_fragment.xml`、`bili_app_fragment_user_splash.xml`、`splash_fragment_event_splash.xml`（每处插入 `<!-- hdUi30NightSplashBg ... -->` 标记，幂等）。
- 验证：真机夜间冷启动 2233 开屏页背景变为深色 #17181a、logo 正常，用户确认已修好；`reproduce_all.sh` 新增 marker 31b（共 60 项校验）。


## 全新复现修复（2027-01-02，issue #1）：从原版 APK 全新跑 reproduce_all.sh 在 ui16/ui22/ui24 失败
- 现象：pull 最新仓库后在全新解码树执行 `reproduce_all.sh` → `FAIL [ui16] fullscreen defer block not found`；修掉后依次又碰到 `ui22` 把 `HDPlayerPortraitHelper.java` 从 68.9KB 切到 35.6KB、`ui24` 报 `ValueError: substring not found`。
- 根因：
  1. 仓库里的 `apply_ui16_fixes.py` 是旧的面板动画实验版（`hdUi14NativeRepoV5`，在 `HDPlayerPortraitHelper.interceptFullscreenClick` 里找 `sFullscreenDeferPending` / `hdUi14NativeRepoV4` 文本），而 ui26 回退已把该辅助类恢复成不含这段文本的版本；工作区已换成新版 `apply_ui16_fixes.py`（`hdUi16StageOverlay`，只重写 `HDPanelAnimator.java`）但没同步进仓库。
  2. 后来工作区里 `apply_ui14/15_fixes.py` 被面板动画实验版覆盖（其中 ui15 原本是评论发图上传器的 smali 补丁，被覆盖后上传器补丁在全新树上无法应用）；仓库里 `ui14` 也还是旧的 `hdUi14SmoothPanel` 版本。
  3. 提交的 `scripts/java/*.java` 本身已是 ui26 回退后的最终态；全新流水线又按历史顺序重跑这些中间态脚本：`ui22` 的 `sh.index('if (sHeightDragging || ...')` 命中了更早一处同名 guard，切片丢掉中间 ~33KB；`ui24` 也因 helper `restorePanelLayoutAfterFullscreen()` 已不在而崩。
- 修复：
  - `apply_ui14/15/16_fixes.py` 恢复为仓库历史正确版本；
  - 给 `ui14/ui16/ui17/ui20/ui22/ui24/ui25` 加 `hdUi30Gate` 门禁：检测到 `HDPanelAnimator.java` 含 ui26 回退标记 `hdUi26RevertAnim`（Java 源码已是最终态）时直接 `SKIP`，不再覆写/切片已提交的 Java；`ui15`（上传器 smali）与 `ui21`（拖高 helper/DragHelper）保留正常执行；
  - `ui24` 的 `setCollapsed` 定位改前缀匹配，兼容 `final` 参数签名；
  - skill 镜像同步。
- 验证（基准 APK MD5 `62d4004381583d5c188b5bd354956132`、128166430 字节，全新空目录 WORKSPACE 从零解码）：
  - `All markers OK`（60 项全过）；
  - 打包/对齐/签名成功：`Verified using v1/v2/v3: true`，注入 `classes25.dex`，产物 134,777,125 字节（MD5 每次构建不同）；
  - 仓库脚本不再依赖 APK 变体或旧解码树。

## ui34（2027-01-02 上午）：追番页竖屏点视频闪退（apply_ui34_fixes.py）
- **现象**：荣耀 HEY2-W09 平板竖屏（1600x2560）进入「追番」tab，点 OGV 视频卡片必闪退（真机 crash buffer 反复出现 java.lang.IllegalArgumentException: Can't represent a size of 2147483578 in Constraints，栈顶 OGVHeadlineTitleKt.k）。
- **根因**：scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java 的 buildSlots() 用 LinearLayout.LayoutParams(0, MATCH_PARENT, 0.5f)（宽 0 + weight）做左右两栏。LinearLayout 首轮测量会给带 weight 的子 View 传 UNSPECIFIED 宽度，栏内 RecyclerView 无界测量，OGV 简介 Compose 标题拿到 Constraints.fixedWidth(maxWidth - 69) = 2147483578 抛异常。
- **修复**：apply_ui34_fixes.py（幂等，备份 work/orig_ui34_backup/）把左右两栏改成固定像素宽（slotTotal = content.getWidth() 或屏宽，slotHalf = (slotTotal - 2) / 2、slotRest = slotTotal - 2 - slotHalf，分隔线 2px），并用 addOnLayoutChangeListener 在宽度变化时重算两栏 LP；接入 reproduce_all.sh（主循环 + 尾部无条件执行），新增 marker 40（检查 hdUi34NoWeightMeasure + slotHalf + 旧 weight 写法已消失），marker 总数 61。
- **验证**（真机竖屏）：安装后进「追番」tab 点《名侦探柯南》卡片，正常打开 HDUnitedBizDetailsActivity（上视频 / 左简介选剧 / 右评论），crash buffer 为空；竖屏 UGC 视频正常。

## ui35（2027-01-02 中午）：新开视频按上次选择的清晰度起播（apply_ui35_quality_default.py + HDQualityPreference）
- **现象**：在横屏全屏画质菜单里选「4K 超高清」后，新建视频仍然以 720P 起播（解码器 VENUS_NV12_UBWC 1280x720），而且 30~40 秒也不升级，体感一直是糊的；只有进入横屏全屏时才会跳到 4K（3840x2160）。半屏/竖屏没有清晰度入口是官方原生行为，本补丁不改动播放器 UI。
- **根因（运行时探针实测，探针已从最终包移除）**：
  - 画质策略走 Theseus 统一播放器的 V1 分支（探针 branch=K）。初始清晰度 = min( QualityStrategyProvider.f(BiliAccounts), 条目 runningQuality )：
    - f() 只读云控 player.unite_login_qn，读不到就回退到写死的 Q720P（探针 F=64），完全不看用户选的清晰度；
    - 条目 runningQuality 来自 playview 回复的 auto_qn_ctl（半屏场景的服务端建议值，探针 item=32/64），于是初始清晰度被压到 480P/720P（探针 init=32/64）。
  - 用户在播放器里选的清晰度其实已经落地：本地 pref_player_mediaSource_quality_wifi_key=120、自动清晰度开关已关（探针 isAuto=false）、playview 请求带的 qn 就是 120（探针 defaultQ=120）、原生 ABR 也记住了 120（探针 startQn=120）。也就是说服务器和请求都按 4K 走，是客户端策略层自己把初始清晰度压回 720P。
  - 进入横屏全屏时另一条链路（TheseusPlayerQualityService 的全屏分支）会显式切档到保存的清晰度，所以表现为「一进全屏就 4K」。
- **修复**：
  - `scripts/java/tv/danmaku/bilibilihd/ui/HDQualityPreference.java`（新 helper，编译进 classes25.dex）：用反射读 PlayerSettingHelper 的 isQualityAutoSwitch()/getSettingsQuality()，返回用户明确选择过的清晰度（没有选择或处于自动模式时返回 0）。
  - `apply_ui35_quality_default.py`（幂等，备份 work/orig_ui35_backup/）改 smali_classes10/com/bilibili/ship/theseus/united/player/QualityStrategyProvider.smali：
    - f(BiliAccounts)I：用户明确选过清晰度时（自动清晰度已关）返回该清晰度，替代云控回退值；
    - k(...)：初始清晰度不再被条目 runningQuality（服务端半屏建议值）二次压低（marker hdUi35InitialQn，走 HDQualityPreference.applyInitialCap）。
  - marker hdUi35RememberQn / hdUi35InitialQn，接入 reproduce_all.sh，新增 marker 41（marker 总数 62）。
- **验证**（真机 荣耀 HEY2-W09，APK MD5 见交付记录）：选择 4K 后冷启动 app 开新视频，探针显示 F=120、init=120（策略层初始清晰度已是 4K）；解码器首帧 1280x720，约 5~6 秒后切到 3840x2160 并稳定保持（码率 4~12 Mbps）。竖屏（1600x2560）同样生效：首帧 1280x720 → 5.7 秒后 3840x2160。修复前该视频 30 秒以上仍停在 1280x720。
- **已知限制**：首帧仍是 dash 的基础码率（720P），播放器是先起播基础流再切到目标流（这是 dash 播放器的行为，非本补丁引入）；半屏/竖屏依旧没有画质入口，需要切档仍要进横屏全屏。
## ui36（2027-01-02 下午）：横屏半屏也显示清晰度切换入口（apply_ui36_fixes.py + HDDrawerQualityHelper）
- **现象**：横屏播放页只有点右下角全屏 icon 进入原生全屏后，底部控制条才有清晰度控件（如 "4K"，点击弹原生清晰度列表）；横屏普通半屏（简介展开）和右滑收起简介的「伪全屏」底部只有倍速控件，没有清晰度入口。
- **根因**：原生清晰度控件 TheseusPlayerQualitySwitchWidget 只在横屏全屏控制条 theseus_hd_controller_landscape_fullscreen.xml（bottom_end_widget_group）里创建；半屏控制条 theseus_hd_controller_half_screen.xml 的 right_bottom_widget_group（0x7f092e13）只有倍速等控件。抽屉收起简介（HDPanelAnimator translationX，ui26）不改变 App ScreenState，仍是 HALF_SCREEN，所以半屏/伪全屏都没有清晰度入口。
- **修复**（不新增 smali 补丁）：
  - 新增 `scripts/java/tv/danmaku/bilibilihd/ui/HDDrawerQualityHelper.java`（编译进 classes25.dex，标记 hdUi36DrawerQualitySwitch）：运行时 BFS 找到 Theseus 统一播放器的 widget 工厂（com.bilibili.app.gemini.player.widget.a，且 builder 必须是 ControlContainerSetup$b —— 页面里还存在 oldway 工厂，其 builder 对 uh.a 直接返回 null，必须按 builder 过滤）；调用 factory.a(Class.forName("uh.a"), ControlContainerType.HALF_SCREEN) 创建原生 TheseusPlayerQualitySwitchWidget；从 ControlContainer 视图（0x7f090959）字段 a 取 PlayerContainer，用 wz2.a.b(widget, playerContainer) 注入 @InjectPlayerService 字段后再 onWidgetActive()（否则 mControlContainerService 等为 null，onWidgetActive 抛异常，无点击监听/无清晰度文字）；插入 right_bottom_widget_group（倍速右侧、右下角全屏按钮左侧）；移除时 onWidgetInactive() + wz2.a.c() 解绑。
  - 横屏且非原生全屏时始终显示该控件（简介展开半屏与抽屉收起伪全屏都显示）；进入原生全屏隐藏它，由原生全屏控制条自带的清晰度控件接管；竖屏移除。
  - 全局布局监听按当前状态同步控件增减，覆盖退出原生全屏、旋转、控制器重建等不经过抽屉动画的时序；组件晚于 Activity 创建时做 250/600/1200/2500ms 短延迟重试。
  - `HDPlayerPortraitHelper.java` 复用 ui33 三个 hook 调用 sync：onFullscreenWidgetIcon -> sync(a, true)、onDrawerPanelState -> 竖屏 false / 横屏 true、onScreenStateFullscreen(true) -> false。
  - `apply_ui36_fixes.py`（幂等，标记 hdUi36DrawerQualitySwitch，备份 work/orig_ui36_backup/）在 ui26 重写 + ui33/ui34 之后注入这三处 hook；接入 reproduce_all.sh（主循环 + 尾部无条件执行），新增 marker 42（marker 总数 63）。
- **真机验证**（荣耀 HEY2-W09 A3FEUN3C22G00382，横屏锁定；APK MD5 09b14212e3d91cfc2467f08d7c99b55a，134,785,317 字节，v1/v2/v3 验签 true，注入 classes25.dex，63 项 markers 全过）：
  - 横屏半屏（简介展开）：半屏控制条出现 TheseusPlayerQualitySwitchWidget（倍速右侧、全屏按钮左侧，文本 4K/1080P）；
  - 右滑收起简介（伪全屏）：控件保留；点它弹出原生清晰度列表（自动 / 4K 超高清 / 大会员 / 1080P 60帧 / 大会员 / 1080P 高清 / 720P 准高清 / 480P 标清 / 360P 流畅），点「1080P 高清」提示已成功切换、控件文本宽度 83→137（4K→1080P）；
  - 简介展开态点清晰度控件同样弹原生清晰度列表；伪全屏点右下角按钮恢复简介卡片后控件仍在；
  - 进入原生全屏：半屏控件移除、仅原生全屏控制条控件存在（无重复）；退出原生全屏回到横屏半屏：半屏控件恢复一个且文本同步为 1080P；
  - 旋转竖屏：控件移除；转回横屏：控件恢复；
  - 退出播放页回首页、进程存活、crash buffer 为空。
## ui37（2027-01-02 下午）：搜索结果页恢复「专栏」页签（apply_ui37_fixes.py + HDSearchColumnTabHelper）
- **现象**：搜索任意关键词后结果页顶部只有 综合/番剧/直播/用户/影视，缺少「专栏」入口（横屏、竖屏均无），无法刷专栏搜索结果。
- **根因**：`/x/v2/search` 返回的 `data.nav` 中没有 type=6（PageTypes.PAGE_COLUME）项；`BiliMainSearchResultFragment.to(SearchResultAll, Z)` 直接按 nav 构建 PagerSlidingTabStrip 和页面列表，nav 缺项就不显示专栏页签。客户端原生专栏搜索链路完整（PAGE_COLUME=6、`bilibili://search-result/column` 路由到 `SearchResultColumnFragment`、`column/api/search/a->b` 独立请求）。
- **修复**：
  - 新增 `scripts/java/tv/danmaku/bilibilihd/ui/HDSearchColumnTabHelper.java`（反射，编译进 classes25.dex，标记 hdUi37SearchColumnTab）：遍历 `result.nav`，已有 type=6 则不处理（幂等）；否则创建 `SearchResultAll$NavInfo`（name 取字符串资源 `search_result_tag_artical`=专栏，type=6，total/pages/show_more=0）追加到 nav 末尾。
  - `apply_ui37_fixes.py`（幂等，备份 work/orig_ui37_backup/）在 `BiliMainSearchResultFragment.to()` 进入后（`:cond_0` 后）插入 `invoke-static {p0, p1}, Ltv/danmaku/bilibilihd/ui/HDSearchColumnTabHelper;->ensureColumnTab(Ljava/lang/Object;Ljava/lang/Object;)V`（marker hdUi37SearchColumnTab）；接入 reproduce_all.sh（主循环 + 尾部无条件执行），新增 marker 43（marker 总数 64）。
- **真机验证**（荣耀 HEY2-W09 A3FEUN3C22G00382；APK MD5 182b1ace5b6c609e2753ab8276cc8485，134,785,317 字节，v1/v2/v3 验签 true，64 项 markers 全过）：
  - 搜索 iphone/ipad：页签为 综合 / 番剧 / 直播(99+) / 用户(99+) / 影视 / 专栏（日志 `[ui37] added column tab (type=6) to search nav, size=5`）；
  - 点击「专栏」：加载原生专栏结果列表（排序/分类菜单 + 专栏卡片：标题、作者、浏览/点赞/评论数），如 iphone 显示「这可能是史上最便宜的iPhone！」等、ipad 显示「100张不能做过的【ipad/平板】高清壁纸」等；
  - 重新搜索其他关键词仍带专栏页签；旋转竖屏页签同样存在；crash buffer 为空。




## ui38（2027-01-02 晚）：竖屏模式（竖屏详情页「竖屏模式」入口 + 上下滑刷视频）（apply_ui38_fixes.py + HDStoryModeHelper）
- **需求**：手机竖屏看视频时，增加类似手机版 B 站/短视频的「竖屏模式」：进入后视频铺满竖屏，上滑切下一个视频、下滑回上一个，返回键退出竖屏模式。
- **现状**：HD 包里还留着原生竖屏入口控件（`GeminiPlayerFullStoryWidget` / `PlayerFullStoryWidget`）与 `StoryEntranceService`（点按后构造 `bilibili://story/<avid>?cid=...` 路由），但目标竖屏页没有打进 HD 包——模拟器实测 `IntentHandlerActivity` 直接报 `Invalid target: ... bilibili://story/...`。HD 的 Theseus 半屏控制条 `theseus_hd_controller_half_screen.xml` 里也没有 `bbplayer_halfscreen_story` 控件，因此需要自行补一套竖屏模式。
- **实现**（不改原控制条/播放器，全部复用现有 `HDUnitedBizDetailsActivity` 详情页）：
  - 新增 `scripts/java/tv/danmaku/bilibilihd/ui/HDStoryModeHelper.java`（纯反射，编译进 `classes25.dex`）：
    - **入口**：与手机端一致，竖屏普通详情页在播放器半屏控制条右侧（「倍速」与全屏展开按钮之间）显示「竖屏」图标按钮（`HDStoryEntryView`：上方半透明黑底白字「竖屏」小胶囊 + 下方白色竖向四角取景框）；仅对含 bvid/aid 的 UGC 视频详情页显示（番剧/课堂等页面隐藏），横屏/全屏/竖屏模式内自动隐藏；原右上角悬浮「竖屏模式」胶囊已移除；
    - **进入**：隐藏 `content_container` 简介/评论两栏与原生顶栏 `appbar`，`coordinator_layout`/`video_area`/`video_container` 铺满整屏（复用 `applyFullscreenLp` 的全屏参数：四边约束 parent + aspectRatio NaN），隐藏状态栏（`SYSTEM_UI_FLAG_FULLSCREEN | IMMERSIVE_STICKY`）；叠加返回箭头、「竖屏模式」标签、底部标题+UP 主+播放量信息条（半透明底）、「上滑看下一个 · 下滑看上一个」提示（5s 后自动隐藏）、加载中指示；横屏 16:9 视频在竖屏内等比铺满宽、上下留黑边（与手机版竖屏模式观感一致）；
    - **上滑**：后台线程请求公开接口 `/x/web-interface/view`（取当前视频标题/UP/播放量，支持 bvid 或 aid 入口）与 `/x/web-interface/archive/related`（取推荐列表，过滤标题含「失效/合同不可见」或 cid<=0 的失效稿件），选第一个本会话未看过的条目，以 `bilibili://video/<bvid>` 路由新开 `HDUnitedBizDetailsActivity` 压栈（`hd_story_in_bottom` / `hd_story_out_top` 220ms 上下滑动动画）；新 Activity 在 `HDPlayerPortraitHelper.apply` 中被 `onApplyStory` 自动接管为竖屏模式并预取自己的推荐列表；会话级 `sSeen` 保证前进不重复；
    - **下滑**：压栈深度 > 0 时 `finish()` 当前页返回上一视频（`hd_story_in_top` / `hd_story_out_bottom` 动画）；在第一个视频上下滑则直接退出竖屏模式恢复两栏详情页；
    - **返回键 / 叠加层返回箭头**：结束整个竖屏会话（`finish` 栈内后续页面，入口视频恢复普通竖屏两栏布局并重新显示「竖屏模式」入口）；
    - **手势**：由 `HDUnitedBizDetailsActivity.dispatchTouchEvent` 顶部钩子进入；先暂扣事件，140ms 内未定方向或判定为横向/点击时把暂扣事件原样回放到 `activity.dispatchTouchEvent`（`sDirectReplay` 防止递归），原生控制条点击/长按 2x/横向拖动进度/亮度手势都不受影响；竖向位移超 46dp 且 `|dy| > 1.2|dx|` 才判定为上下滑；
    - **布局守护**：350ms ticker + coordinator 的 `OnGlobalLayoutListener` 重新应用竖屏全屏 LP（避免被原生布局回写）；状态栏只在进入时隐藏一次，退出时恢复原 `systemUiVisibility`。
    - **方向锁定**：进入竖屏模式（含压栈接管的新详情页）时保存原 `requestedOrientation` 并强制 `SCREEN_ORIENTATION_PORTRAIT`，ticker 持续校验防止被改回；退出会话/下滑返回上一视频时恢复原值；竖屏模式期间不受陀螺仪/自动旋转影响、无法横屏；
  - `HDPlayerPortraitHelper.java`：`apply()` 开头 portrait 分支调用 `HDStoryModeHelper.onApplyStory`（真则直接返回）；普通竖屏分支末尾 `syncEntry` 挂入口；全屏/横屏分支 `setEntryVisible(false)`；`attachGuard` 的 `onGlobalLayout` 对竖屏模式页面跳过两栏 LP；新增 `hdStoryApplyLayout` / `hdStoryRestorePortrait` / `hdStoryFillLp` 桥接方法（入口/叠加层用 `ConstraintLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT)` 挂到 coordinator 顶层，避免 width=0 约束参数在包裹测量时为 0）。
  - `HDUnitedBizDetailsActivity.smali`：`dispatchTouchEvent` 顶部插入 `HDStoryModeHelper.onTouch` 钩子（消费则直接返回 true），`onBackPressed` 顶部插入 `HDStoryModeHelper.onBackPressed` 钩子（消费则直接 return-void）；均带 `hdUi38StoryMode` 标记，首次备份至 `work/orig_ui38_backup/`。
  - `res/layout/theseus_hd_controller_half_screen.xml`：在 `right_bottom_widget_group` 与 `gemini_halfscreen_expand` 之间插入 `<tv.danmaku.bilibilihd.ui.HDStoryEntryView android:id="@+id/hd_story_entry" .../>` 并调整三者水平约束链；`apply_ui38_fixes.py` 幂等插入并备份到 `work/orig_ui38_backup/`。
  - 新增 `res/anim/hd_story_{in_bottom,out_top,in_top,out_bottom}.xml` 四个切换动画（通过 `getIdentifier` 取 id，取不到时退化为无动画）。
  - **原生视口同步**：`HDPanelAnimator.hdStorySetScreenState(activity, fullscreen)` 反射拿到屏幕状态仓库实现（接口 `com.bilibili.ship.theseus.united.page.screenstate.d`，实现类 `nq1.a`）：进入竖屏模式时调用 `e()`（switchToFullscreen），退出时调用 `g()`（半屏）；`applyStoryLayout`/ticker 用 `isNativeFullscreen` 防止重复调用。不切原生全屏状态时播放器仍按旧 16:9 半屏视口渲染，4:3/竖屏视频只会出现在小窗里（模拟器 4:3 视频 BV1ev411b7PX 验证：切全屏后 `visibleSize` 从 1078.875×606.375 变为 1078.875×1918.875，真机为 `updateViewport Rect(0,0 - 1600,2560)`）。
  - **叠加层层级**：原生 `HDPlayingAreaCompoundServiceImpl`（`w()`）在切到全屏状态时会把 `video_area` 的 elevation 设为 `100f`（半屏时设回 0），导致挂在同父 coordinator 下的叠加层和原生控制条在窗口绘制顺序里落到视频 Surface 打孔之下而完全不可见（视图树/无障碍里存在且 V、截图却看不到）；`HDStoryModeHelper.ensureOverlay` 给叠加层根视图 `setElevation(200f)`，保证叠加层始终盖在 `video_area` 之上。
  - `apply_ui38_fixes.py` 幂等（Java/smali 按 `hdUi38StoryMode` 标记跳过；控制条布局按 `HDStoryEntryView` 标记跳过；入口动画文件按内容比对），接入 `reproduce_all.sh` 主循环与尾部执行（ui37 之后），新增 marker 44（marker 总数 65）。
- **模拟器验证**（Pixel 2 模拟器 1080×1920，最终 APK MD5 见交付记录，v1/v2/v3 验签 true）：
  - 竖屏详情页（上方 16:9 播放器 + 下方左右两栏）点击视频唤出控制条：右侧「倍速」与全屏按钮之间出现「竖屏」图标（胶囊+竖向四角取景框），右上角不再有悬浮胶囊；
  - 点竖屏图标进入竖屏模式：`enter story mode` → `lock portrait orientation (saved=3)` → `story layout: request native fullscreen ok=true`，`coordinator_layout` 0,0-1080,1920 铺满整屏、`content_container` GONE、`appbar` GONE、状态栏隐藏；叠加层返回箭头/「竖屏模式」/底部标题+UP 主+播放量显示正常；标题与 UP 信息由 `view` 接口正确加载（如「【官方 MV】Never Gonna Give You Up - Rick Astley」/「索尼音乐中国 · 1.1亿播放」）；
  - 旋转锁定：竖屏模式内 `adb emu rotate` 后截图仍为 1080×1920、`coordinator_layout` 仍 0,0-1080,1920；返回键退出后日志 `restore orientation -> 3`，模拟器旋转恢复正常（`cur=1920x1080`）；
  - 上滑：日志 `open next: BV... title=...` → `adopt next story activity ... stack=2`，新视频标题更新、相关列表加载成功（40 条，过滤失效稿件后 38 条），连续两次上滑 stack=3；
  - 下滑：`swipe down -> previous (stack=1)`，回到上一视频且叠加层与竖屏布局保持；
  - 返回键：`back pressed in story mode -> exit session` → `exit story mode`，任务栈只剩入口详情页（Hist 1 个），布局恢复为 coordinator 0,0-1080,607 + content 607-1794 + appbar VISIBLE，控制条内「竖屏」图标重新出现；
  - 竖屏模式内点击视频中心能唤出原生控制条（暂停/进度/弹幕输入/倍速/全屏等），`logcat -b crash` 为空、进程存活；
  - `SKIP_BUILD=1 reproduce_all.sh` 65 项 marker 全过（含 ui38 第 44 项），`apply_ui38_fixes.py` 重复执行 SKIP。
- **真机验证**（荣耀 HEY2-W09 平板，Android 14，1600×2560，density 340；安装 `out/iBiliPlayer-bilibili-blue-signed.apk`，MD5 `43fa1c56813535a17256c6d8918663f0`，设备内 base.apk MD5 与之一致）：
  - 普通竖屏详情页（BV1GJ411x7h7）点击视频唤出控制条：`HDStoryEntryView` 可见（树内相对坐标 [1404,798][1502,900]，加上窗口顶部 68px 状态栏偏移后屏幕中心约 1453,917），位于「倍速」与全屏按钮之间（`out/ui38_entry_icon.png`），右上角已无悬浮胶囊；
  - 点击图标：日志 `enter story mode: bvid=BV1GJ411x7h7` → `lock portrait orientation (saved=3)` → `story layout: request native fullscreen ok=true` → `related loaded: size=38`；`coordinator_layout` 0,0-1600,2560 满屏、`appbar` GONE；`requestedOrientation=SCREEN_ORIENTATION_PORTRAIT`；截图确认左上角返回箭头+「竖屏模式」、底部「【官方 MV】Never Gonna Give You Up - Rick Astley」「索尼音乐中国 · 1.1亿播放」可见（`out/ui38_real_story.png`）；
  - 上滑：`open next: BV1oK411q7mp title=『4K60p·Hi-Res』坂本龍一...` → `adopt next story activity ... stack=2` + `lock portrait orientation (saved=3)` + `related loaded: size=40`；
  - 下滑：`restore orientation -> 3` → `swipe down -> previous (stack=1)`，回到入口视频；
  - 返回键：`back pressed in story mode -> exit session` → `exit story mode` → `restore orientation -> 3`，顶层 `requestedOrientation` 恢复 `SCREEN_ORIENTATION_BEHIND`，`coordinator_layout` 0,0-1600,900 + `appbar` VISIBLE，控制条内「竖屏」图标重新出现（`out/ui38_real_exit.png`），logcat 无 `FATAL EXCEPTION`；
- **已知边界**：竖屏模式依赖公开 `related` 接口提供片源队列，接口失败时上滑 Toast「加载推荐视频失败，请检查网络」；横屏 16:9 视频在竖屏内保持等比铺满宽度、上下黑边（未做居中裁切/背景模糊）；竖屏模式强制锁定竖屏，期间不受陀螺仪影响、无法横屏；入口仅在带 bvid/aid 的 UGC 视频详情页显示（番剧等页面按 `hasStorySource` 判断隐藏，未单独真机复测）；已在荣耀 HEY2-W09 真机与 Pixel 2 模拟器实测，其他机型未测。
