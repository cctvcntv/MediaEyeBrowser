# -*- coding: utf-8 -*-
import sys, ctypes, time
sys.path.insert(0, '_dev')
import cap as capm
from ctypes import wintypes as wt
pid = int(open('_dev/pid.txt', encoding='utf-16').read().strip())
u = ctypes.WinDLL('user32')
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool
u.IsIconic.restype = ctypes.c_bool
u.GetClientRect.restype = ctypes.c_bool
best_h, best_a = None, 0
for h in capm.find(pid=pid):
    if not u.IsWindowVisible(h):
        continue
    r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
    a = (r.right - r.left) * (r.bottom - r.top)
    if a > best_a:
        best_a, best_h = a, h
print('hwnd', hex(best_h), 'iconic', u.IsIconic(best_h))
if u.IsIconic(best_h):
    u.ShowWindow(best_h, 9)  # SW_RESTORE
    time.sleep(1)
c = wt.RECT(); u.GetClientRect(best_h, ctypes.byref(c))
print('client', c.right, c.bottom)
u.SetForegroundWindow(best_h)
time.sleep(0.8)
capm.cap(best_h, 'shots/p16_acc5.png')
print('done')
