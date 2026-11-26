# -*- coding: utf-8 -*-
"""最终截图：胶囊两端圆角 + 工作台图标 + ✕ 区域"""
import ctypes, time
from ctypes import wintypes as wt
from PIL import Image, ImageGrab
import numpy as np

u = ctypes.WinDLL('user32')
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool
hw = []


@ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
def cb(h, l):
    pp = wt.DWORD()
    u.GetWindowThreadProcessId(h, ctypes.byref(pp))
    b = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(h, b, 64)
    if 'MEBMainClass' in b.value and u.IsWindowVisible(h):
        r = wt.RECT()
        u.GetWindowRect(h, ctypes.byref(r))
        hw.append((h, (r.right - r.left) * (r.bottom - r.top)))
    return True


u.EnumWindows(cb, 0)
if not hw:
    # 回退：按 pid 找最大可见顶层窗口
    hw.clear()
    pid = int(open('_dev/pid.txt', encoding='utf-16').read().strip())

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb2(h, l):
        pp = wt.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pp))
        if pp.value == pid and u.IsWindowVisible(h):
            r = wt.RECT()
            u.GetWindowRect(h, ctypes.byref(r))
            hw.append((h, (r.right - r.left) * (r.bottom - r.top)))
        return True

    u.EnumWindows(cb2, 0)
h = max(hw, key=lambda x: x[1])[0]
u.SetForegroundWindow(h)
time.sleep(1.0)
wr = wt.RECT()
u.GetWindowRect(h, ctypes.byref(wr))
img = ImageGrab.grab(bbox=(wr.left, wr.top, wr.right, wr.top + 240), all_screens=True)
img.save('shots/v2_top.png')
a = np.asarray(img.convert('RGB'), dtype=int)
gray = np.logical_and(np.abs(a[:, :, 0] - 233) < 12, np.abs(a[:, :, 2] - 239) < 12)

print('胶囊左端轮廓（逐行首个胶囊色 x，物理）:')
for y in range(80, 146, 8):
    row = np.nonzero(gray[y, 300:600])[0]
    print('   y=%3d x=%s' % (y, (int(row[0]) + 300) if len(row) else '无'))
print('胶囊右端轮廓:')
for y in range(80, 146, 8):
    row = np.nonzero(gray[y, 3200:3600])[0]
    print('   y=%3d x=%s' % (y, (int(row[-1]) + 3200) if len(row) else '无'))

img.crop((0, 0, 1700, 235)).save('shots/v2_left.png')
img.crop((2500, 0, 3700, 235)).save('shots/v2_right.png')
print('已存 shots/v2_top.png / v2_left.png / v2_right.png')
