#!/usr/bin/env bash
# Download official apktool 3.0.3 jar into tools/apktool_3.0.3.jar (not bundled in git).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/tools/apktool_3.0.3.jar"
URL="https://github.com/iBotPeaches/Apktool/releases/download/v3.0.3/apktool_3.0.3.jar"
mkdir -p "$ROOT/tools"
if [ -f "$DEST" ] && [ "${FORCE:-0}" != "1" ]; then
  echo "[fetch] $DEST already exists (FORCE=1 to re-download)"
  exit 0
fi
echo "[fetch] Downloading $URL -> $DEST"
if command -v curl >/dev/null 2>&1; then
  curl -fL --retry 3 -o "$DEST.tmp" "$URL"
  mv "$DEST.tmp" "$DEST"
else
  python3 - "$URL" "$DEST" <<'PY'
import sys, urllib.request
url, dest = sys.argv[1], sys.argv[2]
urllib.request.urlretrieve(url, dest + ".tmp")
PY
  mv "$DEST.tmp" "$DEST"
fi
ls -lh "$DEST"
