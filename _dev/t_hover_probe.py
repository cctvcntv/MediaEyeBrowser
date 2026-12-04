# -*- coding: utf-8 -*-
"""hover 闪动前后对比（同一探针）
指标：
  F1 ✕ 字形区（工作台标签右侧）在 hover 过渡期间的变化帧数
      —— 闪动的本质是「标签重绘把 ✕ 擦了再画」，该区应全程零变化
  F2 标签底色区亮度序列：应从 idle 平滑单调过渡到 hover，无越界帧
用法：MEB_EXE=<被测 exe> python _dev/t_hover_probe.py
"""
import ctypes, ctypes.wintypes as wt, os, subprocess, time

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
    hdc = u.GetDC(0)
    mem = g.CreateCompatibleDC(hdc)
    bmp = g.CreateCompatibleBitmap(hdc, w, h)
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

# 区域：整条标签栏（含 ✕、＋），相对窗口左上
BX, BY, BW, BH = r.left, r.top, 420, 70
XREG = (200, 8, 260, 62)      # ✕ 字形区（相对 BX/BY）
BGREG = (40, 30, 190, 55)     # 标签底色区（避开文字/✕）

u.SetCursorPos(r.left + 1200, r.top + 600); time.sleep(0.6)
idle_raw, w, hh = grab(BX, BY, BW, BH)
u.SetCursorPos(r.left + 120, r.top + 40)      # 悬停标签
frames = []
t0 = time.time()
while time.time() - t0 < 0.45:
    frames.append(grab(BX, BY, BW, BH)[0])
time.sleep(0.4)
tail = [grab(BX, BY, BW, BH)[0] for _ in range(8)]

def region_diff(a, b, reg):
    x0, y0, x1, y1 = reg
    n = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            o = (y * w + x) * 4
            if a[o:o + 3] != b[o:o + 3]:
                n += 1
    return n


def region_lum(raw, reg):
    x0, y0, x1, y1 = reg
    s = 0; n = 0
    for y in range(y0, y1, 2):
        for x in range(x0, x1, 2):
            s += lum(raw, w, x, y); n += 1
    return s / max(1, n)


xchg = sum(1 for i in range(1, len(frames)) if region_diff(frames[i - 1], frames[i], XREG) > 0)
lums = [region_lum(f, BGREG) for f in frames]
tail_diff = max(region_diff(tail[i - 1], tail[i], (0, 0, BW, BH)) for i in range(1, len(tail)))
li, lh = region_lum(idle_raw, BGREG), lums[-1]
print("EXE:", EXE)
print("采样帧数: %d（≈%.1f 帧/10ms 区间）" % (len(frames), 0.45 / max(1, len(frames)) * 1000))
print("idle 底色亮度=%.1f  hover 稳定亮度=%.1f  差=%+.1f" % (li, lh, lh - li))
print("底色亮度序列: " + " ".join("%.0f" % v for v in lums))
print("F1 ✕ 字形区变化帧数: %d（0 = 不闪）" % xchg)
print("F2 静止期整条标签栏变化像素: %d（0 = 无残留闪烁）" % tail_diff)
d = lh - li
sgn = 1 if d >= 0 else -1
over = [v for v in lums if (v - li) * sgn < -8 or (v - lh) * sgn > 8]
print("F3 越界帧: %d %s" % (len(over), ["%.0f" % v for v in over[:6]]))
print("结论:", "PASS 无闪动" if (xchg == 0 and tail_diff == 0 and not over) else "FAIL 仍有闪动")
