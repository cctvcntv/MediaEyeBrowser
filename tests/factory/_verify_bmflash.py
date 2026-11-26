# -*- coding: utf-8 -*-
"""验证：更多收藏面板打开后连续抓帧，统计相邻帧差异（闪烁=大幅反复变化）"""
import ctypes
import ctypes.wintypes as wt
import time

from PIL import Image, ImageChops

import qa_lib as Q

Q.kill_all()
app = Q.App().start(wait=22)
time.sleep(2.5)
u32 = ctypes.windll.user32
btn = app.by_id(5091)
print('» 按钮:', bool(btn))

app.activate()
time.sleep(0.4)
if btn:
    app.click(cid=5091)
time.sleep(0.25)

# 找面板窗口
found = {}


def cb(h, l):
    cls = ctypes.create_unicode_buffer(64)
    u32.GetClassNameW(h, cls, 64)
    if cls.value == 'MEBmPanel':
        found['h'] = h
    return True


CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
u32.EnumWindows(CB(cb), 0)
h = found.get('h')
print('面板窗口:', bool(h), '| 可见:', bool(h and u32.IsWindowVisible(h)))

frames = []
for i in range(10):
    p = app.shot('bmf_%d' % i)
    frames.append(Image.open(p).convert('RGB'))
    time.sleep(0.06)

diffs = []
for a, b in zip(frames, frames[1:]):
    d = ImageChops.difference(a, b)
    bbox = d.getbbox()
    px = sum(1 for v in d.convert('L').getdata() if v > 8)
    diffs.append((px, bbox))
print('相邻帧差异（像素数, 变化区域）:')
for i, (px, bb) in enumerate(diffs):
    print('  帧%d→%d: %8d px  %s' % (i, i + 1, px, bb))
big = sum(1 for px, _ in diffs if px > 50000)
print('大幅变化帧对: %d / %d（双缓冲后应接近 0；>2 视为仍在闪烁）' % (big, len(diffs)))
app.stop()
