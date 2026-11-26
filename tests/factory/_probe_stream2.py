# -*- coding: utf-8 -*-
"""复测：刷抖音后 实时信息 的条目质量（标题应为视频文案，不再是作者昵称）"""
import os
import re
import time

from PIL import Image

import qa_lib as Q

os.environ['MEB_TRACE_EXTRACT'] = '1'
Q.kill_all()
open(os.path.join(Q.ROOT, 'mobile_debug.log'), 'wb').close()
app = Q.App().start(wait=25)
cutoff = Q.db('SELECT COALESCE(MAX(id),0) FROM posts')[0][0]
print('本轮起点 max(postId) =', cutoff)

it = next((c for c in app.children(visible_only=True) if 5000 <= c['id'] < 5090 and '抖音' in (c['text'] or '')), None)
app.click(hwnd=it['hwnd'])
time.sleep(16)
app.click(cid=5090)          # 展开右栏
time.sleep(2)
l, t, r, b = app.rect
app.activate()
Q.u32.SetCursorPos((l + r) // 2, (t + b) // 2)
time.sleep(0.5)
for i in range(10):
    Q.u32.mouse_event(0x0800, 0, 0, -360, 0)
    time.sleep(1.2)
time.sleep(16)

new = Q.db("SELECT title,url FROM posts WHERE id>? ORDER BY id", (cutoff,))
print('本轮新增 %d 条' % len(new))
nick = re.compile(r'^[\u4e00-\u9fa5A-Za-z0-9_·\-\s]{1,12}$')     # 昵称形态：短、无标点
short_no_punct = [x for x in new if nick.match(x[0] or '')]
print('疑似作者昵称(≤12字无标点) %d 条 / 共 %d 条 = %.0f%%'
      % (len(short_no_punct), len(new), 100.0 * len(short_no_punct) / max(1, len(new))))
lens = [len(x[0] or '') for x in new]
print('标题长度 平均 %.1f 字，最长 %d' % (sum(lens) / max(1, len(lens)), max(lens or [0])))
print('\n样例（前 8 条）:')
for ti, u in new[:8]:
    print('  %-46s | %s' % ((ti or '')[:46], (u or '')[:60]))

img = Image.open(app.shot('stream_quality'))
img.crop((l + 3080, t + 300, l + 3840, t + 1100)).save('shots/stream_panel_after_fix.png')
print('\n右栏列表截图: shots/stream_panel_after_fix.png')
app.stop()
