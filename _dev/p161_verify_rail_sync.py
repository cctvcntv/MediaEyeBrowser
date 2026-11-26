# -*- coding: utf-8 -*-
"""p161: 验证「右栏实时信息随采集刷新」+「滚动不漏采」
每滚一屏记录：DB 条数 / 右栏 ListView 行数（应大致等于 min(DB,80)）
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import sqlite3
import subprocess
import time

u = ctypes.windll.user32
u.SetProcessDPIAware()
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
DB = os.path.join(ROOT, 'mediaeye.db')

subprocess.run(['powershell', '-NoProfile', '-Command',
                'Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force'],
               capture_output=True)
time.sleep(3)
env = dict(os.environ, MEB_TEST_PANEL_CMD='1')
subprocess.Popen([os.path.join(ROOT, 'MediaEyeBrowser.exe')], cwd=ROOT, env=env)
t0 = time.time()
hwnd = 0
while time.time() - t0 < 30:
    hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
    if hwnd:
        break
    time.sleep(0.2)
time.sleep(8)
u.ShowWindow(hwnd, 9)
time.sleep(0.5)
u.SetForegroundWindow(hwnd)
time.sleep(0.8)


def post(cmd, p, w=1.2):
    json.dump({'cmd': cmd, 'params': p}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(w)


def dbn():
    c = sqlite3.connect(DB)
    v = c.execute('SELECT COUNT(*) FROM posts').fetchone()[0]
    c.close()
    return v


def rail():
    found = {}

    def cb(h, l):
        cid = u.GetDlgCtrlID(h)
        if cid == 6101:
            found[cid] = h
        return True

    u.EnumChildWindows(hwnd, ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
    return {k: u.SendMessageW(v, 0x1004, 0, 0) for k, v in found.items()}


# 展开右栏
u.SendMessageW(hwnd, 0x0111, 5090, 0)
time.sleep(1.5)

post('open_url', {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'}, 2.0)
time.sleep(12)
rc = wt.RECT()
u.GetWindowRect(hwnd, ctypes.byref(rc))
u.SetCursorPos((rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2)
time.sleep(0.5)

print('起始: DB=%d 右栏=%s' % (dbn(), rail()))
for i in range(5):
    u.mouse_event(0x0800, 0, 0, -420, 0)
    time.sleep(2.2)
    print('  滚第%d屏后: DB=%d 右栏=%s' % (i + 1, dbn(), rail()))
time.sleep(5)
d, r = dbn(), rail()
rows = r.get(6101, 0)
ok = d > 0 and rows == min(d, 80)
print('结束: DB=%d 右栏=%d → %s' % (d, rows, 'PASS 右栏与库一致' if ok else 'WARN 右栏与库不一致'))
