import ctypes, ctypes.wintypes as wt, sys
from PIL import Image

u = ctypes.windll.user32; g = ctypes.windll.gdi32
u.SetProcessDPIAware()
title = sys.argv[1] if len(sys.argv) > 1 else 'AI键鼠小助手'
out = sys.argv[2] if len(sys.argv) > 2 else 'D:/AIbrower/MediaEyeBrowser/_dev/helper_shot.png'
hwnd = u.FindWindowW(None, title)
if not hwnd:
    print('no window'); sys.exit(1)
r = wt.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
w, h = r.right - r.left, r.bottom - r.top
hdc = u.GetWindowDC(hwnd); mdc = g.CreateCompatibleDC(hdc)
bmp = g.CreateCompatibleBitmap(hdc, w, h)
g.SelectObject(mdc, bmp)
ok = u.PrintWindow(hwnd, mdc, 2)   # PW_RENDERFULLCONTENT
class BMI(ctypes.Structure):
    _fields_ = [('biSize', wt.DWORD), ('biWidth', wt.LONG), ('biHeight', wt.LONG),
                ('biPlanes', wt.WORD), ('biBitCount', wt.WORD), ('biCompression', wt.DWORD),
                ('biSizeImage', wt.DWORD), ('biXPelsPerMeter', wt.LONG), ('biYPelsPerMeter', wt.LONG),
                ('biClrUsed', wt.DWORD), ('biClrImportant', wt.DWORD),
                ('r', wt.DWORD), ('g', wt.DWORD), ('b', wt.DWORD), ('a', wt.DWORD)]
bi = BMI(); bi.biSize = ctypes.sizeof(BMI); bi.biWidth = w; bi.biHeight = -h
bi.biPlanes = 1; bi.biBitCount = 32; bi.biCompression = 0
buf = ctypes.create_string_buffer(w * h * 4)
g.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
img = Image.frombuffer('RGBA', (w, h), buf, 'raw', 'BGRA', 0, 1).convert('RGB')
img.save(out)
print('PrintWindow=', ok, 'size=', w, 'x', h, '->', out)
g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(hwnd, hdc)
