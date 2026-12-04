# -*- coding: utf-8 -*-
"""测「悬停标签时 ✕ 字形区是否闪烁」——用户看到的标签闪动就在这里
方法：悬停第 2 个标签，快速抓 40 帧，逐帧与「最终稳定帧」比较 ✕ 区域差异：
      字形被擦掉再画的帧 → 差异大（>20 像素）→ 闪动
用法：MEB_EXE=<exe> python _dev/t_hover_probe4.py
"""
import ctypes, ctypes.wintypes as wt, os, subprocess, time
from PIL import ImageGrab

ROOT = r"D:\AIbrower\MediaEyeBrowser"
u = ctypes.WinDLL("user32", use_last_error=True)
g = ctypes.WinDLL("gdi32", use_last_error=True)
u.SetProcessDPIAware()
u.GetDC.restype = wt.HDC; u.GetDC.argtypes = [wt.HWND]
u.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
g.CreateCompatibleDC.restype = wt.HDC; g.CreateCompatibleDC.argtypes = [wt.HDC]
g.CreateCompatibleBitmap.restype = wt.HBITMAP; g.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
g.SelectObject.restype = wt.HGDIOBJ; g.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
g.BitBlt.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HDC, ctypes.c_int, ctypes.c_int, wt.DWORD]
g.GetDIBits.argtypes = [wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT, ctypes.c_void_p, ctypes.c_void_p, wt.UINT]
g.DeleteObject.argtypes = [wt.HGDIOBJ]; g.DeleteDC.argtypes = [wt.HDC]


class BIH(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
                ("biBitCount", wt.WORD), ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
                ("biClrImportant", wt.DWORD)]


class BI(ctypes.Structure):
    _fields_ = [("bmiHeader", BIH), ("bmiColors", wt.DWORD * 3)]


def grab(x, y, w, h):
    hdc = u.GetDC(0); mem = g.CreateCompatibleDC(hdc); bmp = g.CreateCompatibleBitmap(hdc, w, h)
    old = g.SelectObject(mem, bmp)
    g.BitBlt(mem, 0, 0, w, h, hdc, x, y, 0x00CC0020)
    g.SelectObject(mem, old)
    bi = BI(); bi.bmiHeader.biSize = ctypes.sizeof(BIH)
    bi.bmiHeader.biWidth = w; bi.bmiHeader.biHeight = -h
    bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32
    buf = ctypes.create_string_buffer(w * h * 4)
    g.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
    g.DeleteObject(bmp); g.DeleteDC(mem); u.ReleaseDC(0, hdc)
    return buf.raw, w, h


def find():
    out = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, l):
        c = ctypes.create_unicode_buffer(128); u.GetClassNameW(h, c, 128)
        if c.value == "MediaEyeBrowserClass" and u.IsWindowVisible(h):
            r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
            if r.right - r.left > 800:
                out.append((h, r))
        return True
    u.EnumWindows(cb, 0)
    return out[0] if out else (None, None)


EXE = os.environ.get("MEB_EXE", os.path.join(ROOT, "MediaEyeBrowser.exe"))
subprocess.run(["powershell", "-Command",
                "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
time.sleep(2)
subprocess.Popen([EXE], cwd=os.path.dirname(EXE))
h = None
for _ in range(60):
    time.sleep(0.5)
    h, r = find()
    if h:
        break
u.SetWindowPos(h, -1, 0, 0, 0, 0, 1 | 2); u.SetForegroundWindow(h); time.sleep(9)

XREG = (196, 8, 268, 62)     # 「工作台」标签的 ✕ 区域（含圆底）
u.SetCursorPos(r.left + 1500, r.top + 700); time.sleep(0.6)
fr = []; t0 = time.time()
u.SetCursorPos(r.left + 120, r.top + 30)
while time.time() - t0 < 0.45:
    fr.append(grab(r.left, r.top, 420, 80)[0])
time.sleep(0.5)
final = grab(r.left, r.top, 420, 80)[0]
w, hh = 420, 80


def rd(a, b, reg):
    x0, y0, x1, y1 = reg; n = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            o = (y * w + x) * 4
            if abs(a[o] - b[o]) > 8 or abs(a[o + 1] - b[o + 1]) > 8:
                n += 1
    return n


diffs = [rd(f, final, XREG) for f in fr]
flash = [i for i, d in enumerate(diffs) if d > 20]
print("EXE:", EXE)
print("✕ 区逐帧与稳定帧差异: " + " ".join(str(d) for d in diffs))
print("差异>20 的帧数: %d（>8 帧 = 肉眼可见闪动）" % len(flash))
print("结论:", "PASS 不闪" if len(flash) <= 2 else "FAIL 明显闪动")

# ---- 功能回归：悬停态点击 ✕ 必须真的关掉该标签（标签栏应发生大范围变化）
import ctypes as _c
u.SetCursorPos(r.left + 232, r.top + 35)   # ✕ 中心
time.sleep(0.5)
u.mouse_event(0x0002, 0, 0, 0, 0)      # LEFTDOWN
u.mouse_event(0x0004, 0, 0, 0, 0)      # LEFTUP
time.sleep(1.6)
after_click = grab(r.left, r.top, 420, 80)[0]
changed = sum(1 for i in range(0, len(after_click), 4)
              if abs(after_click[i] - final[i]) > 10 or abs(after_click[i + 1] - final[i + 1]) > 10)
print("点击 ✕ 后标签栏变化像素: %d（>500 = 标签已关闭/重排）" % changed)
alive = u.IsWindow(h) != 0
print("点击后主窗口存活:", bool(alive))
print("功能回归:", "PASS 关闭生效" if (changed > 500 and alive) else "FAIL 未关闭或程序异常")
