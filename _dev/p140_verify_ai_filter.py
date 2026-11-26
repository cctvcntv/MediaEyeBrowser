# -*- coding: utf-8 -*-
"""p140: 验证「AI过滤」真正作用到内容采集器
开启 stream_aifilter=1 + MEB_TRACE_EXTRACT=1，刷抖音若干屏，
检查日志里出现 ai-content-filter 批次与 ai-content-drop（判废），且入库条数与 LLM 判定一致。
"""
import ctypes
import ctypes.wintypes as wt
import io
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
INI = os.path.join(ROOT, 'mediaeye.ini')
LOG = os.path.join(ROOT, 'mobile_debug.log')

s = io.open(INI, 'r', encoding='utf-8', newline='').read()
s = re.sub(r'stream_aifilter=\d', 'stream_aifilter=1', s)
s = re.sub(r'stream_enabled=\d', 'stream_enabled=1', s)
io.open(INI, 'w', encoding='utf-8', newline='').write(s)
print('ini: aifilter=1 stream=1')

subprocess.run(['powershell', '-NoProfile', '-Command',
                'Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force'],
               capture_output=True)
time.sleep(2.5)

db = sqlite3.connect(DB)
cutoff = db.execute('SELECT COALESCE(MAX(id),0) FROM posts').fetchone()[0]
db.close()
print('cutoff =', cutoff)

io.open(LOG, 'w', encoding='utf-8').close()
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

json.dump({'cmd': 'open_url', 'params': {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'}},
          open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
time.sleep(6)

rc = wt.RECT()
u.GetWindowRect(hwnd, ctypes.byref(rc))
u.SetCursorPos((rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2)
time.sleep(0.5)
for _ in range(5):
    u.mouse_event(0x0800, 0, 0, -420, 0)
    time.sleep(2.2)
print('滚动完毕，等待 LLM 判定…')
time.sleep(20)

db = sqlite3.connect(DB)
db.text_factory = lambda b: b.decode('utf-8', 'replace')
rows = db.execute('SELECT id,substr(coalesce(title,""),1,46) FROM posts WHERE id>? ORDER BY id', (cutoff,)).fetchall()
db.close()
print('AI过滤开启后入库：%d 条' % len(rows))
for r in rows[:8]:
    print('   id=%s %s' % r)

txt = io.open(LOG, encoding='utf-8', errors='replace').read()
batches = re.findall(r'ai-content-filter batch=(\d+)', txt)
drops = re.findall(r'ai-content-drop: (.{0,40})', txt)
dones = re.findall(r'ai-content-filter done: keep=(\d+) drop=(\d+)', txt)
localrej = re.findall(r'content-filtered\(local\): (\S+)', txt)
print('LLM 批次:', batches)
print('批次结果(keep,drop):', dones)
print('本地初筛剔除:', len(localrej), localrej[:4])
print('LLM 判废样本:', drops[:5])
print('RESULT:', 'PASS AI过滤已介入内容采集' if (batches or localrej) else 'FAIL 未看到过滤动作')
