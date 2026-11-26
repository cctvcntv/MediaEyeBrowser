# -*- coding: utf-8 -*-
"""标签条子窗口几何 + 逐行色带（定位文字与 ✕ 之间的圆角矩形由谁绘制）"""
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
u.SetCursorPos(90, 37)      # 激活工作台标签
time.sleep(0.2)
u.mouse_event(0x0002, 0, 0, 0, 0)
time.sleep(0.05)
u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(1.2)
u.SetCursorPos(1900, 900)   # 移开鼠标（避免 hover）
time.sleep(1.0)

wr = wt.RECT()
u.GetWindowRect(h, ctypes.byref(wr))
print('标签条子窗口（设计坐标）:')
for cid in (2990, 3999, 4100, 3000, 4000, 3001, 4001):
    c = u.GetDlgItem(h, cid)
    if not c:
        continue
    cr = wt.RECT()
    u.GetWindowRect(c, ctypes.byref(cr))
    t = ctypes.create_unicode_buffer(40)
    u.GetWindowTextW(c, t, 40)
    print('  id=%-5d x=%6.1f y=%5.1f w=%6.1f h=%5.1f  text=%r' % (
        cid, (cr.left - wr.left) / 2.5, (cr.top - wr.top) / 2.5,
        (cr.right - cr.left) / 2.5, (cr.bottom - cr.top) / 2.5, t.value[:10]))

img = ImageGrab.grab(bbox=(wr.left, wr.top, wr.left + 400, wr.top + 90), all_screens=True)
a = np.asarray(img.convert('RGB'), dtype=int)
print()
print('工作台标签区域逐行色带（x 0..400 物理；B=标签栏色 W=激活白 o=其他）:')
for y in range(0, 78, 3):
    line = ''
    for x in range(0, 400, 2):
        c = a[y, x]
        if abs(int(c[0]) - 224) < 12 and abs(int(c[1]) - 236) < 12:
            line += 'B'
        elif int(c[0]) > 245 and int(c[1]) > 245 and int(c[2]) > 245:
            line += 'W'
        else:
            line += 'o'
    print('%3d %s' % (y, line))
print()
print('  标尺: 每字符=2px，第 n 字符 ≈ 物理 x=2n；设计 = 物理/2.5')
