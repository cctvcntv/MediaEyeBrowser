# -*- coding: utf-8 -*-
"""复现 P2：反复点 5090（信息流开关）看进程何时/为何退出"""
import ctypes
import ctypes.wintypes as wt
import os
import subprocess
import sys
import time

u32 = ctypes.windll.user32
ROOT = r'D:\AIbrower\MediaEyeBrowser'
EXE = os.path.join(ROOT, 'MediaEyeBrowser.exe')
N = int(sys.argv[1]) if len(sys.argv) > 1 else 30

subprocess.run(['powershell', '-NoProfile', '-Command',
                'Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force'],
               capture_output=True)
time.sleep(2)
p = subprocess.Popen([EXE], cwd=ROOT)
time.sleep(8)
hwnd = u32.FindWindowW('MediaEyeBrowserClass', None)
print('hwnd', hwnd, 'pid', p.pid)
if not hwnd:
    print('NO WINDOW'); sys.exit(1)

btn = u32.GetDlgItem(hwnd, 5090)
print('btn 5090 =', btn)
if not btn:
    print('CONTROL MISSING'); sys.exit(1)

for i in range(N):
    t0 = time.time()
    u32.SendMessageW(btn, 0x00F5, 0, 0)      # BM_CLICK
    time.sleep(0.18)
    alive = p.poll() is None
    if not alive or not u32.IsWindow(hwnd):
        print('DIED at iteration', i + 1, 'elapsed', round(time.time() - t0, 2),
              'exit', p.poll())
        break
else:
    time.sleep(2)
    print('survived all', N, 'toggles; alive =', p.poll() is None)

log = os.path.join(ROOT, 'mobile_debug.log')
if os.path.exists(log):
    lines = open(log, encoding='utf-8', errors='replace').read().splitlines()
    print('--- last 12 log lines:')
    for l in lines[-12:]:
        print('   ', l[:160])
