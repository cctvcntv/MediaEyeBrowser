# -*- coding: utf-8 -*-
import sys, time, ctypes
sys.path.insert(0, '_dev')
import cap as capm
from ctypes import wintypes as wt
from PIL import Image
import numpy as np

pid = int(open('_dev/pid.txt', encoding='utf-16').read().strip())
u = ctypes.WinDLL('user32')
k = ctypes.WinDLL('kernel32')
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool
u.IsIconic.restype = ctypes.c_bool
u.GetForegroundWindow.restype = wt.HWND
u.GetWindowThreadProcessId.restype = wt.DWORD
u.SetWindowPos.restype = ctypes.c_bool
k.GetCurrentThreadId.restype = wt.DWORD
best_h, best_a = None, 0
for h in capm.find(pid=pid):
    if not u.IsWindowVisible(h):
        continue
    r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
    a = (r.right - r.left) * (r.bottom - r.top)
    if a > best_a:
        best_a, best_h = a, h
if u.IsIconic(best_h):
    u.ShowWindow(best_h, 9); time.sleep(1)
HWND_TOPMOST, HWND_NOTOPMOST = -1, -2
SWP_FLAGS = 0x0001 | 0x0002 | 0x0040  # NOSIZE|NOMOVE|SHOWWINDOW
u.SetWindowPos(best_h, HWND_TOPMOST, 0, 0, 0, 0, SWP_FLAGS)
time.sleep(0.8)
ctid = k.GetCurrentThreadId()
for _ in range(8):
    tid = u.GetWindowThreadProcessId(best_h, None)
    u.AttachThreadInput(tid, ctid, True)
    u.SetForegroundWindow(best_h); u.BringWindowToTop(best_h)
    u.AttachThreadInput(tid, ctid, False)
    time.sleep(0.25)
    if u.GetForegroundWindow() == best_h: break
print('fg ok:', u.GetForegroundWindow() == best_h)

MOUSEEVENTF_MOVE = 0x0001; MOUSEEVENTF_LEFTDOWN = 0x0002; MOUSEEVENTF_LEFTUP = 0x0004
def click(x, y):
    u.mouse_event(MOUSEEVENTF_MOVE, x, y, 0, 0)
    u.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    u.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
def shot(path):
    for _ in range(4):
        try:
            capm.cap(best_h, path); return True
        except Exception:
            time.sleep(0.8)
    return False

shot('shots/_b1.png')
base = np.asarray(Image.open('shots/_b1.png').convert('RGB'), dtype=int)
for y in (545, 555, 535, 565):
    click(70, y)
    time.sleep(1.4)
    if not shot('shots/_b2.png'):
        continue
    try:
        now = np.asarray(Image.open('shots/_b2.png').convert('RGB'), dtype=int)
    except Exception:
        continue
    d = float(np.abs(base - now).mean())
    print('y=%d diff=%.2f' % (y, d))
    if d > 2:
        print('CHANGED at y=%d' % y)
        break
else:
    print('still no change')
u.SetWindowPos(best_h, HWND_NOTOPMOST, 0, 0, 0, 0, SWP_FLAGS)  # 还原置顶
