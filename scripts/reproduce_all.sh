#!/usr/bin/env bash
# reproduce_all.sh — One-command local reproduction of the BiliBili HD Blue patch set (v1–v9).
# Run from anywhere on your own machine against YOUR OWN copy of the original APK.
#
# Usage:
#   bash scripts/reproduce_all.sh /path/to/iBiliPlayer-bili.apk
#
# Env overrides:
#   WORKSPACE=<dir>      output workspace (default: repo/workspace root inferred from script location)
#   PYTHON=python3       Python 3 for stdlib scripts
#   PILLOW_PYTHON=...    Python interpreter with Pillow (auto-detected if unset)
#   REDECODE=1           force fresh apktool decode
#   SKIP_BUILD=1         stop after patching + marker checks (skip build/sign)
#   SKIP_CHECK=1         skip marker verification (not recommended)
#   ANDROID_SDK_ROOT     Android SDK root (auto-detected from common paths)
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"

# If invoked from <ws>/.minimax/skills/*/scripts, lay scripts into <ws>/scripts first
if [ -z "${_REPRO_IN_WS:-}" ]; then
  case "$HERE" in
    */.minimax/skills/*/scripts) WS="${WORKSPACE:-$(cd "$HERE/../../../.." && pwd)}" ;;
    *)                           WS="${WORKSPACE:-$(cd "$HERE/.." && pwd)}" ;;
  esac
  WS="$(cd "$WS" && pwd)"
  if [ "$HERE" != "$WS/scripts" ]; then
    mkdir -p "$WS/scripts"
    cp -R "$HERE/." "$WS/scripts/"
    echo "[repro] Synced skill scripts to $WS/scripts"
  fi
  _REPRO_IN_WS=1 exec bash "$WS/scripts/reproduce_all.sh" "$@"
fi

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
APK="${1:-${ORIG_APK:-$HOME/Downloads/iBiliPlayer-bili.apk}}"
APKTOOL_JAR="${APKTOOL_JAR:-$ROOT/tools/apktool_3.0.3.jar}"
PY="${PYTHON:-python3}"
EXPECT_MD5="62d4004381583d5c188b5bd354956132"
EXPECT_SIZE=128166430

die() { echo "ERROR: $*" >&2; exit 1; }
md5_of() { if md5 -q "$1" >/dev/null 2>&1; then md5 -q "$1"; else md5sum "$1" | awk '{print $1}'; fi; }

if [ -z "${PILLOW_PYTHON:-}" ]; then
  PILPY=""
  for cand in "$PY" /usr/bin/python3 python3 python3.13 python3.12 python3.11; do
    if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "import PIL" >/dev/null 2>&1; then PILPY="$cand"; break; fi
  done
  [ -n "$PILPY" ] || die "No Python with Pillow found. Install it (e.g. python3 -m pip install Pillow or sudo apt install python3-pil) or pass PILLOW_PYTHON=/path/to/python3"
else
  PILPY="$PILLOW_PYTHON"
fi

echo "[repro] Workspace: $ROOT"
echo "== Preflight checks =="
[ -f "$APK" ] || die "Original APK not found: ${APK} (pass your local iBiliPlayer-bili.apk path: bash scripts/reproduce_all.sh /path/to/iBiliPlayer-bili.apk)"
command -v "$PY" >/dev/null 2>&1 || die "python3 not found"
command -v java >/dev/null 2>&1 || die "java not found; install JDK 17 (e.g. sudo apt install openjdk-17-jdk)"
if [ -n "${JAVAC:-}" ]; then command -v "$JAVAC" >/dev/null 2>&1 || die "JAVAC=$JAVAC not executable"
elif [ -n "${JAVA_HOME:-}" ] && [ -x "$JAVA_HOME/bin/javac" ]; then :;
elif [ -x /opt/homebrew/opt/openjdk@17/bin/javac ]; then :;
else command -v javac >/dev/null 2>&1 || die "javac not found; install JDK 17"; fi

if [ ! -f "$APKTOOL_JAR" ]; then
  if [ -f "$ROOT/scripts/fetch_apktool.sh" ]; then
    echo "[repro] apktool 3.0.3 missing; downloading official release via scripts/fetch_apktool.sh ..."
    bash "$ROOT/scripts/fetch_apktool.sh" || die "Failed to download apktool 3.0.3; run scripts/fetch_apktool.sh manually"
  fi
  [ -f "$APKTOOL_JAR" ] || die "Missing apktool 3.0.3 jar: $APKTOOL_JAR"
fi

# Preflight Android SDK build-tools & android.jar (fail fast before multi-minute patching)
SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
if [ -z "$SDK_ROOT" ] || [ ! -d "$SDK_ROOT" ]; then
  for cand in "$HOME/Library/Android/sdk" "$HOME/Android/Sdk" "$HOME/AppData/Local/Android/Sdk"; do
    if [ -d "$cand" ]; then SDK_ROOT="$cand"; break; fi
  done
fi
BT="${BUILD_TOOLS_DIR:-}"
if [ -z "$BT" ] && [ -n "$SDK_ROOT" ] && [ -d "$SDK_ROOT/build-tools" ]; then
  if [ -f "$SDK_ROOT/build-tools/36.1.0/d8" ]; then BT="$SDK_ROOT/build-tools/36.1.0"
  else BT="$(ls -d "$SDK_ROOT/build-tools/"*/ 2>/dev/null | sort -V | tail -1 || true)"; BT="${BT%/}"; fi
