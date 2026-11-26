# -*- coding: utf-8 -*-
# fix_schema: 用 db_orig 的原始 DDL（含 PK/约束）重建 mediaeye.db，数据从当前(清洗版)库导入
import sqlite3, os

ORIG = r'D:\AIbrower\MediaEyeBrowser\_dev\db_orig.db'   # 约束完整（权威 DDL）
DATA = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'       # 当前数据（已清洗 + QA 种子）
OUT  = r'D:\AIbrower\MediaEyeBrowser\mediaeye_new.db'

tables = ['posts', 'accounts', 'tasks', 'metrics', 'bookmarks', 'alerts',
          'keywords', 'history', 'judge_log']

o = sqlite3.connect(ORIG, timeout=8)
ddl = {}
for t in tables:
    r = o.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
    if r and r[0]:
        ddl[t] = r[0]
    else:
        print('WARN no DDL for', t)
o.close()
print('DDL sources:', list(ddl))

if os.path.exists(OUT):
    os.remove(OUT)
out = sqlite3.connect(OUT, timeout=8)
for t, sql in ddl.items():
    out.execute(sql)
data = sqlite3.connect(DATA, timeout=8)
out.execute('BEGIN')
for t in tables:
    n = data.execute('SELECT COUNT(*) FROM %s' % t).fetchone()[0]
    if n:
        out.execute('INSERT INTO "%s" SELECT * FROM "%s"' % (t, t))
    print('  table', t, 'rows', n)
out.commit()

# 校验主键
chk = sqlite3.connect(OUT, timeout=5)
for t in tables:
    try:
        pk = chk.execute('PRAGMA table_info(%s)' % t).fetchall()
        has_pk = any(x[5] > 0 for x in pk)
        if t in ('alerts', 'posts', 'bookmarks'):
            print('  PK check', t, '->', has_pk, 'sample id:', chk.execute('SELECT id FROM %s LIMIT 1' % t).fetchone())
    except Exception as e:
        print('  check fail', t, e)
chk.close(); out.close(); data.close()
print('mediaeye_new.db ready')
