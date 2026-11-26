# -*- coding: utf-8 -*-
"""验证：胶囊形状是否稳定（不再变方）+ 工作台图标放大 + ✕ 区域底色是否与标签一致"""
import ctypes, subprocess, time
from ctypes import wintypes as wt
from PIL import Image, ImageGrab
import numpy as np

u = ctypes.WinDLL('user32')
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool

subprocess.Popen([r'D:\AIbrower\MediaEyeBrowser\MediaEyeBrowser.exe'],
                 cwd=r'D:\AIbrower\MediaEyeBrowser')
time.sleep(0.5)
# 取 PID：用刚启动的窗口枚举
pid = None
hw = []


def find_win():
    hw.clear()

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, l):
        pp = wt.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pp))
        b = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(h, b, 64)
        if 'MEBMainClass' in b.value and u.IsWindowVisible(h):
            r = wt.RECT()
            u.GetWindowRect(h, ctypes.byref(r))
            hw.append((h, (r.right - r.left) * (r.bottom - r.top)))
        return True

    u.EnumWindows(cb, 0)
    return max(hw, key=lambda x: x[1])[0] if hw else None


def probe(tag):
    h = find_win()
    wr = wt.RECT()
    u.GetWindowRect(h, ctypes.byref(wr))
    e = u.GetDlgItem(h, 2010)
    er = wt.RECT()
    u.GetWindowRect(e, ctypes.byref(er))
    ex, ey = er.left - wr.left, er.top - wr.top
    ew, eh = er.right - er.left, er.bottom - er.top
    img = ImageGrab.grab(bbox=(wr.left, wr.top, wr.left + 900, wr.top + 260), all_screens=True)
    a = np.asarray(img.convert('RGB'), dtype=int)
    gray = np.logical_and(np.abs(a[:, :, 0] - 233) < 12, np.abs(a[:, :, 2] - 239) < 12)
    # 胶囊左端轮廓（找胶囊最左端那列起，逐行第一处非白→灰的偏移）
    prof = []
    for y in range(100, 155, 6):     # 胶囊中段（避开文字与角）
        row = np.nonzero(gray[y, 200:500])[0]
        prof.append(int(row[0]) + 200 if len(row) else -1)
    # 角检查：胶囊左上角 (x0, y0) 附近是否被灰色填满（方形）
    x0, y0 = int(prof[0]) - 1 if prof and prof[0] > 0 else 380, 80
    corner = [tuple(a[y0 + dy, x0 + dx]) for dy, dx in ((0, 0), (1, 1), (2, 2), (0, 3), (3, 0))]
    print('%-7s Edit物理(%d,%d %dx%d) 中段左边界 x=%s | 左上角像素 %s'
          % (tag, ex, ey, ew, eh, prof, corner))
    # 工作台图标主色像素
    icon = a[180:215, 15:100]
    m = np.logical_and(np.abs(icon[:, :, 0] - 28) < 30, np.abs(icon[:, :, 1] - 148) < 35)
    print('        工作台图标主色像素 = %d' % int(m.sum()))
    return a, wr


prev = 0
a = None
for t, tag in ((2.5, 't=2.5s'), (5.5, 't=5.5s'), (9.0, 't=9.0s'), (13.0, 't=13s')):
    time.sleep(t - prev)
    prev = t
    a, wr = probe(tag)

# ✕ 区域底色一致性：激活标签内在标题右侧取样，看是否出现非标签底色的圆角轮廓
if a is not None:
    row = a[38, 200:560]          # 标签中部一行（工作台标签 x15..190，含 ✕ 区 115..190）
    uniq = {}
    for px in row:
        t3 = tuple(px)
        uniq[t3] = uniq.get(t3, 0) + 1
    top = sorted(uniq.items(), key=lambda kv: -kv[1])[:4]
    print('标签中部一行主要颜色:', [(c, n) for c, n in top])

h = find_win()
u.PostMessageW(h, 0x0010, 0, 0)
print('已请求关闭')

