# -*- coding: utf-8 -*-
"""读取本次采集结果（UTF-8 容错），统计「一视频一条记录」与全文长度"""
import sqlite3
import sys

DB = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
cutoff = int(sys.argv[1]) if len(sys.argv) > 1 else 0

con = sqlite3.connect(DB)
con.text_factory = lambda b: b.decode('utf-8', 'replace')
rows = con.execute(
    "SELECT id, title, length(content), url, content FROM posts "
    "WHERE id>? AND platform='douyin' ORDER BY id ASC", (cutoff,)).fetchall()
print('新增 douyin 记录数:', len(rows))
seen_url = {}
for r in rows[:30]:
    rid, title, clen, url, content = r
    print('  id=%-7s 全文=%-6s %s | %s' % (rid, clen, (title or '')[:40], (url or '')[-22:]))
    seen_url[url] = seen_url.get(url, 0) + 1
dup = {k: v for k, v in seen_url.items() if v > 1}
print('重复 url 分组:', dup)

if rows:
    multi = [r for r in rows if (r[2] or 0) > 300]
    print('\n全文字数 >300 的记录数:', len(multi), '/', len(rows))
    sample = max(rows, key=lambda r: r[2] or 0)
    print('\n最长记录 id=%s 全文字数=%s' % (sample[0], sample[2]))
    body = sample[4] or ''
    lines = [l for l in body.split('\n') if l.strip()]
    print('行数:', len(lines))
    for l in lines[:25]:
        print('   |', l[:90])
con.close()