fi
if [ -z "$BT" ]; then
  die "Android build-tools (d8/zipalign/apksigner) not found. Install via: sdkmanager \"build-tools;36.1.0\" \"platforms;android-36\" and set ANDROID_SDK_ROOT (current: ${SDK_ROOT:-unset})"
fi
for tool in d8 zipalign apksigner; do
  if [ ! -f "$BT/$tool" ] && [ ! -f "$BT/$tool.bat" ] && [ ! -f "$BT/$tool.exe" ]; then
    die "Android build-tools missing $tool in $BT. Install via: sdkmanager \"build-tools;36.1.0\" \"platforms;android-36\""
  fi
done
HAS_JAR=0
for cand in "$SDK_ROOT/platforms/android-36/android.jar" "$SDK_ROOT/platforms/android-35/android.jar" "$SDK_ROOT/platforms/android-"*/android.jar; do
  if [ -f "$cand" ]; then HAS_JAR=1; break; fi
done
[ "$HAS_JAR" = "1" ] || die "android.jar not found under ${SDK_ROOT:-unset}/platforms; run sdkmanager \"platforms;android-36\""
echo "[repro] Toolchain OK (SDK=$SDK_ROOT, build-tools=$(basename "$BT"), Pillow=$PILPY)"

MD5_ACT="$(md5_of "$APK")"
if [ "$MD5_ACT" != "$EXPECT_MD5" ]; then
  echo "[repro] WARNING: original APK MD5=${MD5_ACT} differs from baseline ${EXPECT_MD5} (${EXPECT_SIZE} bytes). Exact-match patch assertions may fail." >&2
else
  echo "[repro] Baseline APK MD5 verified: ${MD5_ACT}"
fi

echo "== [0/5] Decode =="
if [ -f "$ROOT/work/apktool-out/apktool.yml" ] && [ "${REDECODE:-0}" != "1" ]; then
  echo "[repro] SKIP decode: work/apktool-out exists (set REDECODE=1 to force fresh decode)"
else
  rm -rf "$ROOT/work/apktool-out"; mkdir -p "$ROOT/work"
  java -Xmx6g -jar "$APKTOOL_JAR" d -f -o "$ROOT/work/apktool-out" "$APK"
fi

T="work/apktool-out"
IS_FULLY_PATCHED=0
if [ -f "$T/smali_classes5/com/bilibili/bplus/followinglist/home/DynamicHomeTabFragment.smali" ] && \
   grep -qF "HDResponsiveUi;->bindDynamic" "$T/smali_classes5/com/bilibili/bplus/followinglist/home/DynamicHomeTabFragment.smali" && \
   [ -f "$T/lib/arm64-v8a/libbili.so" ] && \
   [ "$(od -An -tx1 -j 36256 -N 8 "$T/lib/arm64-v8a/libbili.so" | tr -d ' \n')" = "00008052c0035fd6" ]; then
  IS_FULLY_PATCHED=1
fi

if [ "$IS_FULLY_PATCHED" = "1" ]; then
  echo "[repro] Existing work/apktool-out is already fully patched. Verifying markers and rebuilding."
  echo "[repro] (Pass REDECODE=1 to re-decode and re-apply all patches from scratch.)"
