# -*- coding: utf-8 -*-
"""闪帧率量具：鼠标以 4px 步长缓慢扫过收藏栏 4 个条目，高频抓帧，
统计「条目区域灰度标准差 < 20」的帧占比（= 内容被刷白的帧 = 闪）。
用法: python _dev/bm_flash_rate.py   → 打印 before/after 可比的数字
"""
import ctypes, ctypes.wintypes as wt, time, sys
from PIL import ImageGrab, ImageStat

u = ctypes.windll.user32
u.SetProcessDPIAware()
h = u.FindWindowW('MediaEyeBrowserClass', None)
if not h:
    print('未找到主窗口'); sys.exit(1)
u.ShowWindow(h, 9); u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0001 | 0x0002); u.SetForegroundWindow(h)
time.sleep(0.9)

items = []
def cb(c, l):
    cid = u.GetDlgCtrlID(c)
    if 5000 <= cid < 5090 and u.IsWindowVisible(c):
        r = wt.RECT(); u.GetWindowRect(c, ctypes.byref(r))
        items.append((cid, (r.left, r.top, r.right, r.bottom)))
    return True
u.EnumChildWindows(h, ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
items.sort(key=lambda x: x[0])
if len(items) < 3:
    print('条目不足'); sys.exit(1)

rects = [it[1] for it in items[:3]]
y = (rects[0][1] + rects[0][3]) // 2
x_start = rects[0][0] + 10
x_end = rects[2][2] - 10

total = 0
washed = 0
per_item = [0, 0, 0]
per_item_total = [0, 0, 0]
t0 = time.time()
x = x_start
step = 6
direction = 1
while time.time() - t0 < 4.0:
    u.SetCursorPos(x, y)
    for i, rc in enumerate(rects):
        img = ImageGrab.grab(bbox=rc).convert('L')
        sd = ImageStat.Stat(img).stddev[0]
        total += 1
        per_item_total[i] += 1
        if sd < 20:
            washed += 1
            per_item[i] += 1
    x += step * direction
    if x >= x_end or x <= x_start:
        direction = -direction

print('扫描 %.1fs 采样 %d 帧（3 个条目）' % (time.time() - t0, total))
print('刷白帧(标准差<20): %d → 占比 %.1f%%' % (washed, 100.0 * washed / max(1, total)))
for i in range(3):
    print('  条目%d(id=%d): %d/%d = %.1f%%' % (i, items[i][0], per_item[i], per_item_total[i],
                                               100.0 * per_item[i] / max(1, per_item_total[i])))
