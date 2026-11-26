# -*- coding: utf-8 -*-
"""验证：右栏两个小节标签（靠右）+ AI研判 灰框消失"""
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


# 展开右栏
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

for cid in (6091, 6095, 6094):
    b = u.GetDlgItem(host, cid) if host else None
    if not b:
        print('id=%d 未找到' % cid)
        continue
    r = wt.RECT()
    u.GetWindowRect(b, ctypes.byref(r))
    print('id=%-5d 设计 x=%6.1f y=%6.1f w=%6.1f h=%5.1f 文本=%r 可见=%s'
          % (cid, (r.left - wr.left) / 2.5, (r.top - wr.top) / 2.5,
             (r.right - r.left) / 2.5, (r.bottom - r.top) / 2.5, txt(b), bool(u.IsWindowVisible(b))))

img = ImageGrab.grab(bbox=(wr.left, wr.top, wr.right, wr.top + 2300), all_screens=True)
img.save('shots/right_after.png')
arr = np.asarray(img.convert('RGB'), dtype=int)
# 面板底色（右栏中部取样）
host_r = wt.RECT()
u.GetWindowRect(host, ctypes.byref(host_r))
hx, hy = host_r.left - wr.left, host_r.top - wr.top
panel_bg = tuple(arr[hy + 1000, hx + 700])
print('面板底色 =', panel_bg)
j = u.GetDlgItem(host, 6094)
jr = wt.RECT()
u.GetWindowRect(j, ctypes.byref(jr))
jy = jr.top - wr.top + (jr.bottom - jr.top) // 2
scan = [(x - (jr.left - wr.left), tuple(arr[jy, x])) for x in range(jr.left - wr.left - 20, jr.left - wr.left + 70, 10)]
print('AI研判 行扫描（相对按钮左缘, 颜色）:', scan)
inside = tuple(arr[jy, jr.left - wr.left + 5])
print('按钮内左侧像素 = %s ；面板底色 = %s ；差异 = %d（越小越"无框"）'
      % (inside, panel_bg, sum(abs(int(a) - int(b)) for a, b in zip(inside, panel_bg))))

# 标签文字是否真的画出来了（右侧暗像素）
for cid, name in ((6091, '实时信息'), (6095, '预警信息')):
    b = u.GetDlgItem(host, cid)
    r = wt.RECT()
    u.GetWindowRect(b, ctypes.byref(r))
    sub = arr[r.top - wr.top + 6:r.bottom - wr.top - 6, r.right - wr.left - 200:r.right - wr.left - 6]
    dark = int((sub.mean(axis=2) < 150).sum())
    print('%s 标签区域内暗像素(文字) = %d' % (name, dark))

subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
print('已结束程序')
