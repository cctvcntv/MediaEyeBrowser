# -*- coding: utf-8 -*-
"""verify_p252c: DPI 感知截图 + 图标亮暗对比 + 自动翻译验证

1) 关闭态：图标灰、页面英文
2) 点击 → 开启态：图标青色高亮、页面中文、右下角提示气泡
3) 自动翻译：ini translate_on=1 + translate_auto=1 重启 → 不点击也自动翻译
"""
import ctypes
import ctypes.wintypes as wt
import os, subprocess, sys, time, sqlite3

ROOT = r"D:\AIbrower\MediaEyeBrowser"
INI = os.path.join(ROOT, "mediaeye.ini")
EXE = os.path.join(ROOT, "MediaEyeBrowser.exe")
OUT = os.path.join(ROOT, "_dev")
PAGE = "http://127.0.0.1:18461/mt_page.html"
ID_ADDR_EDIT, ID_BTN_TRANS, BM_CLICK = 2010, 5115, 0x00F5

# 关键：先声明 DPI 感知，否则 GetWindowRect/ImageGrab 走虚拟化坐标，裁剪错位
try:
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.WinDLL("user32").SetProcessDPIAware()
    except Exception:
        pass

u = ctypes.WinDLL("user32", use_last_error=True)


def ini_set(d):
    lines = open(INI, "rb").read().decode("utf-8", "replace").splitlines() if os.path.exists(INI) else []
    seen = set(); out = []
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


def find_window(pid):
    hits = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, lp):
        p = wt.DWORD(); u.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(hwnd):
            cls = ctypes.create_unicode_buffer(128); u.GetClassNameW(hwnd, cls, 128)
            r = wt.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
            if r.right - r.left > 800 and r.bottom - r.top > 600:
                hits.append((hwnd, cls.value, r))
        return True
    u.EnumWindows(cb, 0)
    return hits


def grab(hwnd, name, crop_toolbar=False):
    from PIL import ImageGrab
    u.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002)
    u.SetForegroundWindow(hwnd)
    time.sleep(0.9)
    r = wt.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
    img = ImageGrab.grab()
    box = (max(0, r.left), max(0, r.top), min(img.width, r.right), min(img.height, r.bottom))
    full = img.crop(box)
    p1 = os.path.join(OUT, name)
    full.save(p1)
    print("  截图 %s  %dx%d" % (p1, full.width, full.height))
    if crop_toolbar:
        w, h = full.width, full.height
        # 右上角工具栏（含翻译/键鼠/保存/截图/下载图标）
        tb = full.crop((max(0, w - 620), 0, w, int(h * 0.12)))
        tb = tb.resize((tb.width * 2, tb.height * 2), 1)
        p2 = os.path.join(OUT, name.replace(".png", "_toolbar.png"))
        tb.save(p2)
        print("  工具栏特写 %s" % p2)
    return p1


def click_xy(hwnd, hwnd_target=None):
    r = wt.RECT()
    u.GetWindowRect(hwnd_target or hwnd, ctypes.byref(r))
    cx, cy = (r.left + r.right) // 2, (r.top + r.bottom) // 2
    u.SetForegroundWindow(hwnd)
    time.sleep(0.3)
    u.SetCursorPos(cx, cy)
    time.sleep(0.15)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.3)


def launch():
    subprocess.run(["powershell", "-Command",
                    "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"],
                   capture_output=True)
    time.sleep(1.6)
    proc = subprocess.Popen([EXE], cwd=ROOT)
    hwnd = None
    for _ in range(60):
        time.sleep(0.5)
        w = find_window(proc.pid)
        if w:
            hwnd = w[0][0]; break
    print("启动 PID %d hwnd %s" % (proc.pid, hwnd))
    return proc, hwnd


def main():
    # ---------- 场景 1：手动点击（关闭 → 开启）
    ini_set({"default_tab": PAGE, "translate_on": "0", "translate_auto": "0"})
    proc, hwnd = launch()
    if not hwnd:
        print("[FAIL] 无窗口"); return 2
    time.sleep(9)
    grab(hwnd, "p252c_1_off.png", crop_toolbar=True)

    btn = u.GetDlgItem(hwnd, ID_BTN_TRANS)
    print("翻译按钮:", btn)
    if not btn:
        return 3
    click_xy(hwnd, btn)
    print("→ 已点击翻译图标")
    time.sleep(13)
    grab(hwnd, "p252c_2_on.png", crop_toolbar=True)

    # ---------- 场景 2：自动翻译（重启后免点击）
    ini_set({"default_tab": PAGE, "translate_on": "1", "translate_auto": "1"})
    proc, hwnd = launch()
    if not hwnd:
        print("[FAIL] 自动翻译场景无窗口"); return 2
    print("→ 自动翻译场景：不点击任何按钮，等待…")
    time.sleep(14)
    grab(hwnd, "p252c_3_auto.png", crop_toolbar=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
