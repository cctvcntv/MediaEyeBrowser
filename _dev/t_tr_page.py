# -*- coding: utf-8 -*-
"""t_tr_page: 整页翻译端到端（本地模型）—— 真窗口 + 真 WM_COMMAND + 截图
流程：启动应用 → 打开英文测试页 → 点工具栏「译」（ID 5115）→ 等 12s → 截图 → 关闭开关再截图
断言点（供视觉复核）：标题/正文/导航变中文；再次点击后恢复英文
"""
import ctypes, ctypes.wintypes as wt, os, subprocess, sys, time

ROOT = r"D:\AIbrower\MediaEyeBrowser"
EXE = os.path.join(ROOT, "MediaEyeBrowser.exe")
PAGE = "file:///D:/AIbrower/MediaEyeBrowser/_dev/tr_page.html"
ID_BTN_TRANS = 5115
u = ctypes.WinDLL("user32")
gdi = ctypes.WinDLL("gdi32")
try:
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
except Exception:
    pass


class BIH(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG),
                ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


def shot(hwnd, path):
    r = wt.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc = u.GetWindowDC(hwnd)
    mdc = gdi.CreateCompatibleDC(hdc)
    bmp = gdi.CreateCompatibleBitmap(hdc, w, h)
    gdi.SelectObject(mdc, bmp)
    u.PrintWindow(hwnd, mdc, 2)
    bi = BIH(); bi.biSize = 40; bi.biWidth = w; bi.biHeight = -h; bi.biPlanes = 1; bi.biBitCount = 32
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    gdi.DeleteObject(bmp); gdi.DeleteDC(mdc); u.ReleaseDC(hwnd, hdc)
    import struct, zlib
    raw = b"".join(b"\x00" + buf[i * w * 4:(i + 1) * w * 4] for i in range(h))
    def chunk(t, d):
        c = t + d
        return struct.pack(">I", len(d)) + c + struct.pack(">I", zlib.crc32(c) & 0xffffffff)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
    open(path, "wb").write(png)
    return path


def find_win(pid):
    hits = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, l):
        p = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid:
            cls = ctypes.create_unicode_buffer(128); u.GetClassNameW(h, cls, 128)
            if cls.value == "MediaEyeBrowserClass":
                hits.append(h)
        return True
    u.EnumWindows(cb, 0)
    return hits[0] if hits else None


if __name__ == "__main__":
    subprocess.run(["powershell", "-Command",
                    "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"],
                   capture_output=True)
    time.sleep(2)
    p = subprocess.Popen([EXE, PAGE], cwd=ROOT)
    h = None
    for _ in range(60):
        time.sleep(0.5)
        h = find_win(p.pid)
        if h:
            break
    print("hwnd", h, "pid", p.pid)
    u.SetWindowPos(h, -1, 0, 0, 0, 0, 1 | 2)
    time.sleep(10)
    shot(h, os.path.join(ROOT, "_dev", "p265_1_before.png"))
    print("已截取翻译前画面")
    u.PostMessageW(h, 0x0111, ID_BTN_TRANS, 0)     # WM_COMMAND → 点「译」
    time.sleep(14)
    shot(h, os.path.join(ROOT, "_dev", "p265_2_after.png"))
    print("已截取翻译后画面")
    u.PostMessageW(h, 0x0111, ID_BTN_TRANS, 0)     # 再点一次 → 关闭并还原
    time.sleep(6)
    shot(h, os.path.join(ROOT, "_dev", "p265_3_off.png"))
    print("已截取关闭后画面")
    ini = open(os.path.join(ROOT, "mediaeye.ini"), encoding="utf-8", errors="replace").read()
    print([l for l in ini.splitlines() if l.startswith("translate_on")])
