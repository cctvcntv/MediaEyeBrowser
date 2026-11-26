# -*- coding: utf-8 -*-
import sys, time, ctypes
sys.path.insert(0, '_dev')
import cap as capm
from ctypes import wintypes as wt
pid = int(open('_dev/pid.txt', encoding='utf-16').read().strip())
u = ctypes.WinDLL('user32')
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool
best_h, best_a = None, 0
for h in capm.find(pid=pid):
    if not u.IsWindowVisible(h):
        continue
    r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
    a = (r.right - r.left) * (r.bottom - r.top)
    if a > best_a:
        best_a, best_h = a, h
h = best_h
r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
u.SetForegroundWindow(h)
time.sleep(0.7)
MOUSEEVENTF_MOVE = 0x0001; MOUSEEVENTF_LEFTDOWN = 0x0002; MOUSEEVENTF_LEFTUP = 0x0004
u.mouse_event(MOUSEEVENTF_MOVE, r.left + 70, r.top + 365, 0, 0)
u.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
u.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
time.sleep(2.5)
capm.cap(h, 'shots/p16_acc5.png')
print('clicked', r.left + 70, r.top + 365)
