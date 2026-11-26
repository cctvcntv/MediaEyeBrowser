# -*- coding: utf-8 -*-
"""三按钮 ASCII 色图对比：启用 / AI过滤 / AI研判 + 两个标签"""
import ctypes, subprocess, time
from ctypes import wintypes as wt
from PIL import Image, ImageGrab
import numpy as np

EXE = r'D:\AIbrower\MediaEyeBrowser\MediaEyeBrowser.exe'
PS = ['powershell', '-NoProfile', '-Command']
subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
time.sleep(2)
p = subprocess.Popen([EXE], cwd=r'D:\AIbrower\MediaEyeBrowser')
time.sleep(12)
u = ctypes.WinDLL('user32')
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool
hw = []


@ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
def cb(h, l):
    pp = wt.DWORD()
    u.GetWindowThreadProcessId(h, ctypes.byref(pp))
    if pp.value == p.pid and u.IsWindowVisible(h):
        r = wt.RECT()
        u.GetWindowRect(h, ctypes.byref(r))
        hw.append((h, (r.right - r.left) * (r.bottom - r.top)))
    return True


u.EnumWindows(cb, 0)
h = max(hw, key=lambda x: x[1])[0]
u.SetForegroundWindow(h)
time.sleep(0.8)
wr = wt.RECT()
u.GetWindowRect(h, ctypes.byref(wr))


def txt(x):
    b = ctypes.create_unicode_buffer(64)
    u.GetWindowTextW(x, b, 64)
    return b.value


mg = None
for cid in range(5000, 5120):
    b = u.GetDlgItem(h, cid)
    if b and '信息流' in txt(b):
        mg = b
        break
mr = wt.RECT()
u.GetWindowRect(mg, ctypes.byref(mr))
u.SetCursorPos((mr.left + mr.right) // 2, (mr.top + mr.bottom) // 2)
time.sleep(0.3)
u.mouse_event(0x0002, 0, 0, 0, 0)
time.sleep(0.06)
u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(1.5)
u.SetCursorPos(600, 1500)
time.sleep(1.0)

host = None
c = u.GetWindow(h, 5)
while c:
    r = wt.RECT()
    u.GetWindowRect(c, ctypes.byref(r))
    if u.IsWindowVisible(c) and abs((r.right - r.left) - 750) < 20 and (r.left - wr.left) > 2800:
        host = c
        break
    c = u.GetWindow(c, 2)

img = ImageGrab.grab(bbox=(wr.left, wr.top, wr.right, wr.top + 2300), all_screens=True)
img.save('shots/boxes.png')
arr = np.asarray(img.convert('RGB'), dtype=int)


def sym(c):
    r, g, b = int(c[0]), int(c[1]), int(c[2])
    if abs(r - 255) < 6 and abs(g - 253) < 6: return 'W'      # 面板白
    if abs(r - 241) < 5 and abs(g - 230) < 5: return 'B'      # 条带色(g_chromeBar)
    if abs(r - 240) < 4 and abs(g - 240) < 4 and abs(b - 240) < 4: return 'G'  # 系统灰
    if r < 200: return '#'                                    # 文字/勾
    return '.'


def show(name, b, pad=8):
    r = wt.RECT()
    u.GetWindowRect(b, ctypes.byref(r))
    x0, y0 = r.left - wr.left, r.top - wr.top
    w, hh = r.right - r.left, r.bottom - r.top
    print('=== %s  设计(x=%.0f y=%.0f w=%.0f h=%.0f) ===' % (name, x0 / 2.5, y0 / 2.5, w / 2.5, hh / 2.5))
    for y in range(y0 - pad, y0 + hh + pad, 2):
        row = ''.join(sym(arr[y, x]) for x in range(x0 - pad, x0 + w + pad, 2))
        print('   ' + row)


show('启用', u.GetDlgItem(h, 5092))
show('AI过滤', u.GetDlgItem(h, 6093))
show('AI研判', u.GetDlgItem(host, 6094))
show('实时信息标签', u.GetDlgItem(host, 6091))
show('预警信息标签', u.GetDlgItem(host, 6095))

subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
