# -*- coding: utf-8 -*-
"""放大截取标签条，供人工确认"两个连着的圆角"已消失"""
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
u.SetCursorPos(90, 37)
time.sleep(0.2)
u.mouse_event(0x0002, 0, 0, 0, 0)
time.sleep(0.05)
u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(1.2)
wr = wt.RECT()
u.GetWindowRect(h, ctypes.byref(wr))
img = ImageGrab.grab(bbox=(wr.left, wr.top, wr.left + 700, wr.top + 90), all_screens=True)
img.resize((1400, 180), Image.LANCZOS).save('shots/tab_fixed_2x.png')

# 关键行（第 0 行 / 中部）色带断言：活动标签内不应出现标签栏底色缺口
a = np.asarray(img.convert('RGB'), dtype=int)
bar = np.logical_and(np.abs(a[:, :, 0] - 224) < 12, np.abs(a[:, :, 1] - 236) < 12)
row0 = bar[0, 30:260]           # 活动标签左右圆角之内
mid = bar[36, 20:265]
print('第 0 行（标签内部区域）标签栏底色像素数 = %d （期望 0）' % int(row0.sum()))
print('第36 行（标签内部区域）标签栏底色像素数 = %d （期望 0，✕ 字形除外）' % int(mid.sum()))
print('已存 shots/tab_fixed_2x.png（2 倍放大）')
