# -*- coding: utf-8 -*-
"""verify_p252b: 驱动地址栏导航到本地英文测试页 → 点击翻译图标 → 全屏截图取证

跨进程 WM_SETTEXT 对 EDIT 无效（环境限制），改用「点击地址栏 + Ctrl+A + WM_CHAR 逐字输入 + 回车」。
截图改为整屏抓取后按窗口矩形裁剪（规避 DPI 缩放导致的 bbox 偏差）。
"""
import ctypes
import ctypes.wintypes as wt
import os, subprocess, sys, time, sqlite3

ROOT = r"D:\AIbrower\MediaEyeBrowser"
EXE = os.path.join(ROOT, "MediaEyeBrowser.exe")
OUT = os.path.join(ROOT, "_dev")
PAGE = "http://127.0.0.1:18461/mt_page.html"
ID_ADDR_EDIT = 2010
ID_BTN_TRANS = 5115
WM_CHAR, WM_KEYDOWN, WM_KEYUP = 0x0102, 0x0100, 0x0101
BM_CLICK = 0x00F5

u = ctypes.WinDLL("user32", use_last_error=True)


def find_window(pid):
    hits = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, lp):
        p = wt.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(hwnd):
            cls = ctypes.create_unicode_buffer(128)
            u.GetClassNameW(hwnd, cls, 128)
            r = wt.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
            if r.right - r.left > 400 and r.bottom - r.top > 300:
                hits.append((hwnd, cls.value, r))
        return True
    u.EnumWindows(cb, 0)
    return hits


def grab(hwnd, name):
    from PIL import ImageGrab
    u.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002)
    u.SetForegroundWindow(hwnd)
    time.sleep(0.8)
    r = wt.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
    img = ImageGrab.grab()
    crop = img.crop((max(0, r.left), max(0, r.top), min(img.width, r.right), min(img.height, r.bottom)))
    p = os.path.join(OUT, name)
    crop.save(p)
    print("  截图 %s  %dx%d" % (p, crop.width, crop.height))
    return p


def type_url(hwnd, url):
    edit = u.GetDlgItem(hwnd, ID_ADDR_EDIT)
    if not edit:
        print("[FAIL] 地址栏控件不存在")
        return False
    u.SetForegroundWindow(hwnd)
    time.sleep(0.4)
    # 点击地址栏聚焦（真实鼠标：SetCursorPos + mouse_event）
    r = wt.RECT(); u.GetWindowRect(edit, ctypes.byref(r))
    cx, cy = (r.left + r.right) // 2, (r.top + r.bottom) // 2
    u.SetCursorPos(cx, cy)
    time.sleep(0.15)
    u.mouse_event(0x0002, 0, 0, 0, 0)   # LEFTDOWN
    u.mouse_event(0x0004, 0, 0, 0, 0)   # LEFTUP
    time.sleep(0.35)
    # Ctrl+A 全选
    u.keybd_event(0x11, 0, 0, 0); u.keybd_event(0x41, 0, 0, 0)
    u.keybd_event(0x41, 0, 2, 0); u.keybd_event(0x11, 0, 2, 0)
    time.sleep(0.2)
    for ch in url:
        u.PostMessageW(edit, WM_CHAR, ord(ch), 0)
        time.sleep(0.012)
    time.sleep(0.4)
    u.PostMessageW(edit, WM_KEYDOWN, 0x0D, 0)
    u.PostMessageW(edit, WM_KEYUP, 0x0D, 0)
    return True


def db_last_url():
    p = os.path.join(ROOT, "mediaeye.db")
    try:
        c = sqlite3.connect("file:%s?mode=ro" % p.replace("\\", "/"), uri=True)
        rows = c.execute("select name from sqlite_master where type='table' and name like '%hist%'").fetchall()
        for (t,) in rows:
            try:
                r = c.execute("select url, title from %s order by rowid desc limit 1" % t).fetchone()
                if r:
                    print("  历史库(%s) 最新: %s | %s" % (t, r[0][:90], (r[1] or "")[:40]))
            except Exception:
                pass
        c.close()
    except Exception as e:
        print("  (读库跳过: %s)" % e)


def main():
    subprocess.run(["powershell", "-Command",
                    "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"],
                   capture_output=True)
    time.sleep(1.5)
    proc = subprocess.Popen([EXE], cwd=ROOT)
    print("启动 PID", proc.pid)
    hwnd = None
    for _ in range(50):
        time.sleep(0.5)
        w = find_window(proc.pid)
        if w:
            hwnd = w[0][0]; break
    if not hwnd:
        print("[FAIL] 主窗口未出现"); return 2
    print("主窗口 hwnd", hwnd)
    time.sleep(8)

    print("→ 地址栏输入测试页 URL")
    type_url(hwnd, PAGE)
    time.sleep(8)
    db_last_url()
    grab(hwnd, "p252b_before.png")

    btn = u.GetDlgItem(hwnd, ID_BTN_TRANS)
    print("翻译按钮 hwnd:", btn)
    if not btn:
        return 3
    u.SendMessageW(btn, BM_CLICK, 0, 0)
    print("→ 点击翻译（开启）")
    time.sleep(16)
    grab(hwnd, "p252b_after.png")

    # 自动翻译验证：勾选自动后重新导航
    u.PostMessageW(hwnd, 0x8000 + 41, 0, 0)   # 打开右键菜单会阻塞，改用直接设置 ini 后重启验证
    print("(自动翻译项留待二次启动验证)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
