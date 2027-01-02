#!/usr/bin/env python3
"""hdUi39Keys: inject dispatchKeyEvent hooks into HD playback Activities (keyboard shortcuts)."""
import os
import re
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = os.path.join(ROOT, "work", "apktool-out")

TARGETS = [
    "smali_classes9/com/bilibili/ship/theseus/hd/detail/HDUnitedBizDetailsActivity.smali",
    "smali_classes25/com/bilibili/bangumi/ui/page/detail/BangumiDetailActivityV3.smali",
    # offline/downloaded videos play inside this activity, which had no hook
    "smali_classes9/com/bilibili/ship/theseus/playlist/HDUnitedPlaylistActivity.smali",
]

# classes24.dex is at its 65535 method-reference limit; moving this single class into
# a fresh smali_classes25 dex keeps the added hook from overflowing the dex index.
# (ui26 revert note: this runs after apply_ui26_fixes.py, which only rewrites java templates.)
RELOCATE = (
    "smali_classes24/com/bilibili/bangumi/ui/page/detail/BangumiDetailActivityV3.smali",
    "smali_classes25/com/bilibili/bangumi/ui/page/detail/BangumiDetailActivityV3.smali",
)


def patch(path):
    if not os.path.isfile(path):
        print("  SKIP missing:", path)
        return False
    text = open(path, encoding="utf-8").read()
    if "HDKeyboardShortcutHelper;->dispatchKeyEvent" in text:
        print("  SKIP already patched:", os.path.basename(path))
        return False
    m = re.search(r"^\.super\s+(L[^;]+;)", text, re.M)
    if not m:
        raise RuntimeError("no .super in " + path)
    sup = m.group(1)
    method = """
# hdUi39Keys: Bluetooth keyboard shortcuts (F fullscreen / D danmaku / DPAD volume+seek)
.method public dispatchKeyEvent(Landroid/view/KeyEvent;)Z
    .locals 1
    .param p1, "event"    # Landroid/view/KeyEvent;

    invoke-static {p0, p1}, Ltv/danmaku/bilibilihd/ui/HDKeyboardShortcutHelper;->dispatchKeyEvent(Landroid/app/Activity;Landroid/view/KeyEvent;)Z

    move-result v0

    if-eqz v0, :cond_hdUi39_super

    const/4 v0, 0x1

    return v0

    :cond_hdUi39_super
    invoke-super {p0, p1}, %s->dispatchKeyEvent(Landroid/view/KeyEvent;)Z

    move-result v0

    return v0
.end method
""" % sup
    if not text.endswith("\n"):
        text += "\n"
    open(path, "w", encoding="utf-8", newline="\n").write(text + method)
    print("  PATCH", os.path.basename(path), "super=", sup)
    return True


def fixup(path):
    """Fix the inverted-consumption bug of the first ui34 build: helper returning false
    used to consume every key (BACK included) so the nav-bar back key stopped working.
    Rebuild the whole injected method with correct branch semantics."""
    if not os.path.isfile(path):
        return False
    text = open(path, encoding="utf-8").read()
    if ":cond_hdUi39_super" in text:
        print("  SKIP fixup ok:", os.path.basename(path))
        return False
    m = re.search(r"invoke-super \{p0, p1\}, (L[^;]+;)->dispatchKeyEvent\(Landroid/view/KeyEvent;\)Z", text)
    if not m:
        raise RuntimeError("no injected dispatchKeyEvent super in " + path)
    start = text.find(".method public dispatchKeyEvent(Landroid/view/KeyEvent;)Z")
    if start < 0:
        raise RuntimeError("no injected dispatchKeyEvent method in " + path)
    end = text.find(".end method", start)
    if end < 0:
        raise RuntimeError("unterminated method in " + path)
    end += len(".end method")
    comment = "# hdUi39Keys: Bluetooth keyboard shortcuts (F fullscreen / D danmaku / DPAD volume+seek)"
    new = (comment + "\n" + (""".method public dispatchKeyEvent(Landroid/view/KeyEvent;)Z
    .locals 1
    .param p1, "event"    # Landroid/view/KeyEvent;

    invoke-static {p0, p1}, Ltv/danmaku/bilibilihd/ui/HDKeyboardShortcutHelper;->dispatchKeyEvent(Landroid/app/Activity;Landroid/view/KeyEvent;)Z

    move-result v0

    if-eqz v0, :cond_hdUi39_super

    const/4 v0, 0x1

    return v0

    :cond_hdUi39_super
    invoke-super {p0, p1}, %s->dispatchKeyEvent(Landroid/view/KeyEvent;)Z

    move-result v0

    return v0
.end method""" % m.group(1)))
    text = text[:start] + new + text[end:]
    open(path, "w", encoding="utf-8", newline="\n").write(text)
    print("  FIXUP back-key consumption:", os.path.basename(path), "super=", m.group(1))
    return True


def main():
    src, dst = RELOCATE
    src_p, dst_p = os.path.join(T, src), os.path.join(T, dst)
    if os.path.isfile(src_p):
        os.makedirs(os.path.dirname(dst_p), exist_ok=True)
        shutil.move(src_p, dst_p)
        print("  RELOCATE", src, "->", dst)
    for rel in TARGETS:
        p = os.path.join(T, rel)
        if os.path.isfile(p) and ":cond_hdUi39_super" not in open(p, encoding="utf-8").read() \
                and "HDKeyboardShortcutHelper;->dispatchKeyEvent" in open(p, encoding="utf-8").read():
            fixup(p)  # already patched with the old inverted logic
        else:
            patch(p)
    helper = os.path.join(ROOT, "scripts", "java", "tv", "danmaku", "bilibilihd", "ui", "HDKeyboardShortcutHelper.java")
    assert os.path.isfile(helper), "missing helper: " + helper
    print("  OK helper:", helper)


if __name__ == "__main__":
    main()
