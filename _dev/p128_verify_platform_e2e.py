# -*- coding: utf-8 -*-
"""p128: 端到端验证平台识别（需要 MEB_TEST_PANEL_CMD=1 才能注入面板命令）
场景：地址栏式打开头条（platform 传 generic，模拟"未标记平台"的标签）→ 采集记录应为 toutiao / 显示「头条」
"""
import ctypes
import json
import os
import sqlite3
import subprocess
import time

u32 = ctypes.windll.user32
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
DB = os.path.join(ROOT, 'mediaeye.db')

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

con = sqlite3.connect(DB)
cutoff = con.execute('SELECT COALESCE(MAX(id),0) FROM posts').fetchone()[0]
con.close()
print('cutoff id =', cutoff)


def post(cmd, params, wait=0.8):
    json.dump({'cmd': cmd, 'params': params}, open(CMD, 'w', encoding='utf-8'))
    u32.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(wait)


post('open_url', {'url': 'https://www.toutiao.com/', 'platform': 'generic'})
print('已打开头条（platform=generic，模拟未标记平台）')
time.sleep(26)

con = sqlite3.connect(DB)
con.text_factory = lambda b: b.decode('utf-8', 'replace')
rows = con.execute('SELECT platform,COUNT(*),MAX(id) FROM posts WHERE id>? GROUP BY platform ORDER BY 2 DESC',
                   (cutoff,)).fetchall()
print('新增记录按平台统计:')
for p, n, mx in rows:
    print('   platform=%-12s %3d 条 maxid=%s' % (p, n, mx))
for r in con.execute('SELECT id,platform,substr(coalesce(title,\'\'),1,44),substr(coalesce(url,\'\'),1,54) '
                     'FROM posts WHERE id>? ORDER BY id LIMIT 4', (cutoff,)):
    print('   id=%s plat=%s %s | %s' % r)
con.close()
print('RESULT:', 'PASS 按 URL 反查为 toutiao' if any(r[0] == 'toutiao' for r in rows) else 'FAIL')
