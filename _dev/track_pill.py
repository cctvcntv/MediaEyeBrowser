# -*- coding: utf-8 -*-
"""追踪地址框左端轮廓随时间的形状（胶囊=曲线 / 方形=直线）"""
import ctypes, subprocess, time
from ctypes import wintypes as wt
from PIL import Image, ImageGrab
import numpy as np

u = ctypes.WinDLL('user32')
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool

proc = subprocess.Popen([r'D:\AIbrower\MediaEyeBrowser\MediaEyeBrowser.exe'],
                        cwd=r'D:\AIbrower\MediaEyeBrowser')
pid = proc.pid
print('已启动 pid=%d' % pid)

hw = []


def find_win():
    hw.clear()

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, l):
        pp = wt.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pp))
        if pp.value == pid and u.IsWindowVisible(h):
            r = wt.RECT()
            u.GetWindowRect(h, ctypes.byref(r))
            hw.append((h, (r.right - r.left) * (r.bottom - r.top)))
        return True

    u.EnumWindows(cb, 0)
    return max(hw, key=lambda x: x[1])[0] if hw else None


def probe(tag):
    h = find_win()
    if not h:
        print('%-8s 无窗口' % tag)
        return
    wr = wt.RECT()
    u.GetWindowRect(h, ctypes.byref(wr))
    e = u.GetDlgItem(h, 2010)
    er = wt.RECT()
    u.GetWindowRect(e, ctypes.byref(er)) if e else None
    ex = er.left - wr.left if e else 0
    ey = er.top - wr.top if e else 0
    ew = (er.right - er.left) if e else 0
    eh = (er.bottom - er.top) if e else 0
    img = ImageGrab.grab(bbox=(wr.left, wr.top, wr.left + min(wr.right - wr.left, 3840), wr.top + 200),
                         all_screens=True)
    a = np.asarray(img.convert('RGB'), dtype=int)
    gray = np.logical_and(np.abs(a[:, :, 0] - 233) < 8, np.abs(a[:, :, 2] - 239) < 8)  # 胶囊底色
    # 左端轮廓：每行第一个胶囊色像素的 x
    prof = []
    for y in range(ey + 2, ey + eh - 1, max(1, eh // 8)):
        row = np.nonzero(gray[y, ex - 6:ex + 60])[0]
        prof.append(int(row[0]) + ex - 6 - ex if len(row) else -1)
    print('%-8s 地址框 物理(%d,%d %dx%d) 左端轮廓(相对框左, 逐行 offset): %s' % (tag, ex, ey, ew, eh, prof))


prev = 0
for t in (2, 4, 6, 8, 11, 15):
    time.sleep(t - prev)
    prev = t
    probe('t=%ds' % t)
    if t == 15:
        break

u.PostMessageW(find_win(), 0x0010, 0, 0)
print('已请求关闭')
