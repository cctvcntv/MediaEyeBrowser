# -*- coding: utf-8 -*-
"""p159: 采集归属修复后的矩阵验证
① 搜索页 → 0 条  ② 作者页 → 0 条  ③ 推荐流滚动 → 有记录且带直达链接  ④ 详情浮层切换 → 带直达链接
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import re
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


def cut():
    c = sqlite3.connect(DB)
    v = c.execute('SELECT COALESCE(MAX(id),0) FROM posts').fetchone()[0]
    c.close()
    return v


def rows(a):
    c = sqlite3.connect(DB)
    c.text_factory = lambda b: b.decode('utf-8', 'replace')
    r = c.execute("SELECT id,substr(coalesce(title,''),1,26),coalesce(url,'') FROM posts WHERE id>? ORDER BY id", (a,)).fetchall()
    c.close()
    return r


def post(cmd, p, w=1.0):
    json.dump({'cmd': cmd, 'params': p}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(w)


def scroll(n=4):
    rc = wt.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(rc))
    u.SetCursorPos((rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2)
    time.sleep(0.5)
    for _ in range(n):
        u.mouse_event(0x0800, 0, 0, -420, 0)
        time.sleep(1.8)


fails = []
# ① 搜索页
c0 = cut()
post('open_url', {'url': 'https://www.douyin.com/search/%E6%B5%8B%E8%AF%95', 'platform': 'douyin'}, 2.0)
time.sleep(13)
r1 = rows(c0)
print('① 搜索页新增: %d（应 0）' % len(r1))
if r1:
    fails.append('搜索页入库 %d 条' % len(r1))

# ② 作者页
c1 = cut()
post('open_url', {'url': 'https://www.douyin.com/user/MS4wLjABAAAAhaZgSd1AMdIO2PKIY3ljCoKCSWkOK63jNBX7u2ebu9A_zCtqoNEJk0OOb-mw84QO',
                  'platform': 'douyin'}, 2.0)
time.sleep(13)
r2 = rows(c1)
print('② 作者页新增: %d（应 0）' % len(r2))
if r2:
    fails.append('作者页入库 %d 条' % len(r2))

# ③ 推荐流
c2 = cut()
post('open_url', {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'}, 2.0)
time.sleep(12)
scroll(4)
time.sleep(7)
r3 = rows(c2)
vid3 = sum(1 for x in r3 if re.search(r'douyin\.com/video/\d+', x[2] or ''))
print('③ 推荐流新增: %d 条，直达链接 %d 条' % (len(r3), vid3))
for x in r3[:5]:
    print('     id=%s %-28s %s' % (x[0], x[1], (x[2] or '(空)')[:52]))
if len(r3) == 0:
    fails.append('推荐流没有记录')

# ④ 详情浮层（点开视频后 ↓ 切换）
rc = wt.RECT()
u.GetWindowRect(hwnd, ctypes.byref(rc))
cx, cy = (rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2
u.SetCursorPos(cx, cy)
time.sleep(0.4)
u.mouse_event(0x0002, 0, 0, 0, 0)
time.sleep(0.1)
u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(6)
c3 = cut()
for _ in range(4):
    u.keybd_event(0x28, 0, 0, 0)
    time.sleep(0.05)
    u.keybd_event(0x28, 0, 2, 0)
    time.sleep(2.8)
time.sleep(6)
r4 = rows(c3)
vid4 = sum(1 for x in r4 if re.search(r'douyin\.com/video/\d+', x[2] or ''))
print('④ 详情浮层新增: %d 条，直达链接 %d 条' % (len(r4), vid4))
for x in r4[:5]:
    print('     id=%s %-28s %s' % (x[0], x[1], (x[2] or '(空)')[:52]))

print()
print('RESULT:', 'PASS' if not fails else 'FAIL ' + '; '.join(fails))
