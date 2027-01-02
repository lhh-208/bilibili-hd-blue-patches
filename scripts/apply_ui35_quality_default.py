#!/usr/bin/env python3
"""ui35 - make a new video start with the quality the user picked last time.

Root cause (verified on device with runtime probes):
  The Theseus unified player builds its initial quality from
  QualityStrategyProvider.f(BiliAccounts), which reads the cloud config
  "player.unite_login_qn" and falls back to a hard coded Q720P (64) when that
  config is missing.  The quality the user picks in the player menu is stored
  locally ("pref_player_mediaSource_quality_wifi_key") and only applied when
  the page switches to landscape fullscreen, so every new video starts at 720P
  even though the user selected 4K.

Fix: when the user picked an explicit quality (auto quality switch is off) and
that local preference is valid, use it as the initial quality.  Everything else
(auto mode, unlogin fallback, server side caps) keeps its original behaviour.

Usage: python3 scripts/apply_ui35_quality_default.py [--revert]
"""
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "work", "apktool-out")
BK = os.path.join(ROOT, "work", "orig_ui35_backup")
QSP = os.path.join(OUT, "smali_classes10", "com", "bilibili", "ship", "theseus",
                    "united", "player", "QualityStrategyProvider.smali")
MARK = "# hdUi35RememberQn"
MARK2 = "# hdUi35InitialQn"
HELPER = "Lcom/bilibili/playerbizcommon/utils/PlayerSettingHelper;"


def backup():
    os.makedirs(BK, exist_ok=True)
    dst = os.path.join(BK, "QualityStrategyProvider.smali")
    if not os.path.exists(dst):
        shutil.copy2(QSP, dst)


def revert():
    src = os.path.join(BK, "QualityStrategyProvider.smali")
    if os.path.exists(src):
        shutil.copy2(src, QSP)
        print("reverted", QSP)
    else:
        print("no backup for", QSP)


def apply():
    backup()
    lines = open(QSP, encoding="utf-8").read().split("\n")
    if any(MARK in l for l in lines):
        print("already applied")
        return

    start = end = None
    for i, ln in enumerate(lines):
        if ln.startswith(".method ") and "private final f(Lcom/bilibili/lib/accounts/BiliAccounts;)I" in ln:
            for j in range(i + 1, len(lines)):
                if lines[j].strip() == ".end method":
                    start, end = i, j
                    break
            break
    if start is None:
        raise SystemExit("f(BiliAccounts) method not found")

    idx = None
    for k in range(end - 1, start, -1):
        if lines[k].strip() == "return p1":
            idx = k
            break
    if idx is None:
        raise SystemExit("return p1 not found in f()")

    block = [
        "    " + MARK,
        "    invoke-static {}, " + HELPER + "->isQualityAutoSwitch()Z",
        "    move-result v0",
        "    if-nez v0, :hdUi35_keep",
        "    sget-object v0, " + HELPER + "->INSTANCE:" + HELPER,
        "    invoke-virtual {v0}, " + HELPER + "->getSettingsQuality()I",
        "    move-result v0",
        "    if-lez v0, :hdUi35_keep",
        "    move p1, v0",
        "    :hdUi35_keep",
    ]
    lines[idx:idx] = block
    open(QSP, "w", encoding="utf-8").write("\n".join(lines))
    print("applied ui35 quality default ->", QSP)

    # part 2: the per item "running quality" (server side, e.g. 720P in half screen)
    # must not cap the initial quality once the user picked one explicitly.
    lines = open(QSP, encoding="utf-8").read().split("\n")
    if any(MARK2 in l for l in lines):
        print("part 2 already applied")
        return
    start = end = None
    for i, ln in enumerate(lines):
        if ln.startswith(".method ") and "private final k(Lkotlinx/coroutines/CoroutineScope;" in ln:
            for j in range(i + 1, len(lines)):
                if lines[j].strip() == ".end method":
                    start, end = i, j
                    break
            break
    if start is None:
        raise SystemExit("k() method not found")
    idx = None
    for k in range(start, end):
        if lines[k].strip() == "move-result v5":
            idx = k
            break
    if idx is None:
        raise SystemExit("k(): move-result v5 not found")
    block2 = [
        "    " + MARK2,
        "    invoke-static {v2}, Ltv/danmaku/bilibilihd/ui/HDQualityPreference;->applyInitialCap(I)I",
        "    move-result v2",
    ]
    lines[idx + 1:idx + 1] = block2
    open(QSP, "w", encoding="utf-8").write("\n".join(lines))
    print("applied ui35 initial quality cap ->", QSP)


if __name__ == "__main__":
    if "--revert" in sys.argv:
        revert()
    else:
        apply()
