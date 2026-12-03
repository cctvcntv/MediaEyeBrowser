# -*- coding: utf-8 -*-
"""verify_p252d: 最终验收（胶囊修好后）
S1 关闭态：图标灰 + 页面英文
S2 点击开启：图标青亮 + 页面中文 + 提示气泡
S3 自动翻译：translate_on=1 & translate_auto=1 重启后不点击 → 页面自动变中文
"""
import ctypes
import ctypes.wintypes as wt
import os, subprocess, sys, time

ROOT = r"D:\AIbrower\MediaEyeBrowser"
INI = os.path.join(ROOT, "mediaeye.ini")
EXE = os.path.join(ROOT, "MediaEyeBrowser.exe")
OUT = os.path.join(ROOT, "_dev")
PAGE = "http://127.0.0.1:18461/mt_page.html"
ID_ADDR_EDIT, ID_BTN_TRANS = 2010, 5115
WM_CHAR, WM_KEYDOWN, WM_KEYUP = 0x0102, 0x0100, 0x0101

try:
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
except Exception:
    pass
u = ctypes.WinDLL("user32", use_last_error=True)


def ini_set(d):
    lines = open(INI, "rb").read().decode("utf-8", "replace").splitlines() if os.path.exists(INI) else []
    seen, out = set(), []
    for ln in lines:
        k = ln.split("=", 1)[0].strip() if "=" in ln else None
        if k in d:
            out.append("%s=%s" % (k, d[k])); seen.add(k)
        else:
            out.append(ln)
    for k, v in d.items():
        if k not in seen:
            out.append("%s=%s" % (k, v))
    open(INI, "wb").write(("\r\n".join(out) + "\r\n").encode("utf-8"))


def win(pid):
    hits = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, l):
        p = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(h):
            r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
            if r.right - r.left > 800 and r.bottom - r.top > 600:
                hits.append(h)
        return True
    u.EnumWindows(cb, 0)
    return hits[0] if hits else None


def grab(h, name):
    from PIL import ImageGrab
    u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0001 | 0x0002)
    u.SetForegroundWindow(h)
    time.sleep(0.9)
    r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
    img = ImageGrab.grab()
    full = img.crop((max(0, r.left), max(0, r.top), min(img.width, r.right), min(img.height, r.bottom)))
    full.save(os.path.join(OUT, name))
    w, hh = full.width, full.height
    tb = full.crop((max(0, w - 700), 0, w, int(hh * 0.11)))
    tb = tb.resize((tb.width * 2, tb.height * 2), 1)
    tb.save(os.path.join(OUT, name.replace(".png", "_toolbar.png")))
    print("  %s (%dx%d) + 工具栏特写" % (name, w, hh))


def launch():
    subprocess.run(["powershell", "-Command",
                    "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"],
                   capture_output=True)
    time.sleep(1.6)
    p = subprocess.Popen([EXE], cwd=ROOT)
    h = None
    for _ in range(60):
        time.sleep(0.5)
        h = win(p.pid)
        if h:
            break
    return p, h


def nav(h):
    e = u.GetDlgItem(h, ID_ADDR_EDIT)
    r = wt.RECT(); u.GetWindowRect(e, ctypes.byref(r))
    u.SetForegroundWindow(h); time.sleep(0.3)
    u.SetCursorPos((r.left + r.right) // 2, (r.top + r.bottom) // 2)
    time.sleep(0.15)
    u.mouse_event(0x0002, 0, 0, 0, 0); u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.35)
    u.keybd_event(0x11, 0, 0, 0); u.keybd_event(0x41, 0, 0, 0)
    u.keybd_event(0x41, 0, 2, 0); u.keybd_event(0x11, 0, 2, 0)
    time.sleep(0.2)
    for ch in PAGE:
        u.PostMessageW(e, WM_CHAR, ord(ch), 0); time.sleep(0.012)
    time.sleep(0.3)
    u.PostMessageW(e, WM_KEYDOWN, 0x0D, 0); u.PostMessageW(e, WM_KEYUP, 0x0D, 0)


def click(h, target):
    r = wt.RECT(); u.GetWindowRect(target, ctypes.byref(r))
    u.SetForegroundWindow(h); time.sleep(0.3)
    u.SetCursorPos((r.left + r.right) // 2, (r.top + r.bottom) // 2)
    time.sleep(0.15)
    u.mouse_event(0x0002, 0, 0, 0, 0); u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.3)


# ---------------- S1 / S2
print("== S1 关闭态")
ini_set({"default_tab": PAGE, "translate_on": "0", "translate_auto": "0"})
p, h = launch()
time.sleep(7); nav(h); time.sleep(8)
grab(h, "p252d_1_off.png")
btn = u.GetDlgItem(h, ID_BTN_TRANS)
print("  翻译按钮:", btn)
arrow = wt.RECT(); u.GetWindowRect(btn, ctypes.byref(arrow))
print("  按钮矩形:", (arrow.left, arrow.top, arrow.right, arrow.bottom))

print("== S2 点击开启")
click(h, btn)
time.sleep(14)
grab(h, "p252d_2_on.png")

# ---------------- S3 自动翻译
print("== S3 自动翻译（重启，不点击）")
ini_set({"default_tab": PAGE, "translate_on": "1", "translate_auto": "1"})
p, h = launch()
time.sleep(7); nav(h); time.sleep(16)
grab(h, "p252d_3_auto.png")
print("完成")
