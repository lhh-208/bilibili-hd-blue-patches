#!/usr/bin/env bash
# Rebuild, inject Java helper dex, align and sign the modified APK.
# Usage: bash scripts/build_apk.sh
# Optional env overrides:
#   ANDROID_SDK_ROOT / ANDROID_HOME   Android SDK root (default: ~/Library/Android/sdk, ~/Android/Sdk)
#   BUILD_TOOLS_DIR                   build-tools directory (default: 36.1.0 or newest installed)
#   JAVAC                             javac binary (default: JAVA_HOME/bin/javac, JDK 17 or PATH)
#   ANDROID_JAR                       android.jar path (default: platforms/android-36|35|newest)
#   APKTOOL_JAR                       apktool jar path (default: tools/apktool_3.0.3.jar)
#   KEYSTORE                          signing keystore path (default: tools/mod.keystore, auto-created)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

APKTOOL_JAR="${APKTOOL_JAR:-$ROOT/tools/apktool_3.0.3.jar}"
OUT="$ROOT/out/iBiliPlayer-bilibili-blue"
APK="$OUT-signed.apk"
UNSIGNED="$OUT-unsigned.apk"

SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
if [ -z "$SDK_ROOT" ] || [ ! -d "$SDK_ROOT" ]; then
  for cand in "$HOME/Library/Android/sdk" "$HOME/Android/Sdk" "$HOME/AppData/Local/Android/Sdk"; do
    if [ -d "$cand" ]; then SDK_ROOT="$cand"; break; fi
  done
fi

BT="${BUILD_TOOLS_DIR:-}"
if [ -z "$BT" ]; then
  if [ -n "$SDK_ROOT" ] && [ -d "$SDK_ROOT/build-tools" ]; then
    if [ -f "$SDK_ROOT/build-tools/36.1.0/d8" ]; then
      BT="$SDK_ROOT/build-tools/36.1.0"
    else
      BT="$(ls -d "$SDK_ROOT/build-tools/"*/ 2>/dev/null | sort -V | tail -1 || true)"
      BT="${BT%/}"
    fi
  fi
fi
if [ -z "$BT" ] || [ ! -d "$BT" ]; then
  echo "ERROR: Android build-tools not found. Set ANDROID_SDK_ROOT or BUILD_TOOLS_DIR, e.g.:" >&2
  echo "  sdkmanager \"build-tools;36.1.0\" \"platforms;android-36\"" >&2
  exit 1
fi

D8="$BT/d8"; [ -f "$D8" ] || D8="$BT/d8.bat"
ZIPALIGN="$BT/zipalign"; [ -f "$ZIPALIGN" ] || ZIPALIGN="$BT/zipalign.exe"
APKSIGNER="$BT/apksigner"; [ -f "$APKSIGNER" ] || APKSIGNER="$BT/apksigner.bat"
for tool in "$D8" "$ZIPALIGN" "$APKSIGNER"; do
  [ -f "$tool" ] || { echo "ERROR: missing $tool" >&2; exit 1; }
done

ANDROID_JAR="${ANDROID_JAR:-}"
if [ -z "$ANDROID_JAR" ]; then
  for ver in android-36 android-35; do
    cand="$SDK_ROOT/platforms/$ver/android.jar"
    if [ -f "$cand" ]; then ANDROID_JAR="$cand"; break; fi
  done
  if [ -z "$ANDROID_JAR" ] && [ -n "$SDK_ROOT" ]; then
    ANDROID_JAR="$(ls -d "$SDK_ROOT/platforms/android-"*/android.jar 2>/dev/null | sort -V | tail -1 || true)"
  fi
fi
if [ -z "$ANDROID_JAR" ] || [ ! -f "$ANDROID_JAR" ]; then
  echo "ERROR: android.jar not found; set ANDROID_SDK_ROOT or ANDROID_JAR" >&2
  exit 1
fi

if [ -z "${JAVAC:-}" ]; then
  if [ -n "${JAVA_HOME:-}" ] && [ -x "$JAVA_HOME/bin/javac" ]; then JAVAC="$JAVA_HOME/bin/javac"
  elif [ -x /opt/homebrew/opt/openjdk@17/bin/javac ]; then JAVAC=/opt/homebrew/opt/openjdk@17/bin/javac
  else JAVAC=javac; fi
