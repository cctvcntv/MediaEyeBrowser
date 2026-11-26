# -*- coding: utf-8 -*-
"""量测「停止」按钮当前渲染：方块尺寸 + 是否有外框（豆腐块）"""
import time

import numpy as np
from PIL import Image

import qa_lib as Q

Q.kill_all()
app = Q.App().start(wait=25)
btns = {2001: '后退 ◀', 2002: '前进 ▶', 2003: '刷新 ⟳', 2004: '停止 ⏹'}
shot = app.shot('stop_before')
img = Image.open(shot)
l, t, r, b = app.rect
for cid, name in btns.items():
    c = app.by_id(cid)
    box = (c['rect'][0] - l, c['rect'][1] - t, c['rect'][2] - l, c['rect'][3] - t)
    a = np.asarray(img.convert('L').crop(box), dtype=int)
    dark = a < 140
    ys, xs = np.where(dark)
    if len(xs):
        w = xs.max() - xs.min() + 1
        h = ys.max() - ys.min() + 1
        fill = dark.sum() / float(w * h)          # 填充率：空心框 < 0.5，实心块 > 0.7
        print('%-10s 按钮%dx%d 墨迹外接框 %dx%d 填充率 %.2f' % (name, a.shape[1], a.shape[0], w, h, fill))
    else:
        print('%-10s 无深色像素' % name)

# 停止按钮的 ASCII 细节图
c = app.by_id(2004)
box = (c['rect'][0] - l, c['rect'][1] - t, c['rect'][2] - l, c['rect'][3] - t)
a = np.asarray(img.convert('L').crop(box), dtype=int)
print('\n停止按钮细节（# = 墨迹）:')
print(Q.ascii_map(img, box, step=2, dark=140, light=200))
app.stop()
