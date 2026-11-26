# -*- coding: utf-8 -*-
"""验证：启动时到期任务不自动执行（last_run 被重置为启动时刻，且无采集发生）"""
import sqlite3, subprocess, time, os

DB = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
con = sqlite3.connect(DB)
cur = con.cursor()
cols = [r[1] for r in cur.execute('PRAGMA table_info(tasks)')]
print('tasks 列:', cols)
rows = list(cur.execute('SELECT id, name, platform, keyword, enabled, interval_s, last_run FROM tasks'))
print('现有任务:')
for r in rows:
    print('  ', r)
posts0 = cur.execute('SELECT COUNT(*) FROM posts').fetchone()[0]
print('启动前 posts =', posts0)

# 让所有任务都"已到期"，且启用
now = int(time.time())
cur.execute('UPDATE tasks SET enabled = 1, last_run = ? , interval_s = 60', (now - 7200,))
con.commit()
print('已把全部任务设为 enabled=1、interval=60s、last_run=2 小时前（=启动即到期）')
rows = list(cur.execute('SELECT id, name, enabled, interval_s, last_run FROM tasks'))
for r in rows:
    print('  ', r)
con.close()

# 启动程序，等 30 秒（任务轮询 10s 一次，足够触发两轮以上）
p = subprocess.Popen([r'D:\AIbrower\MediaEyeBrowser\MediaEyeBrowser.exe'],
                     cwd=r'D:\AIbrower\MediaEyeBrowser')
print('已启动，等待 32s ...')
time.sleep(32)
alive = p.poll() is None
print('进程存活:', alive)

con = sqlite3.connect(DB)
cur = con.cursor()
now2 = int(time.time())
print('启动后任务状态（last_run 应≈启动时刻, 即 now-32s 左右，而不是 2 小时前）:')
for r in cur.execute('SELECT id, name, enabled, interval_s, last_run, ? FROM tasks', (now2,)):
    print('   id=%s name=%s enabled=%s interval=%s last_run=%s 距今=%ds' % (r[0], r[1], r[2], r[3], r[4], now2 - r[4]))
posts1 = cur.execute('SELECT COUNT(*) FROM posts').fetchone()[0]
print('启动后 posts =', posts1, '（与启动前比较，未增加=没有自动采集）')
print('posts 增量 =', posts1 - posts0)
# 最近采集时间（如有）
try:
    mx = cur.execute('SELECT MAX(ts) FROM posts').fetchone()[0]
    print('posts 最新 ts 距今 =', (now2 - mx) if mx else 'n/a', 's')
except Exception as e:
    print('posts 无 ts 列:', e)
con.close()
p.terminate()
print('已结束进程')
