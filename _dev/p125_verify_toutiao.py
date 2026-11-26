# -*- coding: utf-8 -*-
"""p125: 端到端验证平台识别——用 open_url 打开头条（不指定平台），
看采集记录是否落库为 toutiao / 显示「头条」而不是「通用」。"""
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

hwnd = u32.FindWindowW('MediaEyeBrowserClass', None)
if not hwnd:
    subprocess.Popen(['MediaEyeBrowser.exe'], cwd=ROOT,
                     creationflags=0x00000008 | 0x00000200)  # DETACHED | NEW_GROUP
    for _ in range(60):
        time.sleep(1)
        hwnd = u32.FindWindowW('MediaEyeBrowserClass', None)
        if hwnd:
            break
print('hwnd =', hwnd, '| 进程存在:', bool(hwnd))
if not hwnd:
    raise SystemExit('应用未启动')

db = sqlite3.connect(DB)
cutoff = db.execute('SELECT COALESCE(MAX(id),0) FROM posts').fetchone()[0]
db.close()
print('cutoff id =', cutoff)


def post(cmd, params, wait=1.0):
    json.dump({'cmd': cmd, 'params': params}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u32.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(wait)


# 打开头条首页：不传 platform，故意让标签 platform 为空，走 URL 反查分支
post('open_url', {'url': 'https://www.toutiao.com/'}, 2.0)
print('已打开头条，等待采集…')
time.sleep(18)

db = sqlite3.connect(DB)
db.text_factory = lambda b: b.decode('utf-8', 'replace')
rows = db.execute(
    'SELECT platform, COUNT(*), MAX(id) FROM posts WHERE id>? GROUP BY platform ORDER BY 2 DESC',
    (cutoff,)).fetchall()
print('新增记录按平台统计:')
for p, n, mx in rows:
    print('   platform=%-14s %3d 条  maxid=%s' % (p, n, mx))
seed = db.execute(
    "SELECT id,platform,title,length(content),url FROM posts WHERE id>? ORDER BY id LIMIT 4",
    (cutoff,)).fetchall()
for r in seed:
    print('   id=%s plat=%s len=%s %s | %s' % (r[0], r[1], r[3], (r[2] or '')[:46], (r[4] or '')[:52]))
db.close()

tou = [r for r in rows if r[0] == 'toutiao']
print('RESULT:', 'PASS 头条识别为 toutiao' if tou else 'FAIL 仍无 toutiao 记录')
