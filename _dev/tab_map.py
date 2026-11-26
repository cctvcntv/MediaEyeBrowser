# -*- coding: utf-8 -*-
"""把激活标签的 ✕ 区域画成 ASCII 色图，找出"两个连着的圆角"到底是什么"""
import ctypes, time
from ctypes import wintypes as wt
from PIL import Image, ImageGrab
import numpy as np

u = ctypes.WinDLL('user32')
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool
pid = int(open('_dev/pid.txt', encoding='utf-16').read().strip())
hw = []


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
h = max(hw, key=lambda x: x[1])[0]
u.SetForegroundWindow(h)
time.sleep(0.6)
# 激活「工作台」标签
u.SetCursorPos(90, 37)
time.sleep(0.2)
u.mouse_event(0x0002, 0, 0, 0, 0)
time.sleep(0.05)
u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(1.2)
# 鼠标移开标签，避免 hover 干扰
u.SetCursorPos(1900, 900)
time.sleep(0.8)

wr = wt.RECT()
u.GetWindowRect(h, ctypes.byref(wr))
img = ImageGrab.grab(bbox=(wr.left, wr.top, wr.left + 260, wr.top + 90), all_screens=True)
img.save('shots/tab_zoom.png')
a = np.asarray(img.convert('RGB'), dtype=int)
print('图例: W=激活白  B=标签栏底色  .=其他')
for y in range(0, 84, 2):
    line = ''
    for x in range(0, 250, 2):
        c = a[y, x]
        if abs(int(c[0]) - 253) < 8 and abs(int(c[2]) - 255) < 8 and abs(int(c[1]) - 255) < 8:
            line += 'W'
        elif abs(int(c[0]) - 224) < 10 and abs(int(c[1]) - 236) < 10:
            line += 'B'
        else:
            line += '.'
    print('%3d %s' % (y, line))
print()
print('取样行 y=36（标签中部）逐 4px 颜色:')
for x in range(0, 250, 8):
    print('   x=%3d %s' % (x, tuple(a[36, x])))
