# -*- coding: utf-8 -*-
"""探针：鼠标在收藏栏条目上移动时，逐帧抓小区域判定是否出现「闪」（帧间底色异常）。
判据：把目标条目的矩形按比例缩到 40x12 的补丁，比较各帧的均值色；
      若某帧均值与其它帧差异 > 25（灰度），且该帧颜色接近窗口背景/纯白 → 判为闪帧。
"""
import ctypes, ctypes.wintypes as wt, time, sys
from PIL import ImageGrab, Image

u = ctypes.windll.user32
u.SetProcessDPIAware()

h = u.FindWindowW('MediaEyeBrowserClass', None)
if not h:
    print('未找到主窗口'); sys.exit(1)

u.ShowWindow(h, 9)
u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0001 | 0x0002)
u.SetForegroundWindow(h)
time.sleep(0.8)

# 枚举收藏栏条目（id 5000..5089）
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
print('收藏条目 %d 个:' % len(items))
for cid, name, rc in items[:6]:
    print('   id=%d "%s" %s' % (cid, name, rc))
if len(items) < 2:
    print('条目不足，无法做跨条目移动测试'); sys.exit(1)

def patch(rc, name=''):
    img = ImageGrab.grab(bbox=rc)
    img = img.convert('L').resize((40, 12))
    px = list(img.getdata())
    return sum(px) / len(px)

# 基线：不 hover 时（光标移到远处）的条目底色
u.SetCursorPos(20, 1200)
time.sleep(0.4)
base = patch(items[0][2], 'idle')
print('空闲底色灰度: %.1f' % base)

# 逐帧采样：光标在 item0 与 item1 之间来回移动
r0, r1 = items[0][2], items[1][2]
x0 = (r0[0] + r0[2]) // 2
x1 = (r1[0] + r1[2]) // 2
y = (r0[1] + r0[3]) // 2
samples = []          # (t_ms, item0灰度, item1灰度)
t0 = time.time()
for step in range(60):
    x = x0 if (step // 4) % 2 == 0 else x1
    u.SetCursorPos(x, y)
    time.sleep(0.03)
    samples.append((int((time.time() - t0) * 1000), patch(r0), patch(r1)))

g0 = [s[1] for s in samples]
g1 = [s[2] for s in samples]
def report(name, arr):
    lo, hi = min(arr), max(arr)
    print('%s: 帧数=%d 灰度 min=%.1f max=%.1f 峰峰值=%.1f' % (name, len(arr), lo, hi, hi - lo))
    if hi - lo > 25:
        print('   ⚠ 帧间跳变 >25 → 存在闪烁（疑似擦背景露底）')
        spikes = [s for s in samples if abs(s[1] - (lo + hi) / 2) > 25]
        print('   异常帧示例(ms,item0,item1):', spikes[:5])
    else:
        print('   ✅ 帧间稳定（无闪烁）')
report('item0(目标)', g0)
report('item1(邻居)', g1)
print('空闲基线 %.1f / item0 均值 %.1f / item1 均值 %.1f' % (base, sum(g0)/len(g0), sum(g1)/len(g1)))
