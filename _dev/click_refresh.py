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
u.SetForegroundWindow(h)
time.sleep(0.5)
MOUSEEVENTF_MOVE = 0x0001; MOUSEEVENTF_LEFTDOWN = 0x0002; MOUSEEVENTF_LEFTUP = 0x0004
# 刷新按钮：账号列表卡右上（vision: 浅蓝循环箭头按钮，约 y≈? 列表卡 h3 行）
# 从截图估算：账号列表卡在内容顶部下方（警示条上方），按钮约 (1290, 275)
u.mouse_event(MOUSEEVENTF_MOVE, 1290, 275, 0, 0)
u.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
u.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
print('clicked refresh btn ~ (1290,275)')
time.sleep(3.5)
capm.cap(h, 'shots/p16_refresh.png')
