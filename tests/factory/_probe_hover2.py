# -*- coding: utf-8 -*-
"""修后验证：横向扫过收藏栏 chips，抓条带区域，统计亮度波动（灰闪=亮度尖峰）"""
import ctypes, ctypes.wintypes as wt, time
from PIL import Image, ImageGrab, ImageChops
import qa_lib as Q
Q.kill_all(); app = Q.App().start(wait=22); time.sleep(2.5); app.activate()
u32 = ctypes.windll.user32
# 收藏项 id 区间 = ID_BM_BASE..ID_BM_MANAGE-1（由 grep 提供）
BASE, MANAGE = 5000, 5090
btns = []
for cid in range(BASE, MANAGE):
    b = app.by_id(cid)
    if not b: continue
    rc = wt.RECT(); u32.GetWindowRect(b['hwnd'], ctypes.byref(rc))
    btns.append((cid, rc.left, rc.top, rc.right, rc.bottom))
btns.sort(key=lambda x: x[1])
print('收藏项数量:', len(btns), ' 前3:', btns[:3])
if not btns: app.stop(); raise SystemExit
top = min(b[2] for b in btns); bot = max(b[4] for b in btns)
left = btns[0][1] - 6; right = min(btns[min(len(btns)-1, 6)][3] + 6, 3800)
print('条带区域:', (left, top - 4, right, bot + 4))
y = (top + bot) // 2
frames = []
xs = []
for i in range(16):
    x = left + (right - left - 1) * i // 15
    u32.SetCursorPos(x, y); time.sleep(0.08)
    frames.append(ImageGrab.grab(bbox=(left, top - 4, right, bot + 4)).convert('L'))
    xs.append(x)
means = [sum(f.getdata()) / (f.width * f.height) for f in frames]
print('亮度序列:', [round(m, 1) for m in means])
print('亮度极差: %.1f（越小越稳；灰闪会 > 6）' % (max(means) - min(means)))
maxd = 0; where = None
for i, (a, b) in enumerate(zip(frames, frames[1:])):
    d = ImageChops.difference(a, b)
    px = sum(1 for v in d.getdata() if v > 18)
    if px > maxd: maxd, where = px, (i, xs[i], xs[i+1])
print('相邻帧最大变化: %d px @ 帧%s' % (maxd, where))
frames[8].save('shots/hover_strip.png')
app.stop()
