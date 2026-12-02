# -*- coding: utf-8 -*-
"""探针 v2：抓取收藏栏条目内固定像素的逐帧 RGB，定位「闪」到底是什么颜色。
同时把出现异常色的帧整块存 PNG，便于肉眼/vision 复核。
"""
import ctypes, ctypes.wintypes as wt, time, sys, collections
from PIL import ImageGrab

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
        b = ctypes.create_unicode_buffer(64); u.GetWindowTextW(c, b, 64)
        items.append((cid, b.value, (r.left, r.top, r.right, r.bottom)))
    return True
u.EnumChildWindows(h, ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
items.sort(key=lambda x: x[0])

r0 = items[0][2]; r1 = items[1][2]
cy = (r0[1] + r0[3]) // 2
px = r0[1] + 6 if False else r0[2] - 8        # 条目右端内侧（避开图标与文字，取 pill 边缘）
sx, sy = r0[2] - 8, cy
x0, x1 = (r0[0] + r0[2]) // 2, (r1[0] + r1[2]) // 2
print('采样点 (%d,%d) 位于条目0 右内侧；条目0=%s 条目1=%s' % (sx, sy, r0, r1))

def grab1():
    img = ImageGrab.grab(bbox=(sx, sy, sx + 3, sy + 3))
    return img.getpixel((1, 1))

hist = collections.Counter()
frames = []
for step in range(70):
    x = x0 if (step // 5) % 2 == 0 else x1
    u.SetCursorPos(x, (r0[1] + r0[3]) // 2)
    time.sleep(0.025)
    c = grab1()
    hist[c] += 1
    frames.append((step, c))
print('采样点颜色分布（RGB: 帧数）：')
for c, n in hist.most_common(8):
    print('   %s : %d' % (c, n))

common = hist.most_common(1)[0][0]
odd = [f for f in frames if f[1] != common]
print('非主流色帧数: %d' % len(odd))
if odd:
    step, c = odd[0]
    print('   首个异常帧 step=%d 颜色=%s' % (step, c))
    box = (r0[0] - 4, r0[1] - 4, r1[2] + 4, r1[3] + 4)
    ImageGrab.grab(bbox=box).save(r'D:\AIbrower\MediaEyeBrowser\_dev\bmf_odd.png')
    print('   已存异常帧 _dev/bmf_odd.png (整块两个条目)')
box2 = (r0[0] - 4, r0[1] - 4, r1[2] + 4, r1[3] + 4)
u.SetCursorPos(x0, cy); time.sleep(0.4)
ImageGrab.grab(bbox=box2).save(r'D:\AIbrower\MediaEyeBrowser\_dev\bmf_hover.png')
u.SetCursorPos(20, 1400); time.sleep(0.4)
ImageGrab.grab(bbox=box2).save(r'D:\AIbrower\MediaEyeBrowser\_dev\bmf_idle.png')
print('已存 hover / idle 对照帧')