fi

KEYSTORE="${KEYSTORE:-$ROOT/tools/mod.keystore}"
if [ ! -f "$KEYSTORE" ]; then
  mkdir -p "$(dirname "$KEYSTORE")"
  KEYTOOL="keytool"
  if [ -n "${JAVA_HOME:-}" ] && [ -x "$JAVA_HOME/bin/keytool" ]; then KEYTOOL="$JAVA_HOME/bin/keytool"; fi
  echo "[build] Generating local signing keystore -> $KEYSTORE (alias bilibili-mod, pass android)"
  "$KEYTOOL" -genkeypair -v -keystore "$KEYSTORE" -storepass android -keypass android \
    -alias bilibili-mod -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=BiliBili HD Blue Local Build, OU=Local, O=Local" >/dev/null 2>&1
fi

if [ ! -f "$APKTOOL_JAR" ]; then
  echo "ERROR: apktool jar not found: $APKTOOL_JAR" >&2
  echo "Run: bash scripts/fetch_apktool.sh  (downloads official apktool 3.0.3 release)" >&2
  exit 1
fi
echo "[build] apktool b ... ($APKTOOL_JAR)"
java -Xmx6g -jar "$APKTOOL_JAR" b work/apktool-out -o "$UNSIGNED"

JAVA_SRC="scripts/java"
if [ -d "$JAVA_SRC" ] && [ -n "$(find "$JAVA_SRC" -name '*.java' -print -quit)" ]; then
  RBUILD="work/java-build"
  rm -rf "$RBUILD"
  mkdir -p "$RBUILD/classes" "$RBUILD/dex"
  find "$JAVA_SRC" -name '*.java' > "$RBUILD/sources.txt"
  "$JAVAC" -encoding UTF-8 -source 8 -target 8 -Xlint:-options \
    -classpath "$ANDROID_JAR" -d "$RBUILD/classes" "@$RBUILD/sources.txt"
  find "$RBUILD/classes" -name '*.class' > "$RBUILD/classes.txt"
  # shellcheck disable=SC2046
  "$D8" --min-api 21 --lib "$ANDROID_JAR" --output "$RBUILD/dex" $(cat "$RBUILD/classes.txt")
  MAX_DEX=1
  for entry in $(unzip -Z1 "$UNSIGNED" | grep -E '^classes([0-9]+)?\.dex$' || true); do
    n=1
    if [ "$entry" != "classes.dex" ]; then n="${entry#classes}"; n="${n%.dex}"; fi
    if [ "$n" -gt "$MAX_DEX" ]; then MAX_DEX="$n"; fi
  done
  NEXT_DEX="classes$((MAX_DEX + 1)).dex"
  cp "$RBUILD/dex/classes.dex" "$RBUILD/dex/$NEXT_DEX"
  if command -v zip >/dev/null 2>&1; then
    (cd "$RBUILD/dex" && zip -q -j "$UNSIGNED" "$NEXT_DEX")
  else
    "${PYTHON:-${PILLOW_PYTHON:-python3}}" - "$UNSIGNED" "$RBUILD/dex/$NEXT_DEX" "$NEXT_DEX" <<'PY'
import sys, zipfile
apk, dex, name = sys.argv[1:4]
with zipfile.ZipFile(apk, 'a', compression=zipfile.ZIP_DEFLATED) as z:
    z.write(dex, arcname=name)
PY
  fi
  echo "Injected extra Java dex: $NEXT_DEX"
fi

"$ZIPALIGN" -f -p 4 "$UNSIGNED" "$OUT-aligned.apk"
"$APKSIGNER" sign --ks "$KEYSTORE" --ks-pass pass:android --key-pass pass:android \
  --ks-key-alias bilibili-mod --out "$APK" "$OUT-aligned.apk"
"$APKSIGNER" verify --verbose "$APK" | sed -n '1,8p'
if md5 -q "$APK" >/dev/null 2>&1; then md5 "$APK"; else md5sum "$APK"; fi
