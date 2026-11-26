# -*- coding: utf-8 -*-
# 分区域测量锐度：native=标签栏/工具栏文字区；web=面板正文文字区
import ctypes, sys, time
from ctypes import wintypes as wt
from PIL import Image, ImageGrab
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

u = ctypes.WinDLL('user32')
try:
    u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    pass
pid = int(open('_dev/pid.txt', encoding='utf-16').read().strip())
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool
u.IsIconic.restype = ctypes.c_bool
hw = []
@ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
def cb(h, l):
    pp = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(pp))
    if pp.value == pid and u.IsWindowVisible(h):
        r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
        hw.append((h, (r.right - r.left) * (r.bottom - r.top)))
    return True
u.EnumWindows(cb, 0)
h = max(hw, key=lambda x: x[1])[0]
if u.IsIconic(h):
    u.ShowWindow(h, 9); time.sleep(1.5)
u.SetForegroundWindow(h); time.sleep(0.9)
r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
img = ImageGrab.grab(bbox=(r.left, r.top, r.right, r.bottom), all_screens=True)
img.save(sys.argv[1])
a = np.asarray(img.convert('L'), dtype=float)
sc = img.size[0] / 1536.0
k = np.array([[0,1,0],[1,-4,1],[0,1,0]], dtype=float)
def sharp(x0, y0, x1, y1):
    sub = a[int(y0*sc):int(y1*sc), int(x0*sc):int(x1*sc)]
    w2 = sliding_window_view(sub, (3,3))
    return round(float((w2*k).sum(axis=(2,3)).var()), 1)
print('sc=%.2f | native(标签/工具栏) sharp=%.1f | web(左导航) sharp=%.1f | web(正文) sharp=%.1f' % (
    sc, sharp(120, 5, 900, 35), sharp(10, 200, 180, 620), sharp(400, 260, 900, 600)))
