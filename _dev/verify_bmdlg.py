# -*- coding: utf-8 -*-
"""验证：浏览模式下 ★/Ctrl+D 弹出收藏框，位置在屏内且像素确实是对话框"""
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
        r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
        b = ctypes.create_unicode_buffer(64); u.GetClassNameW(h, b, 64)
        t = ctypes.create_unicode_buffer(128); u.GetWindowTextW(h, t, 128)
        tops.append((h, b.value, t.value, (r.left, r.top, r.right, r.bottom)))
    return True


u.EnumWindows(cb, 0)
main = max(tops, key=lambda x: (x[3][2] - x[3][0]) * (x[3][3] - x[3][1]))[0]
u.SetForegroundWindow(main)
time.sleep(0.8)
wr = wt.RECT(); u.GetWindowRect(main, ctypes.byref(wr))
print('主窗 =', (wr.left, wr.top, wr.right, wr.bottom))


def click(hwnd):
    r = wt.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
    u.SetCursorPos((r.left + r.right) // 2, (r.top + r.bottom) // 2); time.sleep(0.3)
    u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.06)
    u.mouse_event(0x0004, 0, 0, 0, 0); time.sleep(1.2)


def find_dlg():
    tops.clear(); u.EnumWindows(cb, 0)
    return next((t for t in tops if 'BmDlg' in t[1]), None)


bm = None
for cid in range(5000, 5090):
    b = u.GetDlgItem(main, cid)
    if b:
        bb = ctypes.create_unicode_buffer(64); u.GetWindowTextW(b, bb, 64)
        if bb.value:
            bm = b; break
print('点收藏项 id=%d' % (cid if bm else -1,))
if bm:
    click(bm); time.sleep(6)

# --- A) 点 ★ ---
click(u.GetDlgItem(main, 2007)); time.sleep(1.2)
d = find_dlg()
if d:
    h, cls, t, r = d
    print('A) ★ → %s "%s" rect=%s 尺寸=%dx%d 在屏内=%s 前台=%s'
          % (cls, t, r, r[2] - r[0], r[3] - r[1],
             (r[0] >= wr.left and r[1] >= 0 and r[2] <= 3840 and r[3] <= 2400), u.GetForegroundWindow() == h))
    print('   中心点窗口 =', u.WindowFromPoint(wt.POINT((r[0] + r[2]) // 2, (r[1] + r[3]) // 2)) == h)
    u.keybd_event(0x1B, 0, 0, 0); time.sleep(0.1); u.keybd_event(0x1B, 0, 2, 0); time.sleep(1.2)
else:
    print('A) ★ → 未找到对话框 ✗')

# --- B) Ctrl+D ---
u.SetForegroundWindow(main); time.sleep(0.5)
u.keybd_event(0x11, 0, 0, 0); u.keybd_event(0x44, 0, 0, 0)
time.sleep(0.06)
u.keybd_event(0x44, 0, 2, 0); u.keybd_event(0x11, 0, 2, 0)
time.sleep(1.2)
d = find_dlg()
if d:
    h, cls, t, r = d
    print('B) Ctrl+D → %s "%s" rect=%s 在屏内=%s' % (cls, t, r, r[0] >= 0 and r[2] <= 3840 and r[3] <= 2400))
    img = ImageGrab.grab(bbox=(max(0, r[0]), max(0, r[1]), min(3840, r[2]), min(2400, r[3])), all_screens=True)
    img.save('shots/bmdlg_ok.png')
    arr = np.asarray(img.convert('RGB'), dtype=int)
    print('   对话框区域平均色 = %s 尺寸 %s（网页区域会明显不同）' % (tuple(arr.reshape(-1, 3).mean(axis=0).astype(int)), img.size))
    # 逐行 ASCII 粗看：对话框应有标题栏/输入框/按钮
    sm = arr[::max(1, arr.shape[0] // 19), ::max(1, arr.shape[1] // 60)]
    for row in sm:
        print('   ' + ''.join('#' if c.mean() < 150 else ('.' if c.mean() < 235 else ' ') for c in row))
    u.keybd_event(0x1B, 0, 0, 0); time.sleep(0.1); u.keybd_event(0x1B, 0, 2, 0); time.sleep(0.8)
else:
    print('B) Ctrl+D → 未找到对话框 ✗')

subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
print('已结束程序')
