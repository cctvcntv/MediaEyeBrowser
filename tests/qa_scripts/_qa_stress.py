import sqlite3, shutil, time, random, string
src = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
tmp = r'D:\AIbrower\MediaEyeBrowser\tests\_stress.db'
shutil.copy(src, tmp)
db = sqlite3.connect(tmp)
t0 = time.time()
words = ['测试', '新闻', '监测', '舆情', 'AI', '军事', '网络', '安全', '媒体', '平台']
def rnd_text(n):
    return ''.join(random.choice(words) for _ in range(random.randint(2, 6)))
db.execute('PRAGMA journal_mode=WAL')
n = 0
batch = []
for i in range(30000):
    t = rnd_text(10) + str(i)
    u = 'https://stress.example.com/item/%d' % i
    batch.append((random.choice(['bilibili', 'weibo', 'douyin', 'xiaohongshu']), t, '压测', u, '', '', '', str(i), 'h%d' % i))
    if len(batch) >= 1000:
        db.executemany('INSERT INTO posts(platform,title,author,url,content,sentiment,category,time,hash) VALUES(?,?,?,?,?,?,?,?,?)', batch)
        batch = []
db.commit()
print('插入 30000 行耗时: %.2fs' % (time.time()-t0))
# 查询性能（应用典型查询）
t0 = time.time()
for _ in range(10):
    db.execute("SELECT COUNT(*) FROM posts").fetchone()
print('COUNT(*) ×10: %.2fs' % (time.time()-t0))
t0 = time.time()
db.execute("SELECT platform,COUNT(*) FROM posts GROUP BY platform ORDER BY 2 DESC").fetchall()
print('平台分布: %.3fs' % (time.time()-t0))
t0 = time.time()
db.execute("SELECT * FROM posts WHERE title LIKE '%监测%' ORDER BY id DESC LIMIT 50").fetchall()
print('模糊检索 LIMIT50: %.3fs' % (time.time()-t0))
t0 = time.time()
db.execute("SELECT * FROM posts WHERE platform='weibo' AND sentiment='负面' ORDER BY id DESC LIMIT 100").fetchall()
print('组合筛选 LIMIT100: %.3fs' % (time.time()-t0))
t0 = time.time()
db.execute("SELECT COUNT(*) FROM posts WHERE title LIKE '%AI%'").fetchone()
print('LIKE 计数: %.3fs' % (time.time()-t0))
# 文件体积
import os
print('压测库体积: %.1f MB' % (os.path.getsize(tmp)/1048576))
db.close()
os.remove(tmp)
os.remove(tmp + '-wal') if os.path.exists(tmp + '-wal') else None
os.remove(tmp + '-shm') if os.path.exists(tmp + '-shm') else None
print('主库未动，压测副本已清理')
