# -*- coding: utf-8 -*-
"""验收：① 圆角背景统一 ② 实时信息标签跳转 ③ 面板命令 post_page/post_del/post_to_alert/post_clear"""
import json
import os
import sqlite3
import time

from PIL import Image

import qa_lib as Q
from t2_func import open_panel

os.environ['MEB_TEST_PANEL_CMD'] = '1'
CMD = os.path.join(Q.ROOT, '_dev', 'panel_cmd.json')
Q.kill_all()

# 备份 posts（post_clear 会清库，测完还原）
con = sqlite3.connect(Q.DB, timeout=10)
con.execute('DROP TABLE IF EXISTS posts_qa_bak')
con.execute('CREATE TABLE posts_qa_bak AS SELECT * FROM posts')
n_posts0 = con.execute('SELECT COUNT(*) FROM posts').fetchone()[0]
con.commit()
con.close()
print('posts 备份 %d 条' % n_posts0)

app = Q.App().start(wait=25)
# 进入浏览模式 + 展开右栏
it = next((c for c in app.children(visible_only=True) if 5000 <= c['id'] < 5090 and '抖音' in (c['text'] or '')), None)
app.click(hwnd=it['hwnd'])
time.sleep(16)
assert open_panel(app, want=True), '右栏未能展开'
print('右栏已展开')

# ---------- ① 圆角背景：清空列表 vs AI过滤 同形同色 ----------
l, t, r, b = app.rect
img = Image.open(app.shot('round_bg'))
res = {}
for cid, name in ((6093, 'AI过滤'), (6096, '清空列表'), (6001, '开始自动浏览'), (6003, '模式')):
    c = app.by_id(cid)
    if not c or not c['visible']:
        res[name] = 'not-visible'
        continue
    x0, y0 = c['rect'][0] - l, c['rect'][1] - t
    w, hh = c['size']
    corner = Q.avg_color(img, (x0 + 1, y0 + 1, x0 + 5, y0 + 5))          # 圆角外（应为面板底色）
    center = Q.avg_color(img, (x0 + w // 2, y0 + hh - 6, x0 + w // 2 + 6, y0 + hh - 2))
    res[name] = {'corner': corner, 'bottom': center}
print('① 圆角/底色对比:', json.dumps(res, ensure_ascii=False))
c1, c2 = res.get('清空列表'), res.get('AI过滤')
assert isinstance(c1, dict) and isinstance(c2, dict), '按钮不可见，跳过（面板需展开）'
assert sum(abs(a - bb) for a, bb in zip(c1['corner'], c2['corner'])) <= 12, \
    '清空列表圆角外颜色与 AI过滤 不一致：%s vs %s' % (c1['corner'], c2['corner'])

# ---------- ② 面板命令：post_del ----------
row = Q.db("SELECT id,title FROM posts ORDER BY id DESC LIMIT 1")[0]
pid, ptitle = row
json.dump({'cmd': 'post_del', 'params': {'id': pid}}, open(CMD, 'w', encoding='utf-8'))
Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)
time.sleep(2)
gone = Q.db('SELECT COUNT(*) FROM posts WHERE id=?', (pid,))[0][0]
print('② post_del id=%d → 剩余 %d（应为 0）' % (pid, gone))
assert gone == 0, 'post_del 未删除该条'

# ---------- ③ 面板命令：post_to_alert ----------
row2 = Q.db("SELECT id,title,url FROM posts ORDER BY id DESC LIMIT 1")[0]
a0 = Q.db_count('alerts')
json.dump({'cmd': 'post_to_alert', 'params': {'id': row2[0]}}, open(CMD, 'w', encoding='utf-8'))
Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)
time.sleep(2.5)
a1 = Q.db_count('alerts')
found = Q.db('SELECT id,title FROM alerts WHERE title=? ORDER BY id DESC LIMIT 1', (row2[1],))
print('③ post_to_alert id=%d「%s」→ alerts %d → %d，命中=%s' % (row2[0], (row2[1] or '')[:26], a0, a1, bool(found)))
assert a1 >= a0 and found, 'post_to_alert 未加入预警'
# 清理该测试预警，避免污染用户数据
con = sqlite3.connect(Q.DB, timeout=8)
con.execute('DELETE FROM alerts WHERE title=?', (row2[1],))
con.commit(); con.close()

# ---------- ④ 面板命令：post_clear + 还原 ----------
json.dump({'cmd': 'post_clear'}, open(CMD, 'w', encoding='utf-8'))
Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)
time.sleep(2.5)
n_clear = Q.db_count('posts')
print('④ post_clear → posts =', n_clear)
assert n_clear == 0, 'post_clear 未清空（剩 %d）' % n_clear
con = sqlite3.connect(Q.DB, timeout=10)
con.execute('INSERT INTO posts(id,platform,title,author,url,content,sentiment,category,time) '
            'SELECT id,platform,title,author,url,content,sentiment,category,time FROM posts_qa_bak')
con.execute('DROP TABLE posts_qa_bak')
con.commit()
print('   posts 已还原 %d 条' % con.execute('SELECT COUNT(*) FROM posts').fetchone()[0])
con.close()

# ---------- ⑤ 点右栏「实时信息」标签 → 工作台实时信息栏目 ----------
lab = app.by_id(6091)
app.click(hwnd=lab['hwnd'])
time.sleep(4.5)
Image.open(app.shot('workbench_stream')).crop((0, t + 60, l + 1500, t + 1500)).save('shots/workbench_stream.png')
print('⑤ 已点实时信息标签；截图 shots/workbench_stream.png，主窗存活=%s' % app.alive())
app.stop()
