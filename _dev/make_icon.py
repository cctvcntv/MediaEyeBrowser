# -*- coding: utf-8 -*-
"""生成「舆情AI」科技感图标：app.ico（多尺寸）+ panel/logo.png（面板左上角）"""
import os
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np

OUT_ICO = r'D:\AIbrower\MediaEyeBrowser\app.ico'
OUT_PNG = r'D:\AIbrower\MediaEyeBrowser\panel\logo.png'
S = 1024  # 主尺寸

FONTS = {
    'cjk': [r'C:\Windows\Fonts\msyhbd.ttc', r'C:\Windows\Fonts\msyh.ttc', r'C:\Windows\Fonts\simhei.ttf'],
    'latin': [r'C:\Windows\Fonts\bahnschrift.ttf', r'C:\Windows\Fonts\segoeuib.ttf',
              r'C:\Windows\Fonts\arialbd.ttf', r'C:\Windows\Fonts\msyhbd.ttc'],
}


def pick(paths):
    for p in paths:
        if os.path.exists(p):
            return p
    raise SystemExit('找不到字体: %s' % paths)


def font(kind, size, index=0):
    return ImageFont.truetype(pick(FONTS[kind]), size, index=index)


def vertical_gradient(size, stops):
    """stops: [(t, (r,g,b)), ...] t∈[0,1] 自上而下"""
    h = size
    ys = np.linspace(0, 1, h)
    img = np.zeros((h, 3), dtype=float)
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        m = (ys >= t0) & (ys <= t1)
        if not m.any():
            continue
        k = ((ys[m] - t0) / max(1e-6, (t1 - t0)))[:, None]
        img[m] = np.array(c0, dtype=float) * (1 - k) + np.array(c1, dtype=float) * k
    return np.repeat(img[:, None, :], size, axis=1)   # → (size,size,3)


def diag_gradient(size, stops):
    """45° 对角渐变"""
    yy, xx = np.mgrid[0:size, 0:size]
    t = (xx + yy) / (2.0 * (size - 1))
    img = np.zeros((size, size, 3), dtype=float)
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        m = (t >= t0) & (t <= t1)
        k = ((t[m] - t0) / max(1e-6, (t1 - t0)))[:, None]
        img[m] = np.array(c0, dtype=float) * (1 - k) + np.array(c1, dtype=float) * k
    return img


# ---------- 1) 圆角方形底板：深空对角渐变 ----------
base_rgb = diag_gradient(S, [(0.0, (5, 14, 28)), (0.45, (10, 38, 68)), (0.78, (14, 76, 122)), (1.0, (8, 34, 60))])
base = Image.fromarray(base_rgb.astype(np.uint8), 'RGB')

mask = Image.new('L', (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.21), fill=255)

# 左上角柔光
glow_hl = Image.new('RGB', (S, S), (0, 0, 0))
g = np.zeros((S, S, 3), dtype=float)
yy, xx = np.mgrid[0:S, 0:S]
d = np.sqrt((xx - S * 0.26) ** 2 + (yy - S * 0.22) ** 2) / (S * 0.62)
halo = np.clip(1.0 - d, 0, 1) ** 2 * 90
g[:, :, 0] = halo * 0.35
g[:, :, 1] = halo * 0.75
g[:, :, 2] = halo
art = np.asarray(base, dtype=float) + g
base = Image.fromarray(np.clip(art, 0, 255).astype(np.uint8), 'RGB')

# ---------- 2) 科技网格 + 节点网络 ----------
grid = Image.new('RGBA', (S, S), (0, 0, 0, 0))
dg = ImageDraw.Draw(grid)
step = S // 16
for i in range(1, 16):
    a = 26 if i % 4 else 46
    dg.line([(i * step, 0), (i * step, S)], fill=(90, 220, 255, a), width=2)
    dg.line([(0, i * step), (S, i * step)], fill=(90, 220, 255, a), width=2)
# 节点网络（右上扇形区）
nodes = [(0.66, 0.14), (0.82, 0.22), (0.74, 0.34), (0.90, 0.40), (0.60, 0.28), (0.86, 0.10)]
pts = [(int(x * S), int(y * S)) for x, y in nodes]
links = [(0, 1), (0, 2), (1, 3), (2, 3), (4, 0), (1, 5), (4, 2), (4, 3)]
for a, b in links:
    dg.line([pts[a], pts[b]], fill=(120, 235, 255, 70), width=3)
for (x, y) in pts:
    dg.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(150, 245, 255, 190))
base = Image.alpha_composite(base.convert('RGBA'), grid)