else
echo "== [1/5] Pink -> Blue recolor + libbili anti-exit patch =="
"$PY" scripts/recolor.py work/apktool-out
"$PY" scripts/recolor_theme_map.py work/apktool-out/smali_classes7/o81/c.smali work/apktool-out/smali_classes16/iw2/a.smali
"$PY" scripts/fix_const16.py work/apktool-out/smali_classes7/o81/c.smali
"$PILPY" scripts/recolor_png_hue.py work/apktool-out/res/mipmap-*/ic_launcher*.png work/apktool-out/res/drawable-xxhdpi/ic_logo_default.png work/apktool-out/res/drawable-xxhdpi/default_share_image.png work/apktool-out/res/drawable-xxhdpi/ic_brand_splash_mode_select.png
"$PY" scripts/recolor_png.py apply work/apktool-out/res/drawable-xxhdpi/bili_nologin_avatar.png
LIBBILI="$ROOT/work/apktool-out/lib/arm64-v8a/libbili.so"
LIBBILI_HEX="$(od -An -tx1 -j 36256 -N 8 "$LIBBILI" | tr -d ' \n')"
if [ "$LIBBILI_HEX" = "00008052c0035fd6" ]; then
  echo "[repro] libbili.so already patched, skipping patch_libbili.py"
elif [ "$LIBBILI_HEX" = "ff8300d1fd7b01a9" ]; then
  "$PY" scripts/patch_libbili.py "$LIBBILI"
else
  die "libbili.so bytes at 0x8da0 are ${LIBBILI_HEX} (unexpected); re-run with REDECODE=1"
fi

echo "== [2/5] UI fixes ui2 + frosted capsule navigation =="
"$PY" scripts/apply_ui2_fixes.py
"$PY" scripts/apply_capsule_nav.py work/apktool-out
"$PY" scripts/patch_tabhost_clear_bg.py work/apktool-out
"$PY" scripts/patch_mine_icon_tint.py work/apktool-out

echo "== [3/5] UI fixes ui3 .. ui9 =="
for s in apply_ui3_fixes.py apply_ui4_fixes.py apply_ui5_fixes.py apply_ui6_fixes.py apply_ui7_fixes.py apply_ui8_fixes.py apply_ui9_fixes.py apply_ui10_fixes.py apply_ui11_fixes.py apply_ui12_fixes.py apply_ui13_fixes.py apply_ui14_fixes.py apply_ui15_fixes.py apply_ui16_fixes.py apply_ui17_fixes.py apply_ui18_fixes.py apply_ui19_fixes.py apply_ui20_fixes.py apply_ui21_fixes.py apply_ui22_fixes.py apply_ui24_fixes.py apply_ui25_fixes.py apply_ui26_fixes.py apply_ui27_fixes.py apply_ui28_fixes.py apply_ui29_fixes.py apply_ui30_fixes.py apply_ui31_fixes.py apply_ui32_fixes.py apply_ui33_fixes.py apply_ui34_fixes.py apply_ui35_quality_default.py apply_ui36_fixes.py apply_ui37_fixes.py apply_ui38_fixes.py; do
  "$PY" "scripts/$s"
done
"$PY" "scripts/apply_ui39_keyboard_shortcuts.py"
"$PY" "scripts/apply_ui39_mid_split.py"
"$PY" "scripts/apply_ui39b_playlist_touch.py"

fi
# Incremental idempotent ui16/ui17 follow-up patches (also run on already-patched trees)
# ui26 reverts the ui12/ui14/ui16/ui24/ui25 panel-animation experiments back to the initial
# translationX drawer; once ui26 is present, do not re-apply those older animation patches
# (they would transiently overwrite the reverted Java helpers).
if grep -qF "hdUi26RevertAnim" scripts/java/com/bilibili/ship/theseus/hd/detail/HDPanelAnimator.java 2>/dev/null; then
  echo "[repro] ui26 panel-animation revert present; skipping ui16-ui25 incremental re-application"
else
  "$PY" scripts/apply_ui16_fixes.py
  "$PY" scripts/apply_ui17_fixes.py
  "$PY" scripts/apply_ui18_fixes.py
  "$PY" scripts/apply_ui19_fixes.py
  "$PY" scripts/apply_ui20_fixes.py
  "$PY" scripts/apply_ui21_fixes.py
  "$PY" scripts/apply_ui22_fixes.py
  "$PY" scripts/apply_ui24_fixes.py
  "$PY" scripts/apply_ui25_fixes.py
