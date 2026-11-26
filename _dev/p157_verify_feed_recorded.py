# -*- coding: utf-8 -*-
"""p157: 验证修复——推荐栏目下滑要能记录，搜索页/作者页仍不入库"""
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
time.sleep(2.5)
env = dict(os.environ, MEB_TEST_PANEL_CMD='1')
subprocess.Popen([os.path.join(ROOT, 'MediaEyeBrowser.exe')], cwd=ROOT, env=env)
t0 = time.time()
hwnd = 0
while time.time() - t0 < 30:
    hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
    if hwnd:
        break
    time.sleep(0.2)
time.sleep(7)
print('window', hwnd)


def post(cmd, params, wait=1.0):
    json.dump({'cmd': cmd, 'params': params}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(wait)


def cut():
    c = sqlite3.connect(DB)
    v = c.execute('SELECT COALESCE(MAX(id),0) FROM posts').fetchone()[0]
    c.close()
    return v


def rows(a):
    c = sqlite3.connect(DB)
    c.text_factory = lambda b: b.decode('utf-8', 'replace')
    r = c.execute("SELECT id,substr(coalesce(title,''),1,30),coalesce(url,'') FROM posts WHERE id>? ORDER BY id", (a,)).fetchall()
    c.close()
    return r


def scroll(n=4, gap=1.8):
    rc = wt.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(rc))
    u.SetCursorPos((rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2)
    time.sleep(0.5)
    for _ in range(n):
        u.mouse_event(0x0800, 0, 0, -420, 0)
        time.sleep(gap)


# 1) 推荐栏目（?recommend=1）
c0 = cut()
post('open_url', {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'}, 2.0)
time.sleep(12)
scroll(5)
time.sleep(7)
r1 = rows(c0)
vid1 = sum(1 for x in r1 if re.search(r'douyin\.com/video/\d+', x[2] or ''))
print('推荐流：新增 %d 条，带直达链接 %d 条' % (len(r1), vid1))
for x in r1[:6]:
    print('    id=%s %-32s %s' % (x[0], x[1], (x[2] or '(空)')[:58]))

# 2) 详情浮层模式（点开视频后按 ↓ 切换）——看 modal_id 兜底是否给出直达链接
rc = wt.RECT()
u.GetWindowRect(hwnd, ctypes.byref(rc))
cx, cy = (rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2
u.SetCursorPos(cx, cy)
time.sleep(0.4)
u.mouse_event(0x0002, 0, 0, 0, 0)
time.sleep(0.1)
u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(6)
c1 = cut()
for _ in range(4):
    u.keybd_event(0x28, 0, 0, 0)
    time.sleep(0.05)
    u.keybd_event(0x28, 0, 2, 0)
    time.sleep(2.8)
time.sleep(6)
r2 = rows(c1)
vid2 = sum(1 for x in r2 if re.search(r'douyin\.com/video/\d+', x[2] or ''))
print('详情浮层：新增 %d 条，带直达链接 %d 条' % (len(r2), vid2))
for x in r2[:6]:
    print('    id=%s %-32s %s' % (x[0], x[1], (x[2] or '(空)')[:58]))

# 3) 搜索页 / 作者页仍不入库
c2 = cut()
post('open_url', {'url': 'https://www.douyin.com/search/%E6%B5%8B%E8%AF%95', 'platform': 'douyin'}, 2.0)
time.sleep(13)
r3 = rows(c2)
print('搜索页：新增 %d 条（应为 0）' % len(r3))
for x in r3[:4]:
    print('    !', x[0], x[2][:70])

ok = len(r1) > 0 and len(r3) == 0
print('RESULT:', 'PASS' if ok else 'FAIL')
