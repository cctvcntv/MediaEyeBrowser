# -*- coding: utf-8 -*-
"""强化闪帧量具：只抓「当前被 hover 的那一个条目」，高频循环 + 快速来回切换，
最大化 hover 过渡帧数，统计刷白帧比例。"""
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
rects = [it[1] for it in items[:3]]
y = (rects[0][1] + rects[0][3]) // 2
cx = [(r[0] + r[2]) // 2 for r in rects]

t0 = time.time()
frames = 0
washed = 0
last_switch = 0
order = [0, 1, 2, 1]
while time.time() - t0 < 8.0:
    el = time.time() - t0
    if el - last_switch > 0.06:      # 每 60ms 换一个条目 → 持续触发 hover 过渡
        last_switch = el
        order.append(order.pop(0))
        u.SetCursorPos(cx[order[0]], y)
    i = order[0]
    img = ImageGrab.grab(bbox=rects[i]).convert('L')
    sd = ImageStat.Stat(img).stddev[0]
    frames += 1
    if sd < 20:
        washed += 1

print('强化扫描 %.1fs：采样 %d 帧，刷白帧 %d → %.2f%%' % (time.time() - t0, frames, washed, 100.0 * washed / max(1, frames)))
print('判定：%s' % ('✅ 无闪烁' if washed == 0 else '⚠ 仍有闪帧'))
