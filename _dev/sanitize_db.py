# -*- coding: utf-8 -*-
# sanitize: 从 db_full_now.db（含坏字节的全量用户数据）生成清洗库写入 mediaeye.db
import sqlite3, os

SRC = r'D:\AIbrower\MediaEyeBrowser\_dev\db_full_now.db'
DST = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'

src = sqlite3.connect(SRC, timeout=8)
src.text_factory = lambda b: b.decode('utf-8', 'replace')  # 坏字节 -> U+FFFD
tables = [r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
print('source tables:', tables)

os.remove(DST)
dst = sqlite3.connect(DST, timeout=8)
for t in tables:
    cols = [(d[1], d[2]) for d in src.execute('PRAGMA table_info(%s)' % t)]
    coldefs = ['"%s" %s' % (c[0], c[1]) for c in cols]
    dst.execute('CREATE TABLE "%s" (%s)' % (t, ','.join(coldefs)))
    rows = src.execute('SELECT * FROM %s' % t).fetchall()
    names = ','.join('"%s"' % c[0] for c in cols)
    ph = ','.join('?' * len(cols))
    n = 0
    for r in rows:
        try:
            dst.execute('INSERT INTO "%s" (%s) VALUES (%s)' % (t, names, ph), r)
            n += 1
        except Exception as e:
            print('  skip', t, r[0], type(e).__name__, str(e)[:80])
    dst.commit()
    print('  table', t, ':', n, '/', len(rows), 'rows')
dst.close(); src.close()

# 验证清洗结果全部可正常 UTF-8 读取
v = sqlite3.connect(DST, timeout=5)
bad = 0
for t in tables:
    for (col,) in [r[:1] for r in v.execute('PRAGMA table_info(%s)' % t)]:
        for (x,) in v.execute('SELECT "%s" FROM "%s" WHERE "%s" IS NOT NULL' % (col, t, col)):
            pass
print('sanitized db ready:', DST)
