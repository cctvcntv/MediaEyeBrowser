# -*- coding: utf-8 -*-
"""真实新标签（百度）hover 闪动复现：点 ＋ 开标签 → 地址栏输入 baidu.com → 回车 → 悬停
用法：MEB_EXE=<exe> TAG=<tag> python _dev/t_tab_real.py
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
    return buf.raw


class KBD(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                ("dwExtraInfo", ctypes.c_ulonglong)]


class UN(ctypes.Union):
    _fields_ = [("ki", KBD)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", UN)]


u.SendInput.argtypes = [wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int]


def tap(vk, shift=False):
    if shift:
        i = INPUT(); i.type = 1; i.u.ki.wVk = 0x10; u.SendInput(1, ctypes.byref(i), ctypes.sizeof(INPUT))
    i = INPUT(); i.type = 1; i.u.ki.wVk = vk; u.SendInput(1, ctypes.byref(i), ctypes.sizeof(INPUT))
    time.sleep(0.02)
    i.u.ki.dwFlags = 2; u.SendInput(1, ctypes.byref(i), ctypes.sizeof(INPUT))
    if shift:
        i.u.ki.wVk = 0x10; i.u.ki.dwFlags = 2; u.SendInput(1, ctypes.byref(i), ctypes.sizeof(INPUT))
    time.sleep(0.05)


VK = {"a": 0x41, "b": 0x42, "c": 0x43, "d": 0x44, "e": 0x45, "i": 0x49, "o": 0x4F, "u": 0x55,
      "n": 0x4E, ".": 0xBE, "/": 0xBF, ":": 0xBA, "s": 0x53, "w": 0x57, "m": 0x4D}


def type_text(t):
    for ch in t:
        up = ch.upper() == ch and ch.isalpha()
        tap(VK[ch.lower()], shift=up)


def click(x, y):
    u.SetCursorPos(int(x), int(y)); time.sleep(0.25)
    u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.05); u.mouse_event(0x0004, 0, 0, 0, 0); time.sleep(0.8)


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
TAG = os.environ.get("TAG", "x")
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

PNG = lambda t: os.path.join(ROOT, "_dev", "real_%s_%s.png" % (TAG, t))
P = lambda t: ImageGrab.grab(bbox=(r.left, r.top, r.left + 700, r.top + 80), all_screens=True).save(PNG(t))

# 1) 点 ＋ 新建标签（x≈300, y≈32）
click(r.left + 305, r.top + 32); time.sleep(1.5); P("1_plus")
# 2) 地址栏输入 baidu.com + 回车（地址栏 y≈78）
click(r.left + 700, r.top + 78); time.sleep(0.5)
type_text("www.baidu.com"); time.sleep(0.3); tap(0x0D); time.sleep(8); P("2_baidu")

W, H = 700, 80


def region_lum(raw, reg):
    x0, y0, x1, y1 = reg; s = n = 0
    for y in range(y0, y1, 2):
        for x in range(x0, x1, 2):
            o = (y * W + x) * 4
            s += 0.299 * raw[o + 2] + 0.587 * raw[o + 1] + 0.114 * raw[o]; n += 1
    return s / max(1, n)


def instab(frames, reg):
    fin = frames[-1]; out = []
    for f in frames:
        n = 0
        for y in range(reg[1], reg[3]):
            for x in range(reg[0], reg[2]):
                o = (y * W + x) * 4
                if abs(f[o] - fin[o]) > 10 or abs(f[o + 1] - fin[o + 1]) > 10:
                    n += 1
        out.append(n)
    return out


def probe(label, hx, reg):
    u.SetCursorPos(r.left + 1500, r.top + 700); time.sleep(0.7)
    idle = grab(r.left, r.top, W, H)
    u.SetCursorPos(r.left + hx, r.top + 32)
    fr = []; t0 = time.time()
    while time.time() - t0 < 0.5:
        fr.append(grab(r.left, r.top, W, H))
    time.sleep(0.5)
    tail = [grab(r.left, r.top, W, H) for _ in range(6)]
    seq = [region_lum(f, reg) for f in fr]
    still = 0
    for i in range(1, len(tail)):
        still = max(still, sum(1 for k in range(0, len(tail[i]), 4) if abs(tail[i][k] - tail[i - 1][k]) > 10))
    print("\n[%s] 悬停 x=%d" % (label, hx))
    print("  idle=%.1f hot=%.1f 差=%+.1f" % (region_lum(idle, reg), seq[-1], seq[-1] - region_lum(idle, reg)))
    print("  亮度序列: " + " ".join("%.0f" % v for v in seq))
    print("  帧间不稳定度: " + " ".join(str(v) for v in instab(fr, reg)))
    print("  静止期变化像素: %d" % still)
    P("hover_" + label)


probe("wb", 120, (30, 20, 150, 55))
probe("t2", 360, (280, 20, 400, 55))
print("\n截图: _dev/real_%s_*.png" % TAG)
