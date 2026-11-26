# -*- coding: utf-8 -*-
"""复现「点开更多收藏面板后闪烁」：点 » 后按 40ms 采样面板窗口可见性，统计开关次数"""
import ctypes
import ctypes.wintypes as wt
import time

import qa_lib as Q

Q.kill_all()
app = Q.App().start(wait=22)
time.sleep(2.5)
u32 = ctypes.windll.user32

# 先确保收藏栏满溢（有 >> 按钮）
btn = app.by_id(5091)
print('» 按钮存在:', bool(btn), '可见:', bool(btn and u32.IsWindowVisible(btn['hwnd'])) if btn else '-')

found = {}


def cb(h, l):
    cls = ctypes.create_unicode_buffer(64)
    u32.GetClassNameW(h, cls, 64)
    if cls.value == 'MEBmPanel':
        found['h'] = h
    return True


CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)

app.activate()
time.sleep(0.5)
if btn:
    app.click(cid=5091)
t0 = time.time()
timeline = []
while time.time() - t0 < 1.6:
    found.clear()
    u32.EnumWindows(CB(cb), 0)
    h = found.get('h')
    vis = bool(h and u32.IsWindowVisible(h))
    rc = wt.RECT()
    if h:
        u32.GetWindowRect(h, ctypes.byref(rc))
    timeline.append((round((time.time() - t0) * 1000), 1 if h else 0, 1 if vis else 0,
                     (rc.right - rc.left, rc.bottom - rc.top) if h else (0, 0)))
    time.sleep(0.04)

transitions = sum(1 for i in range(1, len(timeline)) if timeline[i][2] != timeline[i - 1][2])
print('采样 %d 点，可见性变化 %d 次（>=3 视为闪烁）' % (len(timeline), transitions))
for row in timeline[:24]:
    print('  t=%4dms 存在=%d 可见=%d 尺寸=%s' % row)
print('末态: 存在=%d 可见=%d' % (timeline[-1][1], timeline[-1][2]))
app.stop()
