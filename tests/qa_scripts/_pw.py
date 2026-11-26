import ctypes, time
from ctypes import wintypes
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
class R(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
wr = R(); u.GetWindowRect(hwnd, ctypes.byref(wr))
W, H = wr.r - wr.l, wr.b - wr.t
hdc = u.GetWindowDC(hwnd)
from ctypes import wintypes as wt
class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [('biSize', wt.DWORD), ('biWidth', ctypes.c_long), ('biHeight', ctypes.c_long),
                ('biPlanes', wt.WORD), ('biBitCount', wt.WORD), ('biCompression', wt.DWORD),
                ('biSizeImage', wt.DWORD), ('biXPelsPerMeter', ctypes.c_long), ('biYPelsPerMeter', ctypes.c_long),
                ('biClrUsed', wt.DWORD), ('biClrImportant', wt.DWORD)]
class BITMAPINFO(ctypes.Structure):
    _fields_ = [('bmiHeader', BITMAPINFOHEADER)]
bi = BITMAPINFO()
bi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
bi.bmiHeader.biWidth = W
bi.bmiHeader.biHeight = -H
bi.bmiHeader.biPlanes = 1
bi.bmiHeader.biBitCount = 32
bi.bmiHeader.biCompression = 0
buf = (ctypes.c_ubyte * (W * H * 4))()
gdi32 = ctypes.WinDLL('gdi32')
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
mdc = gdi32.CreateCompatibleDC(hdc)
gdi32.CreateDIBSection.restype = wintypes.HANDLE
hbmp = gdi32.CreateDIBSection(mdc, ctypes.byref(bi), 0, None, 0, 0)
old = gdi32.SelectObject(mdc, hbmp)
u.PrintWindow(hwnd, mdc, 2)  # PW_RENDERFULLCONTENT
# 读像素
class BITMAP(ctypes.Structure):
    _fields_ = [('bmType', ctypes.c_long), ('bmWidth', ctypes.c_long), ('bmHeight', ctypes.c_long),
                ('bmWidthBytes', ctypes.c_long), ('bmPlanes', wt.WORD), ('bmBitsPixel', wt.WORD), ('bmBits', ctypes.c_void_p)]
bm = BITMAP()
gdi32.GetObjectW(hbmp, ctypes.sizeof(bm), ctypes.byref(bm))
gdi32.GetDIBits(mdc, hbmp, 0, H, buf, ctypes.byref(bi), 0)
def px(x, y):
    i = (y * W + x) * 4
    return (buf[i+2], buf[i+1], buf[i])
print('窗口客户区顶部像素采样（窗口内部实际绘制）:')
for x in (4, 8, 16, 30, 60, 100, 200):
    print('  x=%3d y=2: %s   y=6: %s   y=14: %s' % (x, px(x, 2), px(x, 6), px(x, 14)))
# 弧检测：找激活白标签左角
gdi32.SelectObject(mdc, old)
gdi32.DeleteObject(hbmp)
gdi32.DeleteDC(mdc)
u.ReleaseDC(hwnd, hdc)