fi
"$PY" scripts/apply_ui26_fixes.py
# ui26 rewrites HDPlayerPortraitHelper.java from its own template, which drops the ui27
# nested-page z-order patch; re-apply ui27 after ui26 (idempotent, SKIP once present).
"$PY" scripts/apply_ui27_fixes.py
"$PY" scripts/apply_ui29_fixes.py
"$PY" scripts/apply_ui30_fixes.py
"$PY" scripts/apply_ui31_fixes.py
"$PY" scripts/apply_ui32_fixes.py
"$PY" scripts/apply_ui33_fixes.py
"$PY" scripts/apply_ui34_fixes.py
"$PY" scripts/apply_ui35_quality_default.py
"$PY" scripts/apply_ui36_fixes.py
"$PY" scripts/apply_ui37_fixes.py
"$PY" scripts/apply_ui38_fixes.py
"$PY" scripts/apply_ui39_keyboard_shortcuts.py
"$PY" scripts/apply_ui39_mid_split.py
"$PY" scripts/apply_ui39b_playlist_touch.py
if [ "${SKIP_CHECK:-0}" != "1" ] || [ "$IS_FULLY_PATCHED" = "1" ]; then
  echo "== [4/5] Workspace marker verification (72 checks) =="
  T="work/apktool-out"; FAIL=0
  need() {
    if [ ! -f "$T/$2" ]; then echo "  MISS file missing: $1 ($2)" >&2; FAIL=1; return 0; fi
    if grep -qF -- "$3" "$T/$2"; then echo "  ok   $1"; else echo "  MISS $1 ($2 missing $3)" >&2; FAIL=1; fi
  }
  need "1 capsule bg drawable" "res/drawable/bili_nav_capsule_bg.xml" "bili_nav_capsule_bg_top"
  need "2 layout blur layer" "res/layout/bili_app_fragment_main_hd.xml" "bili_nav_blur"
  need "3 search width dimen ref" "res/layout/bili_app_fragment_main_hd.xml" "bili_home_search_width"
  need "4 portrait dimens" "res/values-port/dimens.xml" "bili_home_search_width"
  need "5 TabHost clear bg" "smali_classes7/com/bilibili/lib/homepage/widget/TabHost.smali" "bili-capsule-clear-unit-bg"
  need "6 mine remote icon tint" "smali_classes16/yu2/b.smali" "bili-mine-icon-blue-tint"
  need "7 mine sidebar controller (ui2)" "smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController.smali" "OnClickListener"
  need "8 home tab shadow color (ui2)" "res/values/colors.xml" "bili_tab_shadow_start"
  need "9 orientation helper (ui3+ui4)" "smali_classes16/tv/danmaku/bilibilihd/ui/HDUiOrientationHelper.smali" "HDResponsiveUi;->onConfigChanged"
  need "10 intro panel swipe helper (ui3+ui8)" "smali_classes9/com/bilibili/ship/theseus/hd/detail/HDIntroPanelSwipeHelper.smali" "isPanelExpandedForSwipe"
  need "11 detail activity swipe entry (ui3+ui11)" "smali_classes9/com/bilibili/ship/theseus/hd/detail/HDUnitedBizDetailsActivity.smali" "HDIntroSwipeHelper"
  need "11b privacy dialog portrait margin (ui11)" "res/values-port/dimens.xml" "bili_user_protocol_dialog_margin_h"
  need "11c privacy dialog dimen ref (ui11)" "res/layout/bili_app_dialog_user_protocol.xml" "@dimen/bili_user_protocol_dialog_margin_h"
  need "11d mine sidebar default expand on re-entry (ui10)" "smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController.smali" "hdUi10ExpandIfCollapsed"
  need "12 live drawer gesture (ui4)" "smali_classes4/com/bilibili/bililive/room/ui/roomv3/LiveRoomActivityV3.smali" "HDLiveRecommendSwipeHelper;->onTouch"
  need "13 live host state hook (ui5)" "smali_classes4/com/bilibili/bililive/room/ui/roomv3/LiveRoomActivityV3.smali" "HDLiveRecommendSwipeHelper;->onHostState"
  need "14 WebView Mobile UA (ui4)" "smali_classes6/com/bilibili/lib/biliweb/j.smali" "withMobileUa"
  need "15 mine sidebar gesture (ui5)" "smali_classes16/tv/danmaku/bili/MainActivityV2.smali" "HDMineSidebarSwipeHelper"
  need "16 fullscreen button landscape (ui6)" "smali_classes23/com/bilibili/app/gemini/player/widget/story/GeminiPlayerFullscreenWidget.smali" "onPlayerFullscreenClick"
  if grep -qF ".method public onClick(Landroid/view/View;)V" "$T/smali_classes23/com/bilibili/app/gemini/player/widget/story/GeminiPlayerFullscreenWidget.smali" && ! grep -qF "hdClickImpl" "$T/smali_classes23/com/bilibili/app/gemini/player/widget/story/GeminiPlayerFullscreenWidget.smali"; then echo "  ok   16b fullscreen onClick restored (ui26 revert)"; else echo "  MISS 16b fullscreen onClick restored (ui26 revert)" >&2; FAIL=1; fi
  need "17 exit fullscreen restore (ui6)" "smali_classes9/nq1/a.smali" "onScreenStateFullscreen"
  need "17b mine sidebar pad by orientation (ui3)" "smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController.smali" "mineContentPadDp"
  need "17c live home portrait 3-col (ui3)" "smali_classes4/com/bilibili/bililive/videoliveplayer/ui/live/home/LiveHomeFragment.smali" "HDUiOrientationHelper;->isPortrait"
  need "17d bangumi portrait offsets (ui3+ui8)" 'smali_classes8/com/bilibili/ogv/operation/modular/base/BangumiBaseModularFragmentV4$f.smali' "isPortraitApp"
  need "18 Grid span clamp (ui7)" "smali/androidx/recyclerview/widget/GridLayoutManager.smali" "hdclamp_getSpanSize"
  need "19 dynamic rebind (ui9)" "smali_classes5/com/bilibili/bplus/followinglist/home/DynamicHomeTabFragment.smali" "HDResponsiveUi;->bindDynamic"
  need "20 unlock landscape orientation (ui3)" "AndroidManifest.xml" "screenOrientation=\"fullUser\""
  need "21 rotation configChanges (ui3)" "AndroidManifest.xml" "uiMode|orientation|screenSize"
  need "21b comment picture icon force show (ui13)" "smali_classes23/com/bilibili/app/comment3/input/e.smali" "hdUi13ForcePicIcon"
  need "21c comment image uploader fallback (ui15)" "smali_classes23/com/bilibili/app/comm/opus/lightpublish/page/comment/reducer/CommentSubmitReducerKt.smali" "HDCommentImageUploader"
  need "21d picture comment request identity (ui15)" "smali_classes8/com/bilibili/okretro/interceptor/DefaultRequestInterceptor.smali" "hdUi15PicIdentity"
  if grep -qF "hdUi26RevertAnim" "scripts/java/com/bilibili/ship/theseus/hd/detail/HDPanelAnimator.java" 2>/dev/null && grep -qF "DURATION_MS = 280L" "scripts/java/com/bilibili/ship/theseus/hd/detail/HDPanelAnimator.java" && ! grep -qF "native switch ok" "scripts/java/com/bilibili/ship/theseus/hd/detail/HDPanelAnimator.java"; then echo "  ok   21e panel translationX drawer restored (ui26 revert)"; else echo "  MISS 21e panel translationX drawer restored (ui26 revert)" >&2; FAIL=1; fi
  if grep -qF "hdWinH * 0.8f" "scripts/java/tv/danmaku/bilibilihd/ui/HDIntroSwipeHelper.java" 2>/dev/null; then echo "  ok   21f bottom 1/5 seek zone (ui17)"; else echo "  MISS 21f bottom 1/5 seek zone (ui17)" >&2; FAIL=1; fi
  need "21g portrait height drag safe touch hook (ui18)" "smali_classes9/com/bilibili/ship/theseus/hd/detail/HDUnitedBizDetailsActivity.smali" "if-nez v0, :cond_ui19_drag_consumed"
  if grep -qF "hdUi20FullscreenLp" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java" 2>/dev/null; then echo "  ok   21h fullscreen viewport fill (ui20)"; else echo "  MISS 21h fullscreen viewport fill (ui20)" >&2; FAIL=1; fi
  if grep -qF "hdUi21SmoothHeightDrag" "scripts/java/tv/danmaku/bilibilihd/ui/HDVideoHeightDragHelper.java" 2>/dev/null; then echo "  ok   21i smooth slop-deferred height drag (ui21)"; else echo "  MISS 21i smooth height drag (ui21)" >&2; FAIL=1; fi
  if grep -qF "hdUi22ContentFollowDivider" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java" 2>/dev/null; then echo "  ok   21j content follows divider & screen bottom (ui22)"; else echo "  MISS 21j content follow divider (ui22)" >&2; FAIL=1; fi
  if grep -qF "hdUi24OrientSync" "scripts/java/tv/danmaku/bilibilihd/ui/HDResponsiveUi.java" 2>/dev/null && grep -qF "isInOrientationTransition" "scripts/java/tv/danmaku/bilibilihd/ui/HDResponsiveUi.java"; then echo "  ok   21k orientation state sync guard (ui24)"; else echo "  MISS 21k orientation sync (ui24)" >&2; FAIL=1; fi
  if grep -qF "hdUi26RevertAnim" "scripts/java/tv/danmaku/bilibilihd/ui/HDIntroSwipeHelper.java" 2>/dev/null && grep -qF "slop = 32f * density" "scripts/java/tv/danmaku/bilibilihd/ui/HDIntroSwipeHelper.java" && ! grep -qF "hdUi25FollowDrag" "scripts/java/tv/danmaku/bilibilihd/ui/HDIntroSwipeHelper.java"; then echo "  ok   21l initial 32dp panel swipe restored (ui26 revert)"; else echo "  MISS 21l initial panel swipe (ui26 revert)" >&2; FAIL=1; fi
  if grep -qF "hdUi26RevertAnim" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java" 2>/dev/null && ! grep -qF "interceptFullscreenClick" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java" && ! grep -qF "restorePanelLayoutAfterFullscreen" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java"; then echo "  ok   21m initial panel swipe flow restored (ui26 revert)"; else echo "  MISS 21m initial panel swipe flow (ui26 revert)" >&2; FAIL=1; fi
  need "39a keyboard shortcuts detail hook (ui39)" "smali_classes9/com/bilibili/ship/theseus/hd/detail/HDUnitedBizDetailsActivity.smali" "HDKeyboardShortcutHelper;->dispatchKeyEvent"
  need "39b keyboard shortcuts bangumi hook (ui39)" "smali_classes25/com/bilibili/bangumi/ui/page/detail/BangumiDetailActivityV3.smali" "HDKeyboardShortcutHelper;->dispatchKeyEvent"
  need "39c keyboard shortcuts playlist hook (ui39)" "smali_classes9/com/bilibili/ship/theseus/playlist/HDUnitedPlaylistActivity.smali" "HDKeyboardShortcutHelper;->dispatchKeyEvent"
  need "39g playlist touch gesture hook (ui39b)" "smali_classes9/com/bilibili/ship/theseus/playlist/HDUnitedPlaylistActivity.smali" "HDIntroSwipeHelper;->onTouch"
  if grep -qF "hdUi39Keys" scripts/java/tv/danmaku/bilibilihd/ui/HDKeyboardShortcutHelper.java; then echo "  ok   39d keyboard helper java (ui39)"; else echo "  MISS 39d keyboard helper java (ui39)" >&2; FAIL=1; fi
  if grep -qF "hdUi39MidSplit" scripts/java/tv/danmaku/bilibilihd/ui/HDIntroSwipeHelper.java; then echo "  ok   39e mid-split swipe helper java (ui39)"; else echo "  MISS 39e mid-split swipe helper java (ui39)" >&2; FAIL=1; fi
  if grep -qF "HDKeyboardShortcutHelper.seekBy" scripts/java/tv/danmaku/bilibilihd/ui/HDIntroSwipeHelper.java; then echo "  ok   39f mid-split rewind calls seekBy (ui39)"; else echo "  MISS 39f mid-split rewind calls seekBy (ui39)" >&2; FAIL=1; fi
  HEX="$(od -An -tx1 -j 36256 -N 8 "$T/lib/arm64-v8a/libbili.so" | tr -d ' \n')"
  if [ "$HEX" = "00008052c0035fd6" ]; then echo "  ok   22 libbili.so anti-exit bytes"; else echo "  MISS 22 libbili.so bytes (got ${HEX})" >&2; FAIL=1; fi
  for d in orig_ui2_backup orig_ui3_backup; do
    if [ -d "work/$d" ]; then echo "  ok   23 backup dir work/$d"; else echo "  MISS backup dir work/$d" >&2; FAIL=1; fi
  done
  need "24 settings switch-login click hook (ui29)" "smali_classes16/cz2/p0.smali" "HDAccountSwitchHelper;->settingsClick"
  need "25 settings switch-login label (ui29)" "res/layout/bili_app_layout_preference_logout.xml" "@string/hd_pref_title_switch_login"
  if grep -qF "hdUi27NestedPageOnTop" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java" 2>/dev/null && grep -qF "addSlotsBelowNestedPage" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java"; then echo "  ok   26 portrait nested page above intro/comment slots (ui27)"; else echo "  MISS 26 portrait nested page z-order (ui27 lost from HDPlayerPortraitHelper.java?)" >&2; FAIL=1; fi
  need "27 night follow-system default true (ui30)" "smali_classes23/com/bilibili/app/preferences/settings2/a\$d.smali" "hdUi30DefaultFollowSystem"
  need "28 night follow-system migration default (ui30)" "smali_classes23/com/bilibili/app/comm/list/common/migration/c\$c.smali" "hdUi30DefaultFollowSystem"
  need "29 follow-system reads local prefs (ui30)" "smali_classes7/com/bilibili/lib/ui/util/MultipleThemeUtils.smali" "HDNightModeHelper;->isFollowSystem"
  need "30 follow-system writes remembered (ui30)" "smali_classes23/com/bilibili/app/preferences/activity/DarkModeSettingActivity.smali" "HDNightModeHelper;->rememberFollowSystem"
  need "31 night splash drawable (ui30)" "res/drawable-night/layerlist_splash.xml" "#17181a"
  need "31b splash pages night bg (ui30)" "res/layout/bili_layout_fragment_splash_mod_download.xml" "hdUi30NightSplashBg"
  need "32 mine toggle hugs sidebar card (ui31)" "res/layout/bili_app_fragment_hd_mine.xml" "hdUi31ChipOnCardEdge"
  need "33 portrait mine content pad 244dp (ui31)" "smali_classes16/tv/danmaku/bilibilihd/ui/HDUiOrientationHelper.smali" "hdUi31CompactMinePad"
  need "34 mine expand pad dynamic (ui32)" "smali_classes16/tv/danmaku/bilibilihd/ui/main/mine/HdMineSidebarController.smali" "hdUi32DynamicMinePad"
  need "35 hot cover shrink dimen (ui32)" "res/values/dimens.xml" "hdUi32HotCoverShrink"
  if grep -qF "hdUi32MinePadPx" "scripts/java/tv/danmaku/bilibilihd/ui/HDResponsiveUi.java" && grep -qF "public static int minePadPx(Context context)" "scripts/java/tv/danmaku/bilibilihd/ui/HDResponsiveUi.java" && ! grep -qF "280f" "scripts/java/tv/danmaku/bilibilihd/ui/HDResponsiveUi.java"; then echo "  ok   36 responsive mine pad helper (ui32)"; else echo "  MISS 36 responsive mine pad helper (ui32)" >&2; FAIL=1; fi
  need "37 fullscreen widget drawer icon/click hooks (ui33)" "smali_classes23/com/bilibili/app/gemini/player/widget/story/GeminiPlayerFullscreenWidget.smali" "hdUi33DrawerFullscreenIcon"
  if grep -qF "hdUi33DrawerFullscreenIcon" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java" && grep -qF "onDrawerFullscreenButtonClick" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java" && grep -qF "onDrawerPanelState" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java"; then echo "  ok   38 drawer pseudo-fullscreen icon/click helper (ui33)"; else echo "  MISS 38 drawer pseudo-fullscreen icon/click helper (ui33)" >&2; FAIL=1; fi
  if grep -qF "hdUi33DrawerFullscreenIcon" "scripts/java/com/bilibili/ship/theseus/hd/detail/HDPanelAnimator.java" && grep -qF "isCollapsingDrawer" "scripts/java/com/bilibili/ship/theseus/hd/detail/HDPanelAnimator.java"; then echo "  ok   39 panel drawer state syncs button icon (ui33)"; else echo "  MISS 39 panel drawer state syncs button icon (ui33)" >&2; FAIL=1; fi
  if grep -qF "hdUi34NoWeightMeasure" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java" && grep -qF "slotHalf" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java" && ! grep -qF "LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 0.5f)" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java"; then echo "  ok   40 portrait slots fixed pixel width, no weight measure (ui34)"; else echo "  MISS 40 portrait slots fixed width (ui34: OGV portrait crash if weights come back)" >&2; FAIL=1; fi
  if grep -qF "hdUi35RememberQn" "$T/smali_classes10/com/bilibili/ship/theseus/united/player/QualityStrategyProvider.smali" && grep -qF "hdUi35InitialQn" "$T/smali_classes10/com/bilibili/ship/theseus/united/player/QualityStrategyProvider.smali" && grep -qF "applyInitialCap" "scripts/java/tv/danmaku/bilibilihd/ui/HDQualityPreference.java"; then echo "  ok   41 remember user quality for new videos (ui35)"; else echo "  MISS 41 remember user quality for new videos (ui35)" >&2; FAIL=1; fi
  if grep -qF "hdUi36DrawerQualitySwitch" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java" && grep -qF "HDDrawerQualityHelper.sync(a, true)" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java" && grep -qF "HDDrawerQualityHelper.sync(activity, true)" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java" && grep -qF "HDDrawerQualityHelper.sync(fsAct, false)" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java" && grep -qF "hdUi36DrawerQualitySwitch" "scripts/java/tv/danmaku/bilibilihd/ui/HDDrawerQualityHelper.java"; then echo "  ok   42 landscape half-screen quality switch (ui36)"; else echo "  MISS 42 landscape half-screen quality switch (ui36)" >&2; FAIL=1; fi
  if grep -qF "hdUi37SearchColumnTab" "$T/smali_classes9/com/bilibili/search/result/BiliMainSearchResultFragment.smali" && grep -qF "HDSearchColumnTabHelper;->ensureColumnTab" "$T/smali_classes9/com/bilibili/search/result/BiliMainSearchResultFragment.smali" && grep -qF "hdUi37SearchColumnTab" "scripts/java/tv/danmaku/bilibilihd/ui/HDSearchColumnTabHelper.java"; then echo "  ok   43 search results column tab restored (ui37)"; else echo "  MISS 43 search results column tab restored (ui37)" >&2; FAIL=1; fi
  if grep -qF "hdUi38StoryMode" "$T/smali_classes9/com/bilibili/ship/theseus/hd/detail/HDUnitedBizDetailsActivity.smali" && grep -qF "HDStoryModeHelper;->onTouch" "$T/smali_classes9/com/bilibili/ship/theseus/hd/detail/HDUnitedBizDetailsActivity.smali" && grep -qF "HDStoryModeHelper;->onBackPressed" "$T/smali_classes9/com/bilibili/ship/theseus/hd/detail/HDUnitedBizDetailsActivity.smali" && grep -qF "hdUi38StoryMode" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java" && grep -qF "onApplyStory" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java" && grep -qF "hdStoryApplyLayout" "scripts/java/tv/danmaku/bilibilihd/ui/HDPlayerPortraitHelper.java" && grep -qF "hdStorySetScreenState" "scripts/java/com/bilibili/ship/theseus/hd/detail/HDPanelAnimator.java" && grep -qF "class HDStoryModeHelper" "scripts/java/tv/danmaku/bilibilihd/ui/HDStoryModeHelper.java" && [ -f "$T/res/anim/hd_story_in_bottom.xml" ] && grep -qF "HDStoryEntryView" "$T/res/layout/theseus_hd_controller_half_screen.xml" && grep -qF "HDStoryEntryView" "scripts/java/tv/danmaku/bilibilihd/ui/HDStoryModeHelper.java" && grep -qF "lockStoryOrientation" "scripts/java/tv/danmaku/bilibilihd/ui/HDStoryModeHelper.java" && [ -f "scripts/java/tv/danmaku/bilibilihd/ui/HDStoryEntryView.java" ]; then echo "  ok   44 portrait story mode entry icon + swipe/back/orientation hooks (ui38)"; else echo "  MISS 44 portrait story mode (ui38)" >&2; FAIL=1; fi
  if [ "$FAIL" != "0" ] && [ "$IS_FULLY_PATCHED" != "1" ]; then die "Marker verification failed after applying patches. Re-run cleanly with REDECODE=1"; fi
  echo "[repro] All markers OK"
  if [ "$FAIL" != "0" ] && [ "$IS_FULLY_PATCHED" = "1" ]; then
    die "Existing work/apktool-out failed marker verification (partially patched or modified). Re-run with REDECODE=1 to rebuild cleanly from the original APK."
  fi
fi

if [ "${SKIP_BUILD:-0}" = "1" ]; then echo "[repro] SKIP_BUILD=1: patching done, build skipped"; exit 0; fi
echo "== [5/5] Rebuild + align + sign =="
bash scripts/build_apk.sh
OUT="$ROOT/out/iBiliPlayer-bilibili-blue-signed.apk"
[ -f "$OUT" ] || die "Build finished but APK missing: $OUT"
if [ -f "$ROOT/scripts/verify_apk.sh" ]; then bash "$ROOT/scripts/verify_apk.sh" "$OUT"; fi
echo "[repro] Output APK: $OUT"
echo "[repro] Size: $(wc -c < "$OUT" | tr -d ' ') bytes; MD5: $(md5_of "$OUT") (varies per build; markers + signature are authoritative)"
echo "[repro] DONE. Install (uninstall official build first): adb uninstall tv.danmaku.bilibilihd && adb install \"$OUT\""
