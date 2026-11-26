# -*- coding: utf-8 -*-
"""验证：①★/Ctrl+D 弹窗 ②AI研判灰框消失 ③标签ⓘ图标 ④圆形信息图标"""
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
main = None
tops = []


@ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
def cb(h, l):
    pp = wt.DWORD()
    u.GetWindowThreadProcessId(h, ctypes.byref(pp))
    if pp.value == p.pid and u.IsWindowVisible(h):
        r = wt.RECT()
        u.GetWindowRect(h, ctypes.byref(r))
        b = ctypes.create_unicode_buffer(64); u.GetClassNameW(h, b, 64)
        t = ctypes.create_unicode_buffer(128); u.GetWindowTextW(h, t, 128)
        tops.append((h, b.value, t.value, (r.right - r.left) * (r.bottom - r.top)))
    return True


def list_tops():
    tops.clear()
    u.EnumWindows(cb, 0)
    return list(tops)


list_tops()
main = max(tops, key=lambda x: x[3])[0]
u.SetForegroundWindow(main)
time.sleep(0.8)
print('点击前顶层窗口:', [(t[1], t[2][:20]) for t in tops])

# ① 点 ★ 收藏按钮（2007）
star = u.GetDlgItem(main, 2007)
if star:
    r = wt.RECT(); u.GetWindowRect(star, ctypes.byref(r))
    cx, cy = (r.left + r.right) // 2, (r.top + r.bottom) // 2
    u.SetCursorPos(cx, cy); time.sleep(0.3)
    u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.06)
    u.mouse_event(0x0004, 0, 0, 0, 0); time.sleep(1.6)
    after = list_tops()
    print('点击 ★ 后顶层窗口:', [(t[1], t[2][:20]) for t in after])
    new = [t for t in after if t[0] not in [x[0] for x in tops]]
    print('新增窗口数 =', len(new), '→', [(t[1], t[2][:20], t[3]) for t in new])
    # 关闭对话框（Esc）
    u.keybd_event(0x1B, 0, 0, 0); time.sleep(0.1); u.keybd_event(0x1B, 0, 2, 0)
    time.sleep(1.0)

# 展开右栏
mg = None
for cid in range(5000, 5120):
    b = u.GetDlgItem(main, cid)
    if b:
        bb = ctypes.create_unicode_buffer(64); u.GetWindowTextW(b, bb, 64)
        if '信息流' in bb.value or u.GetDlgCtrlID(b) == 5090:
            mg = b; break
if mg is None:
    mg = u.GetDlgItem(main, 5090)
mr = wt.RECT(); u.GetWindowRect(mg, ctypes.byref(mr))
print('信息流开关: id=%d 物理(%d,%d %dx%d)' % (u.GetDlgCtrlID(mg), mr.left, mr.top, mr.right - mr.left, mr.bottom - mr.top))
u.SetCursorPos((mr.left + mr.right) // 2, (mr.top + mr.bottom) // 2); time.sleep(0.3)
u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.06)
u.mouse_event(0x0004, 0, 0, 0, 0); time.sleep(1.5)
u.SetCursorPos(600, 1500); time.sleep(1.0)

wr = wt.RECT(); u.GetWindowRect(main, ctypes.byref(wr))
host = None
c = u.GetWindow(main, 5)
while c:
    r = wt.RECT(); u.GetWindowRect(c, ctypes.byref(r))
    if u.IsWindowVisible(c) and abs((r.right - r.left) - 750) < 20 and (r.left - wr.left) > 2800:
        host = c; break
    c = u.GetWindow(c, 2)

img = ImageGrab.grab(bbox=(wr.left, wr.top, wr.right, wr.top + 2300), all_screens=True)
img.save('shots/after_batch.png')
arr = np.asarray(img.convert('RGB'), dtype=int)


def sym(c):
    r, g, b = int(c[0]), int(c[1]), int(c[2])
    if abs(r - 255) < 6 and abs(g - 253) < 6: return 'W'
    if abs(r - 241) < 5 and abs(g - 230) < 5: return 'B'
    if abs(r - 240) < 4 and abs(g - 240) < 4 and abs(b - 240) < 4: return 'G'
    if r < 200: return '#'
    return '.'


def show(name, b, pad=6):
    r = wt.RECT(); u.GetWindowRect(b, ctypes.byref(r))
    x0, y0 = r.left - wr.left, r.top - wr.top
    w, hh = r.right - r.left, r.bottom - r.top
    print('=== %s (%.0f,%.0f %dx%d phys) ===' % (name, x0 / 2.5, y0 / 2.5, w, hh))
    for y in range(y0 - pad, y0 + hh + pad, 3):
        print('   ' + ''.join(sym(arr[y, x]) for x in range(x0 - pad, x0 + w + pad, 3)))


if host:
    show('AI研判', u.GetDlgItem(host, 6094))
    show('启用', u.GetDlgItem(main, 5092))
    show('实时信息标签', u.GetDlgItem(host, 6091))
show('信息流圆图标', u.GetDlgItem(main, 5090))

subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
print('已结束程序')
