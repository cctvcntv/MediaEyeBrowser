# -*- coding: utf-8 -*-
"""启动应用 + 截图（DPI aware + TOPMOST），用于 UI 改动目视校验"""
import ctypes
import os
import subprocess
import sys
import time

ctypes.windll.user32.SetProcessDPIAware()
u32 = ctypes.windll.user32
ROOT = r'D:\AIbrower\MediaEyeBrowser'
EXE = os.path.join(ROOT, 'MediaEyeBrowser.exe')
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'shots', 'ui_check.png')
WAIT = float(sys.argv[2]) if len(sys.argv) > 2 else 7.0

subprocess.run(['powershell', '-NoProfile', '-Command',
                'Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force'],
               capture_output=True)
time.sleep(2.0)
subprocess.Popen([EXE], cwd=ROOT)
time.sleep(WAIT)

hwnd = u32.FindWindowW('MediaEyeBrowserClass', None)
if not hwnd:
    print('WINDOW NOT FOUND')
    sys.exit(1)
u32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002)   # HWND_TOPMOST, NOSIZE|NOMOVE
u32.SetForegroundWindow(hwnd)
time.sleep(1.2)

from PIL import ImageGrab
rc = ctypes.wintypes.RECT() if hasattr(ctypes, 'wintypes') else None
import ctypes.wintypes as wt
rc = wt.RECT()
u32.GetWindowRect(hwnd, ctypes.byref(rc))
img = ImageGrab.grab(bbox=(rc.left, rc.top, rc.right, rc.bottom))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
img.save(OUT)
print('SAVED', OUT, img.size)
