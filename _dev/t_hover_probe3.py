# -*- coding: utf-8 -*-
"""多标签 hover 闪动探针（自包含）
判据：非激活标签 hover 渐变的底色亮度序列必须单调（回退帧 = 系统擦背景造成的闪动）；
      静止后整条标签栏像素必须完全不变。
用法：MEB_EXE=<被测 exe> [TAB_X=<悬停 x>] python _dev/t_hover_probe2.py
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


def lum(raw, w, x, y):
    o = (y * w + x) * 4
    return 0.299 * raw[o + 2] + 0.587 * raw[o + 1] + 0.114 * raw[o]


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


class KBD(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                ("dwExtraInfo", ctypes.c_ulonglong)]


class UN(ctypes.Union):
    _fields_ = [("ki", KBD)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", UN)]


u.SendInput.argtypes = [wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int]


def key(vk, up=False):
    i = INPUT(); i.type = 1; i.u.ki.wVk = vk
    i.u.ki.dwFlags = 2 if up else 0
    u.SendInput(1, ctypes.byref(i), ctypes.sizeof(INPUT))


def ctrl_t():
    key(0x11); time.sleep(0.04); key(0x54); time.sleep(0.04)
    key(0x54, True); time.sleep(0.04); key(0x11, True); time.sleep(0.8)


EXE = os.environ.get("MEB_EXE", os.path.join(ROOT, "MediaEyeBrowser.exe"))
HOVER_X = int(os.environ.get("TAB_X", "330"))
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
for _ in range(2):        # 开 2 个真实标签 → 出现非激活标签
    ctrl_t()
time.sleep(2)
ImageGrab.grab(bbox=(r.left, r.top, r.left + 1200, r.top + 80), all_screens=True).save(
    os.path.join(ROOT, "_dev", "probe2_tabs.png"))

BW, BH = 1200, 80
X0, Y0 = r.left, r.top
TAB1 = (215, 12, 330, 54)          # 第 2 个标签内部（截图可核对）
u.SetCursorPos(r.left + 1500, r.top + 700); time.sleep(0.6)
idle, w, hh = grab(X0, Y0, BW, BH)
u.SetCursorPos(r.left + HOVER_X, r.top + 32)
fr = []; t0 = time.time()
while time.time() - t0 < 0.5:
    fr.append(grab(X0, Y0, BW, BH)[0])
time.sleep(0.45)
tail = [grab(X0, Y0, BW, BH)[0] for _ in range(8)]


def rl(raw, reg):
    x0, y0, x1, y1 = reg; s = n = 0
    for y in range(y0, y1, 2):
        for x in range(x0, x1, 2):
            s += lum(raw, w, x, y); n += 1
    return s / max(1, n)


def rd(a, b):
    return sum(1 for i in range(0, len(a), 4) if a[i:i + 3] != b[i:i + 3])


L = [rl(f, TAB1) for f in fr]
li, lh = rl(idle, TAB1), L[-1]
d = lh - li; sgn = 1 if d >= 0 else -1
drops = [i for i in range(1, len(L)) if (L[i] - L[i - 1]) * sgn < -2]
still = max(rd(tail[i - 1], tail[i]) for i in range(1, len(tail)))
print("EXE:", EXE)
print("帧数=%d  idle=%.1f  hot=%.1f  diff=%+.1f" % (len(L), li, lh, d))
print("亮度序列: " + " ".join("%.0f" % v for v in L))
print("回退帧(闪动)次数: %d %s" % (len(drops), drops[:8]))
print("静止期整条标签栏变化像素: %d" % still)
print("结论:", "PASS 单调渐变、无闪动" if (not drops and still == 0) else "FAIL 存在闪动")
