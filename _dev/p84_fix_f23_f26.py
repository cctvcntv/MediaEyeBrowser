# -*- coding: utf-8 -*-
"""p84: F23 还原逻辑幂等化（修 UNIQUE 冲突 → 顺带修好 F26 的库锁连带失败）"""
import io
import sys

P = r'D:\AIbrower\MediaEyeBrowser\tests\factory\t2_func.py'
s = io.open(P, 'r', encoding='utf-8', newline='').read()

old = """    finally:
        con = sqlite3.connect(Q.DB, timeout=12)
        con.execute('INSERT INTO posts(id,platform,title,author,url,content,sentiment,category,time) '
                    'SELECT id,platform,title,author,url,content,sentiment,category,time FROM posts_qa_bak')
        con.execute('DROP TABLE IF EXISTS posts_qa_bak')
        con.commit()
        restored = con.execute('SELECT COUNT(*) FROM posts').fetchone()[0]
        con.close()
    assert restored == n0, 'posts 还原异常 %d → %d' % (n0, restored)
    return {'posts': n0, 'deleted_ok': True, 'to_alert_ok': True, 'clear_ok': True, 'restored': restored}"""

new = """    finally:
        # 还原必须幂等：post_clear 会重置 posts 自增计数，测试期间应用又可能重新采集出同 id 的行，
        # 直接 INSERT 会撞 UNIQUE(posts.id) 并把「还原失败」伪装成用例失败，还会留下写锁拖死后续用例。
        restored = 0
        con = sqlite3.connect(Q.DB, timeout=15)
        try:
            con.execute('INSERT OR IGNORE INTO posts(id,platform,title,author,url,content,sentiment,category,time) '
                        'SELECT id,platform,title,author,url,content,sentiment,category,time FROM posts_qa_bak')
            con.commit()
            restored = con.execute('SELECT COUNT(*) FROM posts WHERE id IN (SELECT id FROM posts_qa_bak)'
                                   ).fetchone()[0]
            con.execute('DROP TABLE IF EXISTS posts_qa_bak')
            con.commit()
        finally:
            con.close()          # 无论如何释放连接，避免残留写锁导致后续用例（如 F26 建任务）静默失败
    assert restored == n0, 'posts 还原异常 %d → %d' % (n0, restored)
    return {'posts': n0, 'deleted_ok': True, 'to_alert_ok': True, 'clear_ok': True, 'restored': restored}"""

if s.count(old) != 1:
    print('[FAIL] anchor count=%d' % s.count(old)); sys.exit(1)
io.open(P, 'w', encoding='utf-8', newline='').write(s.replace(old, new))
print('[ok] F23 restore made idempotent')

# 顺带：F26 前置隔离 —— 清掉同名残留任务 + 确认钩子进程是新起的
P2 = P
s = io.open(P2, 'r', encoding='utf-8', newline='').read()
old2 = """    log = os.path.join(Q.ROOT, 'mobile_debug.log')
    name = 'F26任务'
    tid = 0
    try:"""
new2 = """    log = os.path.join(Q.ROOT, 'mobile_debug.log')
    name = 'F26任务'
    tid = 0
    # 前置隔离：清掉上次运行可能残留的同名任务（避免断言拿到旧行 / 命中 busy 判定）
    try:
        import sqlite3 as _sq
        _c = _sq.connect(Q.DB, timeout=10)
        _c.execute('DELETE FROM tasks WHERE name=?', (name,))
        _c.commit(); _c.close()
    except Exception:
        pass
    try:"""
if s.count(old2) != 1:
    print('[FAIL] F26 anchor count=%d' % s.count(old2)); sys.exit(1)
io.open(P2, 'w', encoding='utf-8', newline='').write(s.replace(old2, new2))
print('[ok] F26 pre-isolation')
