#!/usr/bin/env bash
# Read-only verification of a built APK.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APK="${1:-$ROOT/out/iBiliPlayer-bilibili-blue-signed.apk}"
[ -f "$APK" ] || { echo "ERROR: APK not found: $APK" >&2; exit 1; }

SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-${HOME}/Library/Android/sdk}}"
BT="${BUILD_TOOLS_DIR:-}"
if [ -z "$BT" ] && [ -d "$SDK_ROOT/build-tools" ]; then
  BT="$(ls -d "$SDK_ROOT/build-tools/"*/ 2>/dev/null | sort -V | tail -1 || true)"
  BT="${BT%/}"
fi

echo "== 1. apksigner verify =="
if [ -n "$BT" ] && [ -x "$BT/apksigner" ]; then
  "$BT/apksigner" verify --verbose "$APK" | sed -n '1,8p'
else
  echo "SKIP (apksigner not found under $SDK_ROOT)"
fi

echo "== 2. dex count (expect 25, including classes25.dex) =="
DEX_COUNT="$(unzip -Z1 "$APK" | grep -E '^classes([0-9]+)?\.dex$' | wc -l | tr -d ' ')"
echo "dex count: $DEX_COUNT"
unzip -l "$APK" | grep 'classes25.dex' || { echo "ERROR: classes25.dex missing" >&2; exit 1; }

echo "== 3. package / version =="
if [ -n "$BT" ] && [ -x "$BT/aapt2" ]; then
  "$BT/aapt2" dump badging "$APK" | sed -n '1,2p'
fi

echo "== 4. size & md5 =="
wc -c < "$APK"
if md5 -q "$APK" >/dev/null 2>&1; then md5 -q "$APK"; else md5sum "$APK" | awk '{print $1}'; fi
echo "Note: zip timestamps/signature make MD5 vary across builds; verify by markers + signature + dex count."
