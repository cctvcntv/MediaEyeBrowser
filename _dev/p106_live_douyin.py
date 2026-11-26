# -*- coding: utf-8 -*-
"""真机验证：抖音推荐流滚动 → 每个视频一条记录 + 评论区并入全文"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import sqlite3
import subprocess
import time

ctypes.windll.user32.SetProcessDPIAware()
u32 = ctypes.windll.user32
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
LOG = os.path.join(ROOT, 'mobile_debug.log')

subprocess.run(['powershell', '-NoProfile', '-Command',
                'Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force'],
               capture_output=True)
time.sleep(2)

env = dict(os.environ, MEB_TEST_PANEL_CMD='1')
subprocess.Popen([os.path.join(ROOT, 'MediaEyeBrowser.exe')], cwd=ROOT, env=env)
t0 = time.time()
hwnd = 0
while time.time() - t0 < 25:
    hwnd = u32.FindWindowW('MediaEyeBrowserClass', None)
    if hwnd:
        break
    time.sleep(0.2)
print('window', hwnd, '%.1fs' % (time.time() - t0))
time.sleep(6)

con = sqlite3.connect(os.path.join(ROOT, 'mediaeye.db'))
cutoff = con.execute('SELECT COALESCE(MAX(id),0) FROM posts').fetchone()[0]
con.close()
print('cutoff id =', cutoff)


def post(cmd, params):
    json.dump({'cmd': cmd, 'params': params}, open(CMD, 'w', encoding='utf-8'))
    u32.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(0.6)


open(LOG, 'w', encoding='utf-8').close()
post('open_url', {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'})
print('opened douyin recommend, waiting load...')
time.sleep(20)

# 滚动浏览（含评论区：抖音评论区在右侧浮层，滚动也会加载更多评论）
rc = wt.RECT()
u32.GetWindowRect(hwnd, ctypes.byref(rc))
cx, cy = (rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2
u32.SetCursorPos(cx, cy)
time.sleep(0.5)
for i in range(10):
    u32.mouse_event(0x0800, 0, 0, -360, 0)
    time.sleep(1.6)
print('scrolled 10x, waiting capture...')
time.sleep(12)

txt = open(LOG, encoding='utf-8', errors='replace').read().splitlines()
clines = [l for l in txt if l.startswith('content:')]
print('采集日志行数:', len(clines))
for l in clines[-12:]:
    print('  ', l[:150])

con = sqlite3.connect(os.path.join(ROOT, 'mediaeye.db'))
rows = con.execute(
    "SELECT id, substr(title,1,26), length(content), substr(url,1,64) "
    "FROM posts WHERE id>? AND platform='douyin' ORDER BY id ASC", (cutoff,)).fetchall()
print('\n新增 douyin 记录数:', len(rows))
for r in rows:
    print('  id=%s 标题=%r 全文字数=%s url=%s' % r)

# 全文抽样：是否含评论区风格短句
if rows:
    rid = rows[-1][0]
    body = con.execute('SELECT content FROM posts WHERE id=?', (rid,)).fetchone()[0] or ''
    print('\n最后一条全文前 400 字:\n', body[:400].replace('\n', ' | '))
    print('全文字数:', len(body))
con.close()
