# -*- coding: utf-8 -*-
"""诊断：鼠标悬停标签时的闪动来源
1 启动浏览器，定位标签栏
2 鼠标移到第 1/2 个标签上，60ms 连拍 14 帧
3 逐帧差分，输出「变化像素数 / 变化区域 bbox」，并保存关键帧 PNG
"""
import ctypes, ctypes.wintypes as wt, os, subprocess, time
from PIL import ImageGrab

ROOT = r"D:\AIbrower\MediaEyeBrowser"
OUT = os.path.join(ROOT, "_dev")
u = ctypes.WinDLL("user32")
u.SetProcessDPIAware()


def win():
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
    return hits[0] if hits else (None, None)


subprocess.run(["powershell", "-Command",
                "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
time.sleep(2)
subprocess.Popen([os.path.join(ROOT, "MediaEyeBrowser.exe")], cwd=ROOT)
h = None
for _ in range(60):
    time.sleep(0.5)
    h, r = win()
    if h:
        break
u.SetWindowPos(h, -1, 0, 0, 0, 0, 1 | 2)      # TOPMOST
u.SetForegroundWindow(h)
time.sleep(9)
h, r = win()
print("窗口:", h, r.left, r.top, r.right, r.bottom)

# 标签栏区域：窗口顶部 0..40px，左侧 0..900px
x0, y0 = r.left + 70, r.top + 2
x1, y1 = r.left + 900, r.top + 38
box = (x0, y0, x1, y1)

def shot(tag):
    im = ImageGrab.grab(bbox=box, all_screens=True).convert("RGB")
    p = os.path.join(OUT, "hover_%s.png" % tag)
    im.save(p)
    return im

base = shot("00_idle")
u.SetCursorPos(int(x0 + 120), int(y0 + 16))            # 悬停到第一个标签
time.sleep(0.35)
frames = []
t0 = time.time()
for i in range(14):
    frames.append((time.strftime("%H%M%S") + "_%03d" % int((time.time() - t0) * 1000), shot("h%02d" % i)))
    time.sleep(0.06)

# 差分
def diff(a, b):
    pa, pb = a.load(), b.load()
    w, hh = a.size
    n = 0; minx, miny, maxx, maxy = 10**9, 10**9, -1, -1
    for y in range(0, hh, 2):
        for x in range(0, w, 2):
            if pa[x, y] != pb[x, y]:
                n += 1
                if x < minx: minx = x
                if y < miny: miny = y
                if x > maxx: maxx = x
                if y > maxy: maxy = y
    return n * 4, (minx, miny, maxx, maxy) if maxx >= 0 else None

prev = base
print("\n帧间差分（变化像素≈值 / bbox 相对标签栏左上角）:")
for tag, im in frames:
    n, bb = diff(prev, im)
    print("  %-14s 变化 %6d  %s" % (tag, n, bb))
    prev = im

# 首帧 vs 末帧：是否稳定
n, bb = diff(frames[0][1], frames[-1][1])
print("\n首帧 vs 末帧: 变化 %d %s" % (n, bb))
print("已保存 hover_00_idle.png / hover_h00..h13.png →", OUT)
