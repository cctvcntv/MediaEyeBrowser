# -*- coding: utf-8 -*-
"""探针 v4：把「内容缺失帧」整幅存盘（两个条目 + 上下各留白），便于直接看是什么颜色/什么状态。"""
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
r0 = items[0][1]; r1 = items[1][1]
box = (r0[0] - 6, r0[1] - 10, r1[2] + 6, r1[3] + 10)

def std_of(rc):
    img = ImageGrab.grab(bbox=rc).convert('L')
    return ImageStat.Stat(img).stddev[0], img

x0, x1 = (r0[0] + r0[2]) // 2, (r1[0] + r1[2]) // 2
y = (r0[1] + r0[3]) // 2
saved = 0
for step in range(120):
    x = x0 if (step // 6) % 2 == 0 else x1
    u.SetCursorPos(x, y)
    time.sleep(0.018)
    s0, _ = std_of(r0)
    s1, _ = std_of(r1)
    if (s0 < 6 or s1 < 6) and saved < 3:
        full = ImageGrab.grab(bbox=box)
        p = r'D:\AIbrower\MediaEyeBrowser\_dev\bmf_blank%d.png' % saved
        full.save(p)
        print('步 %d: std(item0)=%.2f std(item1)=%.2f → 存 %s' % (step, s0, s1, p))
        saved += 1
        time.sleep(0.12)
if saved == 0:
    print('未捕获到低对比帧（120 步）')
else:
    print('共存 %d 张' % saved)
