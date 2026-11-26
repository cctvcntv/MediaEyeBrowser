# -*- coding: utf-8 -*-
"""诊断：浏览模式下点★，对话框的实际位置/可见性/z序/像素"""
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
u.WindowFromPoint.restype = wt.HWND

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
        tops.append((h, b.value, t.value, (r.left, r.top, r.right, r.bottom)))
    return True


u.EnumWindows(cb, 0)
main = max(tops, key=lambda x: (x[3][2] - x[3][0]) * (x[3][3] - x[3][1]))[0]
u.SetForegroundWindow(main)
time.sleep(0.8)
wr = wt.RECT()
u.GetWindowRect(main, ctypes.byref(wr))
print('主窗 %s' % ((wr.left, wr.top, wr.right, wr.bottom),))


def click(hwnd, dy_center=None):
    r = wt.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(r))
    cx, cy = (r.left + r.right) // 2, (r.top + r.bottom) // 2 if dy_center is None else r.top + dy_center
    u.SetCursorPos(cx, cy); time.sleep(0.3)
    u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.06)
    u.mouse_event(0x0004, 0, 0, 0, 0); time.sleep(1.0)
    return (cx, cy)


# 1) 点收藏栏第一个收藏项，进入浏览模式
bm = None
for cid in range(5000, 5090):
    b = u.GetDlgItem(main, cid)
    if b:
        bb = ctypes.create_unicode_buffer(64); u.GetWindowTextW(b, bb, 64)
        if bb.value:
            bm = b; print('收藏项 id=%d 文本=%r' % (cid, bb.value)); break
if bm:
    print('点击收藏项 @', click(bm))
    time.sleep(6)   # 等网页加载

# 2) 点 ★
star = u.GetDlgItem(main, 2007)
print('点 ★ @', click(star))
time.sleep(1.5)

tops.clear()
u.EnumWindows(cb, 0)
dlg = None
for h, cls, t, r in tops:
    print('  顶层窗口: class=%-22s title=%-14r rect=%s visible=%s' % (cls, t, r, bool(u.IsWindowVisible(h))))
    if 'BmDlg' in cls:
        dlg = h
if dlg:
    dr = wt.RECT()
    u.GetWindowRect(dlg, ctypes.byref(dr))
    print('对话框 rect=(%d,%d,%d,%d) 尺寸=%dx%d 前台=%s'
          % (dr.left, dr.top, dr.right, dr.bottom, dr.right - dr.left, dr.bottom - dr.top,
             u.GetForegroundWindow() == dlg))
    cx, cy = (dr.left + dr.right) // 2, (dr.top + dr.bottom) // 2
    print('对话框中心 (%d,%d) 处 WindowFromPoint = %s（应等于对话框 hwnd=%s）' % (cx, cy, u.WindowFromPoint(wt.POINT(cx, cy)), dlg))
    img = ImageGrab.grab(bbox=(0, 0, wr.right, wr.bottom), all_screens=True)
    img.save('shots/dlg_probe.png')
    arr = np.asarray(img.convert('RGB'), dtype=int)
    sub = arr[max(0, dr.top):dr.bottom, max(0, dr.left):dr.right]
    if sub.size:
        print('对话框矩形内平均色 = %s（若为网页内容色说明被 WebView2 盖住）' % (tuple(sub.reshape(-1, 3).mean(axis=0).astype(int)),))
    print('窗口矩形左上角像素 = %s' % (tuple(arr[dr.top + 3, dr.left + 3]),))
u.keybd_event(0x1B, 0, 0, 0); time.sleep(0.1); u.keybd_event(0x1B, 0, 2, 0)
time.sleep(0.8)
subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
print('已结束程序')
