# -*- coding: utf-8 -*-
"""探针 v3：用「区域内灰度标准差」判内容是否消失（std≈0 = 空白帧 = 闪）。
同时对条目0（被 hover 的）与条目1（邻居）分别采样，定位是谁在重绘。
"""
import ctypes, ctypes.wintypes as wt, time, sys
from PIL import ImageGrab, Image, ImageStat

u = ctypes.windll.user32
u.SetProcessDPIAware()
h = u.FindWindowW('MediaEyeBrowserClass', None)
if not h:
    print('未找到主窗口'); sys.exit(1)
u.ShowWindow(h, 9); u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0001 | 0x0002); u.SetForegroundWindow(h)
time.sleep(0.8)

items = []
def cb(c, l):
    cid = u.GetDlgCtrlID(c)
    if 5000 <= cid < 5090 and u.IsWindowVisible(c):
        r = wt.RECT(); u.GetWindowRect(c, ctypes.byref(r))
        items.append((cid, (r.left, r.top, r.right, r.bottom)))
    return True
u.EnumChildWindows(h, ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
items.sort(key=lambda x: x[0])
r0, r1 = items[0][1], items[1][1]

def region_stats(rc):
    img = ImageGrab.grab(bbox=rc).convert('L')
    st = ImageStat.Stat(img)
    return st.mean[0], st.stddev[0]

x0, x1 = (r0[0] + r0[2]) // 2, (r1[0] + r1[2]) // 2
y = (r0[1] + r0[3]) // 2

print('逐帧采样（mean/std）：hover 在条目0 与条目1 之间来回切换')
low0 = low1 = 0
rows = []
for step in range(80):
    x = x0 if (step // 5) % 2 == 0 else x1
    u.SetCursorPos(x, y)
    time.sleep(0.022)
    m0, s0 = region_stats(r0)
    m1, s1 = region_stats(r1)
    rows.append((step, m0, s0, m1, s1))
    if s0 < 3: low0 += 1
    if s1 < 3: low1 += 1

print('条目0 std<3（内容缺失）帧数: %d / %d' % (low0, len(rows)))
print('条目1 std<3（内容缺失）帧数: %d / %d' % (low1, len(rows)))
print('\n前 16 帧: step | item0 mean/std | item1 mean/std')
for r in rows[:16]:
    print('  %2d | %6.1f / %5.2f | %6.1f / %5.2f' % r)

bad = [r for r in rows if r[2] < 3 or r[4] < 3]
if bad:
    s = bad[0]
    print('\n首个空白帧 step=%d（item0 std=%.2f, item1 std=%.2f）→ 存图' % (s[0], s[2], s[4]))
