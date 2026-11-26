# -*- coding: utf-8 -*-
"""干净验证：启动时到期任务不执行（强制杀进程模式，避免托盘残留）"""
import sqlite3, subprocess, time

DB = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
EXE = r'D:\AIbrower\MediaEyeBrowser\MediaEyeBrowser.exe'
PS = ['powershell', '-NoProfile', '-Command']

subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
time.sleep(2)

con = sqlite3.connect(DB)
cur = con.cursor()
now = int(time.time())
cur.execute('UPDATE tasks SET enabled = 1, interval_s = 60, last_run = ?, count = 0', (now - 7200,))
con.commit()
print('初始：', cur.execute('SELECT enabled, interval_s, last_run, count FROM tasks WHERE id=1').fetchone(),
      'posts =', cur.execute('SELECT COUNT(*) FROM posts').fetchone()[0])
con.close()

p = subprocess.Popen([EXE], cwd=r'D:\AIbrower\MediaEyeBrowser')
print('已启动 pid =', p.pid, '（等待 26s，覆盖 2 次任务轮询）')
time.sleep(26)
print('进程存活 =', p.poll() is None)

con = sqlite3.connect(DB)
cur = con.cursor()
row = cur.execute('SELECT enabled, interval_s, last_run, count FROM tasks WHERE id=1').fetchone()
n = cur.execute('SELECT COUNT(*) FROM posts').fetchone()[0]
con.close()
t = int(time.time())
print('结果：enabled=%s interval=%s last_run 距现在 %ds（≈启动时刻，说明被"重新计时"而非执行） count=%s posts=%d'
      % (row[0], row[1], t - row[2], row[3], n))
print('判定：%s' % ('通过：启动未自动执行任务（posts 未增加、count 未增加）'
                 if n == 107 and row[3] == 0 else '需复查'))

subprocess.run(PS + ["Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
print('已强制结束程序')
