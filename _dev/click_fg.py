# -*- coding: utf-8 -*-
import sys, time, ctypes
sys.path.insert(0, '_dev')
import cap as capm
from ctypes import wintypes as wt
pid = int(open('_dev/pid.txt', encoding='utf-16').read().strip())
u = ctypes.WinDLL('user32')
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool
u.GetForegroundWindow.restype = wt.HWND
u.GetWindowThreadProcessId.restype = wt.DWORD
k = ctypes.WinDLL('kernel32')
k.GetCurrentThreadId.restype = wt.DWORD
best_h, best_a = None, 0
for h in capm.find(pid=pid):
    if not u.IsWindowVisible(h):
        continue
    r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
    a = (r.right - r.left) * (r.bottom - r.top)
    if a > best_a:
        best_a, best_h = a, h
fg = u.GetForegroundWindow()
print('best', hex(best_h), 'foreground', hex(fg), 'equal', fg == best_h)
# 强制激活：AttachThreadInput + SetForegroundWindow + 顶部鼠标单击
tid = u.GetWindowThreadProcessId(best_h, None)
ctid = k.GetCurrentThreadId()
u.AttachThreadInput(tid, ctid, True)
u.SetForegroundWindow(best_h)
u.BringWindowToTop(best_h)
u.AttachThreadInput(tid, ctid, False)
time.sleep(0.9)
print('after:', hex(u.GetForegroundWindow()))
MOUSEEVENTF_MOVE = 0x0001; MOUSEEVENTF_LEFTDOWN = 0x0002; MOUSEEVENTF_LEFTUP = 0x0004
u.mouse_event(MOUSEEVENTF_MOVE, 70, 365, 0, 0)
u.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
u.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
time.sleep(1.4)
capm.cap(best_h, 'shots/p16_fg.png')
print('clicked')
