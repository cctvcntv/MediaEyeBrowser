# -*- coding: utf-8 -*-
"""p155: 验证「搜索页/个人页不再被当成视频记录」，正常视频仍带直达链接"""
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
env = dict(os.environ, MEB_TEST_PANEL_CMD='1', MEB_TRACE_EXTRACT='1')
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


def cutoff():
    c = sqlite3.connect(DB)
    v = c.execute('SELECT COALESCE(MAX(id),0) FROM posts').fetchone()[0]
    c.close()
    return v


def rows_after(a):
    c = sqlite3.connect(DB)
    c.text_factory = lambda b: b.decode('utf-8', 'replace')
    r = c.execute("SELECT id,substr(coalesce(title,''),1,26),coalesce(url,'') FROM posts WHERE id>? ORDER BY id", (a,)).fetchall()
    c.close()
    return r


# 阶段1：打开抖音搜索页 → 不应新增记录
c1 = cutoff()
post('open_url', {'url': 'https://www.douyin.com/search/%E6%B5%8B%E8%AF%95', 'platform': 'douyin'}, 2.0)
time.sleep(14)
r1 = rows_after(c1)
print('搜索页阶段新增记录: %d 条' % len(r1))
for x in r1[:4]:
    print('    ', x)

# 阶段2：打开推荐流并滚动 → 应新增记录且都带 /video/ 直达链接
post('open_url', {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'}, 2.0)
time.sleep(12)
rc = wt.RECT()
u.GetWindowRect(hwnd, ctypes.byref(rc))
u.SetCursorPos((rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2)
time.sleep(0.5)
for _ in range(4):
    u.mouse_event(0x0800, 0, 0, -420, 0)
    time.sleep(1.8)
time.sleep(6)
r2 = rows_after(c1)
print('全部新增: %d 条' % len(r2))
for x in r2[:8]:
    print('    id=%s %-28s %s' % (x[0], x[1], (x[2] or '(空)')[:60]))
vid = sum(1 for x in r2 if re.search(r'douyin\.com/video/\d+', x[2] or ''))
non = [x for x in r2 if x[2] and not re.search(r'douyin\.com/video/\d+', x[2])]
print('带直达 /video/ 链接: %d / %d' % (vid, len(r2)))
print('非直达链接（应为 0）:', len(non))
for x in non[:5]:
    print('    !', x[0], x[2][:70])
print('RESULT:', 'PASS' if (len(r1) == 0 and vid == len(r2) and len(r2) > 0) else 'FAIL')
