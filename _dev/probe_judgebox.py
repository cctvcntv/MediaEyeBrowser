# -*- coding: utf-8 -*-
"""量测右栏面板：AI研判按钮底色 vs 面板背景色（找"灰色包围框"来源）"""
import ctypes, subprocess, time
from ctypes import wintypes as wt
from PIL import Image, ImageGrab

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

# 打开右栏
mg = None
for cid in range(5000, 5120):
    b = u.GetDlgItem(h, cid)
    if b:
        bb = ctypes.create_unicode_buffer(64)
        u.GetWindowTextW(b, bb, 64)
        if '信息流' in bb.value:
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
# 鼠标移开，避免 hover 干扰
u.SetCursorPos(600, 1200)
time.sleep(0.8)

# 找右栏宿主与其子控件
def kids(parent):
    out = []
    c = u.GetWindow(parent, 5)
    while c:
        r = wt.RECT()
        u.GetWindowRect(c, ctypes.byref(r))
        out.append((c, u.GetDlgCtrlID(c), r))
        c = u.GetWindow(c, 2)
    return out


host = None
for c, cid, r in kids(h):
    if u.IsWindowVisible(c) and abs((r.right - r.left) - 750) < 20 and (r.left - wr.left) > 2800:
        host = c
        break
print('右栏宿主 =', host)
img = ImageGrab.grab(bbox=(wr.left, wr.top, wr.right, wr.top + 2300), all_screens=True)
img.save('shots/right_before.png')
a = img.convert('RGB')

import numpy as np
arr = np.asarray(a, dtype=int)
if host:
    hr = wt.RECT()
    u.GetWindowRect(host, ctypes.byref(hr))
    hx, hy = hr.left - wr.left, hr.top - wr.top
    print('右栏物理矩形 x=%d y=%d w=%d h=%d' % (hx, hy, hr.right - hr.left, hr.bottom - hr.top))
    print('面板底色（宿主内取样）:', tuple(arr[hy + 200, hx + 700]), tuple(arr[hy + 700, hx + 700]))
    for c, cid, r in kids(host):
        if cid in (6094, 6092, 6101, 6102, 6001, 6003):
            bx, by = r.left - wr.left, r.top - wr.top
            inside = tuple(arr[by + (r.bottom - r.top) // 2, bx + (r.right - r.left) // 2])
            edge = tuple(arr[by + 4, bx + 6])
            print('   id=%-5d 物理(%4d,%4d %4dx%3d) 中心色=%s 左上内角色=%s' % (
                cid, bx, by, r.right - r.left, r.bottom - r.top, inside, edge))
    # 横向扫描 AI研判 那一行，看底色变化
    for c, cid, r in kids(host):
        if cid == 6094:
            by = r.top - wr.top + (r.bottom - r.top) // 2
            xs = [(x, tuple(arr[by, x])) for x in range(r.left - wr.left - 30, r.left - wr.left + 90, 12)]
            print('   AI研判行扫描:', xs)
subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
