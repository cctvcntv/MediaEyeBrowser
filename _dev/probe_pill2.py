# -*- coding: utf-8 -*-
"""密集轮廓 + 角点颜色：判断是"区域被去掉"还是"底色变化" """
import ctypes, subprocess, time
from ctypes import wintypes as wt
from PIL import Image, ImageGrab
import numpy as np

u = ctypes.WinDLL('user32')
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool

proc = subprocess.Popen([r'D:\AIbrower\MediaEyeBrowser\MediaEyeBrowser.exe'],
                        cwd=r'D:\AIbrower\MediaEyeBrowser')
pid = proc.pid
hw = []


def find_win():
    hw.clear()

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, l):
        pp = wt.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pp))
        if pp.value == pid and u.IsWindowVisible(h):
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
    img = ImageGrab.grab(bbox=(wr.left, wr.top, wr.left + 900, wr.top + 200), all_screens=True)
    a = np.asarray(img.convert('RGB'), dtype=int)
    gray = np.logical_and(np.abs(a[:, :, 0] - 233) < 10, np.abs(a[:, :, 2] - 239) < 10)
    print('--- %s  地址框 物理(%d,%d %dx%d) ---' % (tag, ex, ey, ew, eh))
    prof = []
    for y in range(ey, ey + eh):
        row = np.nonzero(gray[y, ex - 8:ex + 80])[0]
        prof.append(int(row[0]) - 8 if len(row) else 99)
    print('   左边界偏移(相对框左, 逐行):', prof[:10], '...', prof[-6:])
    print('   角点色: (框左-1,顶+1)=%s (框左,顶)=%s (框左+3,顶+3)=%s (框左+10,顶+10)=%s'
          % (tuple(a[ey + 1, ex - 1]), tuple(a[ey, ex]), tuple(a[ey + 3, ex + 3]), tuple(a[ey + 10, ex + 10])))
    print('   框外左侧 3px 是否同色: %s %s %s' % (tuple(a[ey + 32, ex - 1]), tuple(a[ey + 32, ex - 2]), tuple(a[ey + 32, ex - 3])))


time.sleep(2.2)
probe('t=2.2s')
time.sleep(3.0)
probe('t=5.2s')
time.sleep(3.0)
probe('t=8.2s')
u.PostMessageW(find_win(), 0x0010, 0, 0)
print('已请求关闭')
