# -*- coding: utf-8 -*-
"""标签 hover 闪动量化测试
方法：GDI BitBlt 高速抓图（≈2-5ms/帧），在 hover 过渡期（~110ms）连抓 40 帧，
      取「标签底色采样点」的亮度序列：
      正常 = 单调从 idle 底色过渡到 hover 底色；
      闪动 = 出现明显越界帧（比两端更亮的擦底色/更暗的空洞）或反复跳变。
判据：
  A 单调性：亮度序列与目标方向的偏离（>12 级视为跳变）
  B 相邻帧最大跳变（正常每帧 ~14/100 进度 ≈ 4-6 级）
  C 静止期（hover 已完成后 300ms）帧间差必须为 0（无持续闪烁）
"""
import ctypes, ctypes.wintypes as wt, json, os, subprocess, time
from PIL import Image

ROOT = r"D:\AIbrower\MediaEyeBrowser"
u = ctypes.WinDLL("user32", use_last_error=True); g = ctypes.WinDLL("gdi32", use_last_error=True)
u.SetProcessDPIAware()
# 64 位下句柄是指针，必须显式声明原型，否则返回被截断成 int → BitBlt 失败、全黑
u.GetDC.restype = wt.HDC; u.GetDC.argtypes = [wt.HWND]
u.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
g.CreateCompatibleDC.restype = wt.HDC; g.CreateCompatibleDC.argtypes = [wt.HDC]
g.CreateCompatibleBitmap.restype = wt.HBITMAP; g.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
g.SelectObject.restype = wt.HGDIOBJ; g.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
g.BitBlt.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HDC, ctypes.c_int, ctypes.c_int, wt.DWORD]
g.GetDIBits.argtypes = [wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT, ctypes.c_void_p, ctypes.c_void_p, wt.UINT]
g.DeleteObject.argtypes = [wt.HGDIOBJ]
g.DeleteDC.argtypes = [wt.HDC]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wt.DWORD * 3)]


def grab(x, y, w, h):
    hdc = u.GetDC(0)
    mem = g.CreateCompatibleDC(hdc)
    bmp = g.CreateCompatibleBitmap(hdc, w, h)
    old = g.SelectObject(mem, bmp)
    g.BitBlt(mem, 0, 0, w, h, hdc, x, y, 0x00CC0020)
    g.SelectObject(mem, old)          # GetDIBits 要求位图未选入 DC
    bi = BITMAPINFO()
    bi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.bmiHeader.biWidth = w
    bi.bmiHeader.biHeight = -h
    bi.bmiHeader.biPlanes = 1
    bi.bmiHeader.biBitCount = 32
    buf = ctypes.create_string_buffer(w * h * 4)
    n = g.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
    if n != h:
        raise RuntimeError("GetDIBits 失败 rows=%s err=%s" % (n, ctypes.get_last_error()))
    g.DeleteObject(bmp); g.DeleteDC(mem); u.ReleaseDC(0, hdc)
    return buf.raw, w, h


def px(raw, w, x, y):
    o = (y * w + x) * 4
    b, gg, r = raw[o], raw[o + 1], raw[o + 2]
    return int(0.299 * r + 0.587 * gg + 0.114 * b)


def find_win():
    hits = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, l):
        cls = ctypes.create_unicode_buffer(128); u.GetClassNameW(h, cls, 128)
        if cls.value == "MediaEyeBrowserClass" and u.IsWindowVisible(h):
            r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
            if r.right - r.left > 800:
                hits.append((h, r))
        return True
    u.EnumWindows(cb, 0)
    return hits[0]


subprocess.run(["powershell", "-Command",
                "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
time.sleep(2)
EXE = os.environ.get("MEB_EXE", os.path.join(ROOT, "MediaEyeBrowser.exe"))
subprocess.Popen([EXE], cwd=os.path.dirname(EXE))
h = r = None
for _ in range(60):
    time.sleep(0.5)
    try:
        h, r = find_win(); break
    except IndexError:
        pass
u.SetWindowPos(h, -1, 0, 0, 0, 0, 1 | 2); u.SetForegroundWindow(h); time.sleep(9)

# 「工作台」标签的采样点（标签中部，避开文字与 ✕）
SX, SY = r.left + 150, r.top + 12
W, H = 8, 8


def sample():
    raw, w, hh = grab(SX, SY, W, H)
    vals = [px(raw, w, x, y) for y in range(hh) for x in range(w)]
    return sum(vals) / len(vals)


u.SetCursorPos(r.left + 1600, r.top + 500); time.sleep(0.5)
idle = sample()
u.SetCursorPos(r.left + 120, r.top + 40)          # 悬停标签
seq = [sample() for _ in range(40)]               # 尽快连抓（过渡期 ~110ms）
time.sleep(0.45)
still = [sample() for _ in range(20)]
hot = still[-1]

print("idle=%.1f  hot=%.1f" % (idle, hot))
print("过渡帧: " + " ".join("%.0f" % v for v in seq))
d = hot - idle
sign = 1 if d >= 0 else -1
over = [v for v in seq if (v - idle) * sign < -6 or (v - hot) * sign > 6]
jumps = [abs(seq[i + 1] - seq[i]) for i in range(len(seq) - 1)]
print("越界帧(比两端更极端): %d %s" % (len(over), over[:8]))
print("相邻帧最大跳变: %.1f（正常 ≈ 4-6，擦背景会出现 >15）" % (max(jumps) if jumps else 0))
print("静止期帧间差最大: %.2f（应 = 0）" % max(abs(still[i + 1] - still[i]) for i in range(len(still) - 1)))

ok = len(over) == 0 and (max(jumps) if jumps else 0) <= 15 and \
     max(abs(still[i + 1] - still[i]) for i in range(len(still) - 1)) == 0
print("\n结论:", "PASS 无明显闪动" if ok else "FAIL 存在闪动/跳变")
