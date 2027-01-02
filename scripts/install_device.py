#!/usr/bin/env python3
"""Install an APK on the connected Android device, auto-confirming the vendor dialogs.

Huawei/Honor (MagicOS) always shows a confirmation UI for adb installs of self-signed
apps: "来历不明的应用…" -> "已了解此应用未经荣耀应用市场检测…" (checkbox) -> "继续安装"
-> "允许本次安装" -> "完成".  The ROM exposes no developer option to disable it, so this
script drives the system dialogs by their on-screen text and prints the adb result.

Usage:
  python3 scripts/install_device.py out/iBiliPlayer-bilibili-blue-signed.apk
  ADB_SERIAL=A3FEUN3C22G00382 python3 scripts/install_device.py <apk> [--timeout=150]

Never taps "安装新版本" (that opens the app store) or "取消".
"""
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

PRIORITY = ["checkbox", "继续安装", "允许本次安装", "继续", "完成"]


def adb(args, serial=None, timeout=45):
    cmd = [os.environ.get("ADB", "adb")]
    if serial:
        cmd += ["-s", serial]
    cmd += args
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None


def dump_ui(serial):
    remote = "/sdcard/_hd_install_ui.xml"
    r = adb(["shell", "uiautomator", "dump", remote], serial)
    if r is None or r.returncode != 0:
        return None
    xml = adb(["shell", "cat", remote], serial)
    if xml is None or not xml.stdout.strip().startswith("<"):
        return None
    try:
        return ET.fromstring(xml.stdout)
    except Exception:
        return None


def center(bounds):
    m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds or "")
    if not m:
        return None
    x1, y1, x2, y2 = (int(v) for v in m.groups())
    return (x1 + x2) // 2, (y1 + y2) // 2


def find_actions(root):
    found = {}
    for node in root.iter("node"):
        text = (node.get("text") or "").strip()
        desc = (node.get("content-desc") or "").strip()
        pos = center(node.get("bounds"))
        if not pos:
            continue
        cls = node.get("class") or ""
        if node.get("checkable") == "true" and node.get("checked") == "false" \
                and "checkbox" in cls.lower():
            found.setdefault("checkbox", pos)
            continue
        for want in PRIORITY:
            if want != "checkbox" and (text == want or desc == want):
                found.setdefault(want, pos)
                break
    return found


def main():
    argv = sys.argv[1:]
    timeout = 150
    apks = []
    for a in argv:
        if a.startswith("--timeout"):
            timeout = int(a.split("=", 1)[1]) if "=" in a else timeout
        elif not a.startswith("--"):
            apks.append(a)
    if not apks:
        print(__doc__)
        return 2
    apk = os.path.abspath(apks[0])
    serial = os.environ.get("ADB_SERIAL")
    adb_cmd = [os.environ.get("ADB", "adb")] + (["-s", serial] if serial else [])

    print("[install] adb install -r %s" % apk, flush=True)
    proc = subprocess.Popen(adb_cmd + ["install", "-r", apk],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    deadline = time.time() + timeout
    last_sig = None
    repeat = 0
    while time.time() < deadline:
        root = dump_ui(serial)
        actions = find_actions(root) if root is not None else {}
        sig = tuple(sorted(actions.keys()))
        if sig and sig != last_sig:
            repeat = 0
        elif sig:
            repeat += 1
        else:
            repeat = 0
        last_sig = sig
        picked = None
        for want in PRIORITY:
            if want in actions and repeat < 3:
                picked = (want, actions[want])
                break
        if picked:
            label, (x, y) = picked
            adb(["shell", "input", "tap", str(x), str(y)], serial)
            print("[install] tap %s @ (%d,%d)" % (label, x, y), flush=True)
            time.sleep(1.5)
            continue
        if proc.poll() is not None:
            break
        time.sleep(1.0)

    try:
        out = proc.communicate(timeout=30)[0] or ""
    except Exception:
        out = ""
    print(out.strip())
    ok = "Success" in out
    print("[install] result: " + ("SUCCESS" if ok else "FAILED"), flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
