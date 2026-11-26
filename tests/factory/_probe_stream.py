# -*- coding: utf-8 -*-
"""用户场景实测：浏览模式 + 右栏展开 + 刷抖音 → 截右栏列表看内容/是否随刷新变化"""
import os
import time

from PIL import Image

import qa_lib as Q

os.environ['MEB_TRACE_EXTRACT'] = '1'
Q.kill_all()
open(os.path.join(Q.ROOT, 'mobile_debug.log'), 'wb').close()

app = Q.App().start(wait=25)
# ① 打开抖音（进入浏览模式）
it = next((c for c in app.children(visible_only=True) if 5000 <= c['id'] < 5090 and '抖音' in (c['text'] or '')), None)
app.click(hwnd=it['hwnd'])
time.sleep(16)
# ② 展开右栏（圆形信息图标）
app.click(cid=5090)
time.sleep(2)
c = app.by_id(6101)
print('实时信息列表:', '不可见' if not c or not c['visible'] else '可见 rect=%s size=%s'
      % (tuple(x - app.rect[0] if i % 2 == 0 else x - app.rect[1] for i, x in enumerate(c['rect'])), c['size']))
lv = c['hwnd'] if c else None

def rows():
    return Q.u32.SendMessageW(lv, 0x1004, 0, 0) if lv else -1

p0, r0 = Q.db_count('posts'), rows()
print('基线: posts=%d 列表行数=%d' % (p0, r0))
img = Image.open(app.shot('stream_before'))
l, t, r, b = app.rect
img.crop((l + 3080, t + 300, l + 3840, t + 1000)).save('shots/stream_panel_before.png')

# ③ 刷抖音（滚轮 8 次）
app.activate()
Q.u32.SetCursorPos((l + r) // 2, (t + b) // 2)
time.sleep(0.5)
for i in range(8):
    Q.u32.mouse_event(0x0800, 0, 0, -360, 0)
    time.sleep(1.2)
time.sleep(14)
p1, r1 = Q.db_count('posts'), rows()
print('滚动后: posts=%d(+%d) 列表行数=%d' % (p1, p1 - p0, r1))
img2 = Image.open(app.shot('stream_after'))
img2.crop((l + 3080, t + 300, l + 3840, t + 1000)).save('shots/stream_panel_after.png')

# ④ 用面板刷新命令再看一次（排除列表自身不刷新）
time.sleep(12)
print('再等 12s: posts=%d 列表行数=%d' % (Q.db_count('posts'), rows()))
img3 = Image.open(app.shot('stream_final'))
img3.crop((l + 3080, t + 300, l + 3840, t + 1000)).save('shots/stream_panel_final.png')
print('抖音条目抽查:', Q.db("SELECT platform,title FROM posts WHERE platform='douyin' ORDER BY id DESC LIMIT 4"))
app.stop()
