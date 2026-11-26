# -*- coding: utf-8 -*-
import sys, time, ctypes, os
sys.path.insert(0, '_dev')
import cap as capm
from ctypes import wintypes as wt
pid = int(open('_dev/pid.txt', encoding='utf-16').read().strip())
u = ctypes.WinDLL('user32')
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool
u.IsIconic.restype = ctypes.c_bool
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
out = sys.argv[1]
for i in range(6):
    try:
        capm.cap(best_h, out)
        print('captured', out, os.path.getsize(out))
        break
    except Exception as e:
        time.sleep(1)
