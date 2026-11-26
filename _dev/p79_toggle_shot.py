# -*- coding: utf-8 -*-
"""在已运行的应用上发 WM_COMMAND 切换右栏展开，并截图"""
import ctypes
import ctypes.wintypes as wt
import os
import sys
import time

ctypes.windll.user32.SetProcessDPIAware()
u32 = ctypes.windll.user32
OUT = sys.argv[1] if len(sys.argv) > 1 else r'D:\AIbrower\MediaEyeBrowser\shots\p78_right.png'
CMD = int(sys.argv[2]) if len(sys.argv) > 2 else 5090        # ID_BM_MANAGE
hwnd = u32.FindWindowW('MediaEyeBrowserClass', None)
if not hwnd:
    print('WINDOW NOT FOUND'); sys.exit(1)
u32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002)
u32.SetForegroundWindow(hwnd)
u32.SendMessageW(hwnd, 0x0111, CMD, 0)
time.sleep(1.5)

from PIL import ImageGrab
rc = wt.RECT()
u32.GetWindowRect(hwnd, ctypes.byref(rc))
img = ImageGrab.grab(bbox=(rc.left, rc.top, rc.right, rc.bottom))
img.save(OUT)
print('SAVED', OUT, img.size)
