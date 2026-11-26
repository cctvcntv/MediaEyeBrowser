# -*- coding: utf-8 -*-
"""量测：启用 / AI过滤 / AI研判 三个勾选框的内外颜色 + 两个标签的背景色"""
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
u.SetCursorPos(600, 1200)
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
arr = np.asarray(img.convert('RGB'), dtype=int)

print('面板宿主内不同高度的底色:')
hr = wt.RECT()
u.GetWindowRect(host, ctypes.byref(hr))
for dy in (10, 60, 100, 200, 400, 800):
    print('   hy+%-4d = %s' % (dy, tuple(arr[hr.top - wr.top + dy, hr.left - wr.left + 400])))

targets = [('启用', u.GetDlgItem(h, 5092)), ('AI过滤', u.GetDlgItem(h, 6093)), ('AI研判', u.GetDlgItem(host, 6094))]
for name, b in targets:
    if not b:
        print('%s: 未找到' % name)
        continue
    r = wt.RECT()
    u.GetWindowRect(b, ctypes.byref(r))
    x0, y0, w, hh = r.left - wr.left, r.top - wr.top, r.right - r.left, r.bottom - r.top
    midy = y0 + hh // 2
    print('%s id=%d 设计(x=%.0f y=%.0f w=%.0f h=%.0f)' % (name, u.GetDlgCtrlID(b), x0 / 2.5, y0 / 2.5, w / 2.5, hh / 2.5))
    print('   左外3px=%s 左内2px=%s 左内12px=%s 中心=%s 右内2px=%s 右外3px=%s 上方2px=%s 下方2px=%s'
          % (tuple(arr[midy, x0 - 3]), tuple(arr[midy, x0 + 2]), tuple(arr[midy, x0 + 12]),
             tuple(arr[midy, x0 + w // 2]), tuple(arr[midy, x0 + w - 2]), tuple(arr[midy, x0 + w + 3]),
             tuple(arr[y0 - 2, x0 + w // 2]), tuple(arr[y0 + hh + 2, x0 + w // 2])))

for cid, name in ((6091, '实时信息标签'), (6095, '预警信息标签')):
    b = u.GetDlgItem(host, cid)
    r = wt.RECT()
    u.GetWindowRect(b, ctypes.byref(r))
    x0, y0, w, hh = r.left - wr.left, r.top - wr.top, r.right - r.left, r.bottom - r.top
    midy = y0 + hh // 2
    print('%s 设计(x=%.0f y=%.0f w=%.0f) 左外=%s 框内左端=%s 框内中=%s 右端内=%s 右外=%s'
          % (name, x0 / 2.5, y0 / 2.5, w / 2.5, tuple(arr[midy, x0 - 3]), tuple(arr[midy, x0 + 3]),
             tuple(arr[midy, x0 + w // 2]), tuple(arr[midy, x0 + w - 3]), tuple(arr[midy, x0 + w + 3])))

# 信息流开关按钮（» 信息流）当前位置与尺寸
if mg:
    r = wt.RECT()
    u.GetWindowRect(mg, ctypes.byref(r))
    print('信息流开关 id=%d 设计(x=%.0f y=%.0f w=%.0f h=%.0f) 文本=%r'
          % (u.GetDlgCtrlID(mg), (r.left - wr.left) / 2.5, (r.top - wr.top) / 2.5,
             (r.right - r.left) / 2.5, (r.bottom - r.top) / 2.5, txt(mg)))

subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
print('已结束程序')
