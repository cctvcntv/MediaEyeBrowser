# -*- coding: utf-8 -*-
"""精确复核：激活标签的圆角 + 地址框四周无边框"""
import ctypes, time
from ctypes import wintypes as wt
from PIL import Image, ImageGrab
import numpy as np

u = ctypes.WinDLL('user32')
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
pid = int(open('_dev/pid.txt', encoding='utf-16').read().strip())
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool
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


def click(x, y):
    u.SetCursorPos(int(x), int(y))
    time.sleep(0.25)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.05)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(1.0)


# 点击「工作台」标签（设计 40,15 → 物理 100,37）使其激活
click(100, 37)
wr = wt.RECT()
u.GetWindowRect(h, ctypes.byref(wr))
img = ImageGrab.grab(bbox=(wr.left, wr.top, wr.right, wr.top + 250), all_screens=True)
img.save('shots/v_corner.png')
a = np.asarray(img.convert('RGB'), dtype=int)
gl = np.asarray(img.convert('L'), dtype=float)

print('工作台标签矩形（应由 GetDlgItem 确认 x0=15 物理宽 175）')
tb = u.GetDlgItem(h, 2990)
if tb:
    tr = wt.RECT()
    u.GetWindowRect(tb, ctypes.byref(tr))
    print('  物理 (%d,%d) %dx%d' % (tr.left - wr.left, tr.top - wr.top, tr.right - tr.left, tr.bottom - tr.top))
    x0 = tr.left - wr.left
    for off in (1, 5, 11, 21, 35):
        col = gl[0:75, x0 + off]
        w = np.nonzero(col > 250)[0]
        print('  框内 %2dpx → 首个白行 y=%s' % (off, w[0] if len(w) else '无'))

print('地址框四边（取远离文字的位置 x=3450）:')
for y in range(76, 150):
    c = tuple(a[y, 3450])
    if c != (253, 255, 255) and (y < 82 or y > 140):
        print('  y=%3d %s' % (y, c))
print('地址框内部底色:', tuple(a[110, 3450]))
print('胶囊左右端 (y=110): x=379 %s | x=381 %s | ... | x=3508 %s | x=3512 %s'
      % (tuple(a[110, 379]), tuple(a[110, 381]), tuple(a[110, 3508]), tuple(a[110, 3512])))
img.crop((0, 0, 1600, 250)).save('shots/v_final_left.png')
