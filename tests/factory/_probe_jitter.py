# -*- coding: utf-8 -*-
"""量测：鼠标移到收藏栏网站时，①标签栏（标签）②收藏项文字 是否发生位移；③收藏面板行图标尺寸/间距"""
import time

import numpy as np
from PIL import Image

import qa_lib as Q

Q.kill_all()
app = Q.App().start(wait=25)
l, t, r, b = app.rect


def grab(tag):
    return Image.open(app.shot('jitter_%s' % tag))


def ink_bbox(img, box, thr=150):
    a = np.asarray(img.convert('L').crop(box), dtype=int)
    ys, xs = np.where(a < thr)
    if not len(xs):
        return None
    return (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()), int((a < thr).sum()))


# 区域：标签栏（设计 y0..30 → 物理 0..75）在 x 60..1200 处的第一个标签
tagbox = (150, 0, 700, 75)
# 区域：收藏栏第一个收藏项（id 5000）
it = app.by_id(5000)
itbox = (it['rect'][0] - l, it['rect'][1] - t, it['rect'][2] - l, it['rect'][3] - t)

app.activate()
Q.u32.SetCursorPos(l + 1800, t + 900)          # 移开鼠标
time.sleep(1.2)
img0 = grab('idle')
b_tag0, b_it0 = ink_bbox(img0, tagbox), ink_bbox(img0, itbox)
print('静止: 标签栏墨迹=%s' % (b_tag0,))
print('静止: 收藏项墨迹=%s' % (b_it0,))

# 移到收藏项上（分几个时间点采样，观察是否跳动）
c = it['rect']
for i, wait in enumerate((0.25, 0.5, 1.0, 2.0)):
    Q.u32.SetCursorPos((c[0] + c[2]) // 2, (c[1] + c[3]) // 2)
    time.sleep(wait if i == 0 else 0.35)
    img = grab('hover%d' % i)
    bt, bi = ink_bbox(img, tagbox), ink_bbox(img, itbox)
    print('hover %-4s 标签栏墨迹=%s  收藏项墨迹=%s' % (wait, bt, bi))

# 收藏面板（点开收藏栏文件夹）
folder = next((x for x in app.children(visible_only=True) if 5000 <= x['id'] < 5090
               and x['text'] and x['text'] in ('AI研究', 'AI舆论靶场', '当前研究')), None)
if folder:
    app.click(hwnd=folder['hwnd'])
    time.sleep(1.2)
    pw = None
    for w in app.tops():
        if 'MEBmPanel' in w['cls']:
            pw = w
    print('面板窗口:', pw['rect'] if pw else '未出现')
    if pw:
        img = grab('panel')
        px0, py0 = pw['rect'][0] - l, pw['rect'][1] - t
        # 面板第一行：图标区域与文字起始（用墨迹左右边界估算）
        rowbox = (px0 + 6, py0 + 36, px0 + 220, py0 + 36 + 90)
        print('面板首行墨迹:', ink_bbox(img, rowbox, 200))
        Image.open(app.shot('panel_zoom')).crop((px0, py0, px0 + 360, py0 + 260)).resize((720, 520), Image.LANCZOS).save('shots/bm_panel_zoom.png')
        print('已存 shots/bm_panel_zoom.png')
app.stop()
