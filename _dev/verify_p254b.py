# -*- coding: utf-8 -*-
"""verify_p254b: 点左栏「模型设置」「翻译设置」并 PrintWindow 抓图；顺带放大工具栏看「译」图标"""
import ctypes, ctypes.wintypes as wt, os, subprocess, sys, time
from PIL import Image

try:
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
except Exception:
    pass
u = ctypes.WinDLL("user32", use_last_error=True)
g = ctypes.WinDLL("gdi32", use_last_error=True)
ROOT = r"D:\AIbrower\MediaEyeBrowser"
OUT = os.path.join(ROOT, "_dev")


class BIH(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


def find(pid):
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


def capture(hwnd, path):
    r = wt.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc = u.GetWindowDC(hwnd); mdc = g.CreateCompatibleDC(hdc)
    bmp = g.CreateCompatibleBitmap(hdc, w, h); g.SelectObject(mdc, bmp)
    u.PrintWindow(hwnd, mdc, 2)
    bi = BIH(ctypes.sizeof(BIH), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * h * 4)
    g.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    img = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
    img.save(path)
    g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(hwnd, hdc)
    return img


def click(hwnd, x, y):
    r = wt.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
    u.SetForegroundWindow(hwnd); time.sleep(0.25)
    u.SetCursorPos(r.left + x, r.top + y); time.sleep(0.15)
    u.mouse_event(2, 0, 0, 0, 0); u.mouse_event(4, 0, 0, 0, 0); time.sleep(1.4)


if __name__ == "__main__":
    pid = int(subprocess.run(["powershell", "-Command",
                              "(Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Select-Object -First 1).Id"],
                             capture_output=True, text=True).stdout.strip())
    hwnd = find(pid)
    print("hwnd", hwnd)
    u.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 1 | 2)
    time.sleep(0.6)

    # 工具栏「译」图标特写（右上角）
    img = capture(hwnd, os.path.join(OUT, "p254_0_toolbar_full.png"))
    w, h = img.size
    tb = img.crop((w - 760, 0, w, int(h * 0.10)))
    tb = tb.resize((tb.width * 2, tb.height * 2), 1)
    tb.save(os.path.join(OUT, "p254_0_toolbar.png"))
    print("工具栏特写已保存", tb.size)

    # 左栏：模型设置 ≈ (124, 1984)；翻译设置 ≈ (124, 1880)
    click(hwnd, 180, 1660)
    capture(hwnd, os.path.join(OUT, "p254_3_models.png"))
    print("模型设置已抓图")

    click(hwnd, 180, 1552)
    capture(hwnd, os.path.join(OUT, "p254_4_translate.png"))
    print("翻译设置已抓图")
