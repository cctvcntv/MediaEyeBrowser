# -*- coding: utf-8 -*-
"""量测：悬停收藏栏网站时，提示小标签（tip 窗口）自身是否会跳动/闪烁"""
import time

import qa_lib as Q

Q.kill_all()
app = Q.App().start(wait=25)
l, t, r, b = app.rect
it = next((c for c in app.children(visible_only=True) if 5000 <= c['id'] < 5090 and c['text']), None)
print('收藏项:', it['text'], it['rect'])
c = it['rect']
app.activate()
Q.u32.SetCursorPos(l + 1800, t + 900)
time.sleep(1.0)


def tips():
    out = []
    for w in app.tops():
        if w['cls'] == 'Static' and w['hwnd'] != app.hwnd and w['rect'][2] - w['rect'][0] < 900:
            out.append((w['title'][:36].replace('\n', '|'), w['rect']))
    return out


print('移入前 tip:', tips())
Q.u32.SetCursorPos((c[0] + c[2]) // 2, (c[1] + c[3]) // 2)
for i in range(10):
    time.sleep(0.45)
    print('  t=%.1fs tip=%s' % ((i + 1) * 0.45, tips()))
# 轻微移动光标（仍在同一项内）看提示是否重排
Q.u32.SetCursorPos((c[0] + c[2]) // 2 + 30, (c[1] + c[3]) // 2)
for i in range(4):
    time.sleep(0.45)
    print('  移动后 t=%.1fs tip=%s' % ((i + 1) * 0.45, tips()))
app.stop()
