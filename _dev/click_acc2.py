# -*- coding: utf-8 -*-
import sys, time, ctypes
sys.path.insert(0, '_dev')
import cap as capm
from ctypes import wintypes as wt
pid = int(open('_dev/pid.txt', encoding='utf-16').read().strip())
wins = capm.find(pid=pid)
# 选最大可见主窗（含标题），不取第一个
u = ctypes.WinDLL('user32')
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool
def best():
    best_h, best_a = None, 0
    for h in wins:
        if not u.IsWindowVisible(h):
            continue
        r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
        a = (r.right - r.left) * (r.bottom - r.top)
        if a > best_a:
            best_a, best_h = a, h
    return best_h
h = best()
print('hwnd', hex(h))
u.SetForegroundWindow(h)
time.sleep(0.6)
# SendInput 真实点击（屏幕坐标）
MOUSEEVENTF_MOVE = 0x0001; MOUSEEVENTF_LEFTDOWN = 0x0002; MOUSEEVENTF_LEFTUP = 0x0004
u.mouse_event(MOUSEEVENTF_MOVE, 93, 358, 0, 0)
u.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
u.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
time.sleep(2.5)
capm.cap(h, 'shots/p16_accounts3.png')
print('ok')