# 雷达扫描弧（左上角，舆情监测意象）
radar = Image.new('RGBA', (S, S), (0, 0, 0, 0))
dr = ImageDraw.Draw(radar)
rc = (int(S * 0.06), int(S * 0.06))
for rr, aa, wd in ((int(S * 0.30), 150, 5), (int(S * 0.40), 90, 4), (int(S * 0.50), 50, 3)):
    dr.arc([rc[0] - rr, rc[1] - rr, rc[0] + rr, rc[1] + rr], start=8, end=82, fill=(120, 240, 255, aa), width=wd)
radar = radar.filter(ImageFilter.GaussianBlur(2))
grid = Image.alpha_composite(grid, radar)

# ---------- 3) 霓虹描边（多圈发光） ----------
border = Image.new('RGBA', (S, S), (0, 0, 0, 0))
db = ImageDraw.Draw(border)
for w, a in ((26, 26), (14, 60), (8, 130), (4, 235)):
    db.rounded_rectangle([w // 2, w // 2, S - 1 - w // 2, S - 1 - w // 2],
                         radius=int(S * 0.21), outline=(70, 225, 255, a), width=w)
border = border.filter(ImageFilter.GaussianBlur(1.2))
base = Image.alpha_composite(base, border)

# ---------- 4) 文字：舆情（白）× AI（青绿渐变）+ 发光 ----------
def text_layer(txt, fnt, xy, fill, anchor='mm', grad=None, glow=(80, 225, 255), blur=26, spread=3):
    """返回 (发光层, 实心层)"""
    glows = []
    for k in range(spread):
        lay = Image.new('RGBA', (S, S), (0, 0, 0, 0))
        ImageDraw.Draw(lay).text(xy, txt, font=fnt, fill=glow + (150,), anchor=anchor)
        glows.append(lay.filter(ImageFilter.GaussianBlur(blur * (k + 1) / spread)))
    solid = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(solid).text(xy, txt, font=fnt, fill=fill + (255,), anchor=anchor)
    if grad is not None:
        # 用文字做蒙版，铺渐变
        m = solid.split()[3]
        gr = Image.new('RGBA', (S, S), (0, 0, 0, 0))
        gr.paste(Image.fromarray(grad.astype(np.uint8)).convert('RGBA'), (0, 0), m)
        solid = gr
    return glows, solid


f_cjk = font('cjk', int(S * 0.275))
f_ai = font('latin', int(S * 0.50))

# 舆情
gl1, so1 = text_layer('舆情', f_cjk, (S // 2, int(S * 0.315)), (238, 250, 255), glow=(60, 200, 255), blur=30)
# AI：竖向渐变（青 → 青绿）
ai_grad = vertical_gradient(S, [(0.0, (86, 226, 255)), (0.55, (66, 210, 255)), (1.0, (124, 255, 208))])
gl2, so2 = text_layer('AI', f_ai, (S // 2, int(S * 0.615)), (255, 255, 255), grad=ai_grad,
                      glow=(60, 220, 255), blur=34, spread=4)

for lay in gl1 + gl2:
    base = Image.alpha_composite(base, lay)
base = Image.alpha_composite(base, so1)
base = Image.alpha_composite(base, so2)

# 底部强调线（主色短线 + 淡线）
acc = Image.new('RGBA', (S, S), (0, 0, 0, 0))
da = ImageDraw.Draw(acc)
y0 = int(S * 0.855)
da.rounded_rectangle([int(S * 0.30), y0, int(S * 0.70), y0 + int(S * 0.018)], radius=int(S * 0.009),
                     fill=(90, 235, 255, 235))
da.rounded_rectangle([int(S * 0.22), y0 + int(S * 0.032), int(S * 0.78), y0 + int(S * 0.041)],
                     radius=int(S * 0.005), fill=(120, 240, 255, 90))
base = Image.alpha_composite(base, acc)
acc = base.filter(ImageFilter.GaussianBlur(14))
base = Image.alpha_composite(acc, base)   # 轻微外发光

# 裁回圆角（去掉外发光溢出）
out = Image.new('RGBA', (S, S), (0, 0, 0, 0))
out.paste(base.convert('RGB'), (0, 0), mask)

# ---------- 5) 输出 ----------
sizes = [256, 128, 64, 48, 32, 24, 16]
imgs = [out.resize((n, n), Image.LANCZOS) for n in sizes]
imgs[0].save(OUT_ICO, format='ICO', sizes=[(n, n) for n in sizes])
out.resize((128, 128), Image.LANCZOS).save(OUT_PNG)
print('已生成', OUT_ICO, os.path.getsize(OUT_ICO), 'bytes')
print('已生成', OUT_PNG, os.path.getsize(OUT_PNG), 'bytes')
