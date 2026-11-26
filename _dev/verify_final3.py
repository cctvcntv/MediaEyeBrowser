# -*- coding: utf-8 -*-
"""三处改动的客观验证：地址栏无边框胶囊 / 工作台图标 / 标签圆角"""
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
time.sleep(1.2)
wr = wt.RECT()
u.GetWindowRect(h, ctypes.byref(wr))
img = ImageGrab.grab(bbox=(wr.left, wr.top, wr.right, wr.top + 250), all_screens=True)
img.save('shots/v_final.png')
a = np.asarray(img.convert('RGB'), dtype=int)
gl = np.asarray(img.convert('L'), dtype=float)

dark = int((gl[75:150, 380:3510] < 150).sum())
print('1) 地址框：深色边框像素(<150) = %d ；胶囊底色 x=395 y=110 = %s' % (dark, tuple(a[110, 395])))

icon = a[176:206, 18:70]
mask = np.logical_and(np.abs(icon[:, :, 0] - 28) < 25, np.abs(icon[:, :, 1] - 148) < 30)
print('2) 工作台图标主色像素 = %d （模板色 rgb(28,148,168)）' % int(mask.sum()))

white = np.nonzero(gl[0:75, 16] > 250)[0]
print('3) 标签左上角 x=16 首个白行 y = %s（改造前为 9）' % (white[0] if len(white) else '无'))

img.crop((0, 0, 1600, 250)).save('shots/v_final_left.png')
print('已存 shots/v_final.png、shots/v_final_left.png')
