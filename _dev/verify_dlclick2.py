# -*- coding: utf-8 -*-
"""单次点击 → 统计 dl: 行数（确认是否重复触发）"""
import ctypes, subprocess, time, os
from ctypes import wintypes as wt

PS = ['powershell', '-NoProfile', '-Command']
subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
time.sleep(2)
dbg = r'D:\AIbrower\MediaEyeBrowser\mobile_debug.log'
if os.path.exists(dbg):
    os.remove(dbg)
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
c = u.GetDlgItem(h, 5112)
cr = wt.RECT()
u.GetWindowRect(c, ctypes.byref(cr))
cx, cy = (cr.left + cr.right) // 2, (cr.top + cr.bottom) // 2
u.SetCursorPos(cx, cy)
time.sleep(0.4)
u.mouse_event(0x0002, 0, 0, 0, 0)
time.sleep(0.08)
u.mouse_event(0x0004, 0, 0, 0, 0)
print('已单次点击 📥 @(%d,%d)，等待 5s' % (cx, cy))
time.sleep(5)
lines = []
if os.path.exists(dbg):
    with open(dbg, 'rb') as f:
        lines = [l for l in f.read().decode('utf-8', errors='replace').splitlines() if 'dl:' in l]
print('dl: 日志行数 =', len(lines))
for l in lines:
    print('  ', l)
# 再点一次（应关闭）
u.SetCursorPos(cx, cy)
time.sleep(0.4)
u.mouse_event(0x0002, 0, 0, 0, 0)
time.sleep(0.08)
u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(4)
with open(dbg, 'rb') as f:
    lines = [l for l in f.read().decode('utf-8', errors='replace').splitlines() if 'dl:' in l]
print('第二次点击后 dl: 行数 =', len(lines))
for l in lines:
    print('  ', l)
subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
