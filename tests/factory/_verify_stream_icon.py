# -*- coding: utf-8 -*-
"""验证：信息流按钮图标 = 圆角三角形（收起空心 / 展开实心）；标签 ⓘ 仍为圆形"""
import ctypes
import ctypes.wintypes as wt
import time

from PIL import Image

import qa_lib as Q

Q.kill_all()
app = Q.App().start(wait=26)
u32 = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)


def kids():
    f = {}
    u32.EnumChildWindows(app.hwnd, CB(lambda ch, l: (f.__setitem__(u32.GetDlgCtrlID(ch), ch), True)[1]), 0)
    return f


def rect(h):
    rc = wt.RECT()
    u32.GetWindowRect(h, ctypes.byref(rc))
    return (rc.left, rc.top, rc.right, rc.bottom)


def profile(crop):
    bg = crop.getpixel((2, 2))
    rows = []
    for y in range(crop.height):
        xs = [x for x in range(crop.width)
              if sum(abs(a - b) for a, b in zip(crop.getpixel((x, y)), bg)) > 60]
        rows.append((len(xs), (min(xs), max(xs)) if xs else None))
    return rows


def grab(tag, cid):
    for attempt in range(5):
        app.activate()
        time.sleep(0.6)
        img = Image.open(app.shot(tag)).convert('RGB')
        r = rect(kids()[cid])
        crop = img.crop((r[0] - 3, r[1] - 3, r[2] + 3, r[3] + 3))
        rows = profile(crop)
        if any(c for c, _ in rows):
            return crop, rows
    return crop, rows


crop, rows = grab('icon_collapsed', 5090)
crop.resize((crop.width * 6, crop.height * 6), Image.NEAREST).save('shots/stream_icon_collapsed.png')
ink = [i for i, (c, _) in enumerate(rows) if c]
print('收起(空心) 尺寸%dx%d 墨迹行 %d..%d' % (crop.width, crop.height, ink[0], ink[-1]))
print('  剖面:', [c for c, _ in rows][ink[0]:ink[-1] + 1])
print('  横向跨度首/末:', rows[ink[0]][1], rows[ink[-1]][1])

app.click(cid=5090)          # 展开信息流面板 → 实心
time.sleep(3.0)
crop2, rows2 = grab('icon_expanded', 5090)
crop2.resize((crop2.width * 6, crop2.height * 6), Image.NEAREST).save('shots/stream_icon_expanded.png')
ink2 = [i for i, (c, _) in enumerate(rows2) if c]
print('展开(实心) 墨迹行 %d..%d' % (ink2[0], ink2[-1]))
print('  剖面:', [c for c, _ in rows2][ink2[0]:ink2[-1] + 1])
w = [c for c, _ in rows2]
top = ink2[0]
mid = ink2[len(ink2) // 2]
print('  宽度：顶=%d 中=%d → 线性增长 = %s' % (w[top], w[mid], '三角形 ✓' if w[mid] > w[top] else '✗'))

for cid in (6091, 6095):
    if cid in kids():
        r = rect(kids()[cid])
        app.activate()
        time.sleep(0.5)
        img3 = Image.open(app.shot('icon_label')).convert('RGB')
        cc = img3.crop((r[0] - 46, r[1] - 8, r[0] + 20, r[3] + 8))
        cc.resize((cc.width * 5, cc.height * 5), Image.NEAREST).save('shots/label_info_icon.png')
        print('标签 %d 的 ⓘ 区域已存 %s' % (cid, cc.size))
        break
app.stop()
print('done')
