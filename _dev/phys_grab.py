# -*- coding: utf-8 -*-
# 以 DPI 感知方式抓取窗口在屏幕上的真实物理像素（用户实际看到的清晰度）
import ctypes, sys, time
from ctypes import wintypes as wt
from PIL import Image, ImageGrab

# 必须在任何 GDI 之前设置（python 进程默认 DPI 不感知）
u = ctypes.WinDLL('user32')
try:
    u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))   # PER_MONITOR_AWARE_V2
except Exception as e:
    print('awareness set failed:', e)

pid = int(open('_dev/pid.txt', encoding='utf-16').read().strip())
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool
u.IsIconic.restype = ctypes.c_bool
u.GetClientRect.restype = ctypes.c_bool
best_h, best_a = None, 0
for h in range(1, 0x20000):
    pass
# 用 EnumWindows 枚举
hw = []
@ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
def cb(h, l):
    pp = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(pp))
    if pp.value == pid and u.IsWindowVisible(h):
        r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
        hw.append((h, r.right - r.left, r.bottom - r.top))
    return True
u.EnumWindows(cb, 0)
if not hw:
    print('no window'); sys.exit(1)
h, w, hh = max(hw, key=lambda x: x[1] * x[2])
if u.IsIconic(h):
    u.ShowWindow(h, 9); time.sleep(1.5)
u.SetForegroundWindow(h); time.sleep(0.8)
r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
print('window physical rect:', r.left, r.top, r.right, r.bottom, 'size', r.right - r.left, r.bottom - r.top)
img = ImageGrab.grab(bbox=(r.left, r.top, r.right, r.bottom), all_screens=True)
out = sys.argv[1]
img.save(out)
print('saved', out, img.size)

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
a = np.asarray(img.convert('L'), dtype=float)
# 左侧导航文字区（相对窗口：x 20-180, y 200-620 逻辑 → 物理按比例）
sc = img.size[0] / 1536.0
sub = a[int(200*sc):int(620*sc), int(10*sc):int(180*sc)]
k = np.array([[0,1,0],[1,-4,1],[0,1,0]], dtype=float)
w2 = sliding_window_view(sub, (3,3)); lap = (w2*k).sum(axis=(2,3))
print('nav text sharpness:', round(float(lap.var()), 1), '| scale', round(sc, 2))
