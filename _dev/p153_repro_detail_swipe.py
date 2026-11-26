# -*- coding: utf-8 -*-
"""p153: 复现「推荐流里逐个刷视频」——点开一个视频后在详情页里上下翻
观察：新入库记录的 url 形态（是否有 /video/<id> 直达链接），并按需打印页面状态。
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
LOG = os.path.join(ROOT, 'mobile_debug.log')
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
db = sqlite3.connect(DB)
cutoff = db.execute('SELECT COALESCE(MAX(id),0) FROM posts').fetchone()[0]
db.close()
print('window', hwnd, 'cutoff', cutoff)


def post(cmd, params, wait=1.0):
    json.dump({'cmd': cmd, 'params': params}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(wait)


def page_state():
    open(LOG, 'w', encoding='utf-8').close()
    post('eval_active', {'js': "JSON.stringify({href:location.href, modal:(document.querySelector('[data-e2e=\"feed-active-video\"]')?'yes':'no'), cards:document.querySelectorAll('[data-aweme-id]').length, big:(function(){var els=[].slice.call(document.querySelectorAll('[data-aweme-id]'));var m=null;els.forEach(function(e){var r=e.getBoundingClientRect();if(r.width>700&&(!m||r.width>m.w))m={id:e.getAttribute('data-aweme-id'),w:Math.round(r.width),h:Math.round(r.height)};});return m;})()})"})
    time.sleep(2.5)
    for line in open(LOG, encoding='utf-8', errors='replace'):
        if line.startswith('eval:'):
            raw = line[5:].strip()
            if raw.startswith('"'):
                raw = json.loads(raw)
            return raw
    return ''


post('open_url', {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'}, 2.0)
time.sleep(12)
print('初始页面:', page_state()[:200])

rc = wt.RECT()
u.GetWindowRect(hwnd, ctypes.byref(rc))
cx, cy = (rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2
# 点开第一个视频（进入详情浮层）
u.SetCursorPos(cx, cy)
time.sleep(0.4)
u.mouse_event(0x0002, 0, 0, 0, 0)
time.sleep(0.1)
u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(6)
print('详情页:', page_state()[:220])

# 详情页里向下翻 5 个视频（键盘 ↓，抖音详情页支持）
u.SetCursorPos(cx, cy)
for i in range(5):
    u.keybd_event(0x28, 0, 0, 0)      # VK_DOWN
    time.sleep(0.05)
    u.keybd_event(0x28, 0, 2, 0)
    time.sleep(3.0)
time.sleep(6)
print('翻页后:', page_state()[:220])

db = sqlite3.connect(DB)
db.text_factory = lambda b: b.decode('utf-8', 'replace')
rows = db.execute("SELECT id,substr(coalesce(title,''),1,24),coalesce(url,'') FROM posts WHERE id>? ORDER BY id",
                  (cutoff,)).fetchall()
db.close()
print('新增 %d 条:' % len(rows))
for r in rows[:14]:
    print('   id=%s %-26s %s' % (r[0], r[1], (r[2] or '(空)')[:64]))
vid = sum(1 for r in rows if re.search(r'douyin\.com/video/\d+', r[2] or ''))
print('直达链接: %d / %d' % (vid, len(rows)))
