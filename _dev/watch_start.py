# -*- coding: utf-8 -*-
"""监视：程序是否自行退出 + 任务表 enabled/last_run 变化"""
import sqlite3, subprocess, time

DB = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
con = sqlite3.connect(DB)
cur = con.cursor()
now = int(time.time())
cur.execute('UPDATE tasks SET enabled = 1, last_run = ?, interval_s = 60', (now - 7200,))
con.commit()
con.close()
print('已设为启动即到期：', (now - 7200,))

p = subprocess.Popen([r'D:\AIbrower\MediaEyeBrowser\MediaEyeBrowser.exe'],
                     cwd=r'D:\AIbrower\MediaEyeBrowser')
print('pid =', p.pid)

for i in range(24):
    time.sleep(2)
    alive = p.poll() is None
    con = sqlite3.connect(DB)
    cur = con.cursor()
    row = cur.execute('SELECT enabled, interval_s, last_run, count FROM tasks WHERE id=1').fetchone()
    n = cur.execute('SELECT COUNT(*) FROM posts').fetchone()[0]
    con.close()
    t = int(time.time())
    print('%2ds 存活=%-5s task(enabled=%s interval=%s last_run距今=%ss count=%s) posts=%d'
          % ((i + 1) * 2, alive, row[0], row[1], t - row[2], row[3], n))
    if not alive:
        print('进程已退出，returncode =', p.returncode)
        break
