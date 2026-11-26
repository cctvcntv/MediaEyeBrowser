# -*- coding: utf-8 -*-
import sys, time, ctypes
sys.path.insert(0, '_dev')
import cap as capm
from ctypes import wintypes as wt
pid = int(open('_dev/pid.txt', encoding='utf-16').read().strip())
h = capm.find(pid=pid)[0]
u = ctypes.WinDLL('user32')
u.SetForegroundWindow(h)
def click(x, y):
    lp = (y << 16) | (x & 0xFFFF)
    u.PostMessageW(h, 0x0201, 1, lp)
    u.PostMessageW(h, 0x0202, 0, lp)
click(93, 268)   # 自动浏览
time.sleep(2)
capm.cap(h, 'shots/p15_browse2.png')
print('ok')
