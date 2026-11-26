# -*- coding: utf-8 -*-
"""量测：打开收藏站点（新增标签）时，已存在标签的位置是否发生跳动"""
import time

import numpy as np
from PIL import Image

import qa_lib as Q

Q.kill_all()
app = Q.App().start(wait=25)
l, t, r, b = app.rect
TAGBAR = (0, 0, 1500, 75)          # 标签栏区域（物理）


def tabs_ink(tag):
    img = Image.open(app.shot('tabs_%s' % tag))
    a = np.asarray(img.convert('L').crop(TAGBAR), dtype=int)
    col = (a < 150).sum(axis=0)     # 每列墨迹数 → 用列区间定位标签文字
    xs = np.where(col > 0)[0]
    # 找出连续墨迹段（各标签文字/图标）
    segs, s0 = [], None
    for x in range(len(col)):
        if col[x] > 0 and s0 is None:
            s0 = x
        elif col[x] == 0 and s0 is not None:
            if x - s0 > 6:
                segs.append((int(s0), int(x)))
            s0 = None
    return segs


print('① 启动（工作台标签）:', tabs_ink('init'))
it = next((c for c in app.children(visible_only=True) if 5000 <= c['id'] < 5090 and '抖音' in (c['text'] or '')), None)
app.click(hwnd=it['hwnd'])
time.sleep(14)
print('② 打开抖音后      :', tabs_ink('after_douyin'))
it2 = next((c for c in app.children(visible_only=True) if 5000 <= c['id'] < 5090 and '小红书' in (c['text'] or '')), None)
if it2:
    app.click(hwnd=it2['hwnd'])
    time.sleep(12)
    print('③ 再打开小红书后  :', tabs_ink('after_xhs'))
print()
print('判读：若第 1 个墨迹段的起点在各步之间变化 → 已有标签在跳动')
app.stop()
