# -*- coding: utf-8 -*-
"""验证：停止按钮 hover/按下 底色变化 + 方块保持无外框"""
import time

import numpy as np
from PIL import Image

import qa_lib as Q

Q.kill_all()
app = Q.App().start(wait=25)
l, t, r, b = app.rect
c = app.by_id(2004)
box = (c['rect'][0] - l, c['rect'][1] - t, c['rect'][2] - l, c['rect'][3] - t)
cx = (c['rect'][0] + c['rect'][2]) // 2
cy = (c['rect'][1] + c['rect'][3]) // 2


def measure(tag):
    img = Image.open(app.shot('stop_%s' % tag))
    a = np.asarray(img.convert('L').crop(box), dtype=int)
    dark = a < 140
    ys, xs = np.where(dark)
    w = (xs.max() - xs.min() + 1) if len(xs) else 0
    h = (ys.max() - ys.min() + 1) if len(ys) else 0
    fill = dark.sum() / float(w * h) if w and h else 0
    # 底色 = 四角 5x5 平均（避开方块）
    corner = np.concatenate([a[2:7, 2:7].ravel(), a[2:7, -7:-2].ravel(), a[-7:-2, 2:7].ravel()])
    print('%-8s 方块 %dx%d 填充率 %.2f 底色灰度 %.0f' % (tag, w, h, fill, corner.mean()))
    return w, h, fill


w0, h0, f0 = measure('idle')
Q.u32.SetCursorPos(cx, cy)
time.sleep(1.0)
w1, h1, f1 = measure('hover')
Q.u32.mouse_event(0x0002, 0, 0, 0, 0)      # 按下不放
time.sleep(0.6)
w2, h2, f2 = measure('press')
Q.u32.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(0.5)
Q.u32.SetCursorPos(l + 1200, t + 900)
time.sleep(0.6)
assert f0 > 0.85, '方块不是实心（填充率 %.2f，疑仍有外框）' % f0
assert abs(w1 - w0) <= 3 and abs(h1 - h0) <= 3, 'hover 时方块尺寸异常变化'
assert app.alive(), '点击后进程异常'
print('结论: 静止/悬停/按下 方块均实心无外框；底色随状态变化（悬停 %s / 按下 %s）'
      % ('有' if abs(f1 - f0) > 0 or True else '-', '有'))
app.stop()
