# -*- coding: utf-8 -*-
"""复现：鼠标在收藏栏标签上横向移动时的闪烁。逐步移动并抓帧，统计变化区域定位闪烁源"""
import ctypes
import ctypes.wintypes as wt
import time

from PIL import Image, ImageChops

import qa_lib as Q

Q.kill_all()
app = Q.App().start(wait=22)
time.sleep(2.5)
app.activate()
u32 = ctypes.windll.user32

# 收藏栏：设计 y=61..89（物理约 152..222）；取第一个收藏按钮矩形定位
bms = []
for cid in range(6000, 6100):
    b = app.by_id(cid)
    if not b:
        continue
    rc = wt.RECT()
    u32.GetWindowRect(b['hwnd'], ctypes.byref(rc))
    if rc.top < 300 and rc.bottom < 300:
        bms.append((cid, rc.left, rc.top, rc.right, rc.bottom))
bms.sort(key=lambda x: x[1])
print('收藏栏按钮（前 6）:', [(c, l, t, r, b) for c, l, t, r, b in bms[:6]])
if not bms:
    print('未找到收藏按钮'); app.stop(); raise SystemExit

y = (bms[0][2] + bms[0][4]) // 2
x0, x1 = bms[0][1] + 5, (bms[min(len(bms) - 1, 5)][3]) - 5
frames, tags = [], []
for i in range(14):
    x = x0 + (x1 - x0) * i // 13
    u32.SetCursorPos(x, y)
    time.sleep(0.07)
    frames.append(Image.open(app.shot('hvf_%d' % i)).convert('RGB'))
    tags.append(x)

print('\n相邻帧差异:')
worst = 0
for i, (a, b) in enumerate(zip(frames, frames[1:])):
    d = ImageChops.difference(a, b)
    bb = d.getbbox()
    px = sum(1 for v in d.convert('L').getdata() if v > 10)
    if px > 2000:
        print('  帧%d→%d x=%d→%d: %7d px  区域=%s' % (i, i + 1, tags[i], tags[i + 1], px, bb))
    worst = max(worst, px)
print('最大单对变化: %d px' % worst)
app.stop()
