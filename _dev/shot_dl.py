# -*- coding: utf-8 -*-
"""点击 📥 并截图（含 WebView2 默认下载界面）"""
import ctypes, subprocess, time, os
from ctypes import wintypes as wt
from PIL import Image, ImageGrab

PS = ['powershell', '-NoProfile', '-Command']
subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
time.sleep(2)
p = subprocess.Popen([r'D:\AIbrower\MediaEyeBrowser\MediaEyeBrowser.exe'],
                     cwd=r'D:\AIbrower\MediaEyeBrowser')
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

# 工具条右侧（四个按钮）特写
img0 = ImageGrab.grab(bbox=(wr.left + 3300, wr.top, wr.right, wr.top + 200), all_screens=True)
img0.resize((img0.width * 2, img0.height * 2), Image.LANCZOS).save('shots/dl_btn_2x.png')

c = u.GetDlgItem(h, 5112)
cr = wt.RECT()
u.GetWindowRect(c, ctypes.byref(cr))
cx, cy = (cr.left + cr.right) // 2, (cr.top + cr.bottom) // 2
u.SetCursorPos(cx, cy)
time.sleep(0.4)
u.mouse_event(0x0002, 0, 0, 0, 0)
time.sleep(0.08)
u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(3.5)
img = ImageGrab.grab(bbox=(wr.left, wr.top, wr.right, wr.top + 900), all_screens=True)
img.save('shots/dl_open.png')
print('已存 shots/dl_btn_2x.png、shots/dl_open.png')
subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
print('已结束程序')
