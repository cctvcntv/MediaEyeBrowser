import ctypes
from ctypes import wintypes as wt
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wt.HWND
u.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
g = ctypes.WinDLL('gdi32')
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
class R(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
wr = R(); u.GetWindowRect(hwnd, ctypes.byref(wr))
W, H = wr.r - wr.l, wr.b - wr.t
class BIH(ctypes.Structure):
    _fields_ = [('biSize', wt.DWORD), ('biWidth', ctypes.c_long), ('biHeight', ctypes.c_long),
                ('biPlanes', wt.WORD), ('biBitCount', wt.WORD), ('biCompression', wt.DWORD),
                ('biSizeImage', wt.DWORD), ('biXPelsPerMeter', ctypes.c_long), ('biYPelsPerMeter', ctypes.c_long),
                ('biClrUsed', wt.DWORD), ('biClrImportant', wt.DWORD)]
class BI(ctypes.Structure):
    _fields_ = [('h', BIH)]
hdc = u.GetWindowDC(hwnd)
bi = BI(); bi.h.biSize = ctypes.sizeof(BIH); bi.h.biWidth = W; bi.h.biHeight = -H
bi.h.biPlanes = 1; bi.h.biBitCount = 32
g.CreateCompatibleDC.restype = wt.HDC
g.CreateCompatibleDC.argtypes = [wt.HDC]
g.CreateDIBSection.argtypes = [wt.HDC, ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
g.CreateDIBSection.restype = wt.HANDLE
mdc = g.CreateCompatibleDC(hdc)
buf = (ctypes.c_ubyte * (W * H * 4))()
hbmp = g.CreateDIBSection(mdc, ctypes.byref(bi), 0, None, 0, 0)
g.SelectObject.argtypes = [wt.HDC, wt.HANDLE]
g.SelectObject.restype = wt.HANDLE
g.SelectObject.argtypes = [wt.HDC, wt.HANDLE]
g.SelectObject.restype = wt.HANDLE
g.SelectObject(mdc, hbmp)
u.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]
u.PrintWindow.restype = wt.BOOL
u.PrintWindow(hwnd, mdc, 2)
class BM(ctypes.Structure):
    _fields_ = [('bmType', ctypes.c_long), ('bmWidth', ctypes.c_long), ('bmHeight', ctypes.c_long), ('bmWidthBytes', ctypes.c_long), ('bmPlanes', wt.WORD), ('bmBitsPixel', wt.WORD), ('bmBits', ctypes.c_void_p)]
bm = BM()
g.GetObjectW.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p]
g.GetObjectW.restype = ctypes.c_int
g.GetObjectW(hbmp, ctypes.sizeof(bm), ctypes.byref(bm))
g.GetDIBits.argtypes = [wt.HDC, wt.HANDLE, wt.UINT, wt.UINT, ctypes.c_void_p, ctypes.c_void_p, wt.UINT]
g.GetDIBits(mdc, hbmp, 0, H, buf, ctypes.byref(bi), 0)
u.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]
u.PrintWindow.restype = wt.BOOL
def px(x, y):
    i = (y * W + x) * 4
    return (buf[i+2], buf[i+1], buf[i])
# 顶部 14 行逐行统计主色（找"条"）
from collections import Counter
for y in range(0, 16):
    cnt = Counter()
    for x in range(0, W, 8):
        cnt[px(x, y)] += 1
    top = cnt.most_common(1)[0]
    print('y=%2d 主色: %s x%d' % (y, top[0], top[1]))
