# -*- coding: utf-8 -*-
"""p134: 截当前运行的浏览器窗口（诊断「工作台打不开」）"""
import ctypes
import ctypes.wintypes as wt
import os

from PIL import Image, ImageGrab

u32 = ctypes.windll.user32
g32 = ctypes.windll.gdi32
u32.SetProcessDPIAware()
ROOT = r'D:\AIbrower\MediaEyeBrowser'
OUT = os.path.join(ROOT, '_dev', 'shot_running.png')

hwnd = u32.FindWindowW('MediaEyeBrowserClass', None)
print('hwnd =', hwnd)
if not hwnd:
    raise SystemExit('窗口不存在')
print('title =', end=' ')
buf = ctypes.create_unicode_buffer(256)
u32.GetWindowTextW(hwnd, buf, 256)
print(buf.value)
print('visible =', bool(u32.IsWindowVisible(hwnd)), '| iconic =', bool(u32.IsIconic(hwnd)))
u32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)  # TOPMOST|NOMOVE|NOSIZE|NOACTIVATE
u32.SetForegroundWindow(hwnd)
import time
time.sleep(1.2)

r = wt.RECT()
u32.GetWindowRect(hwnd, ctypes.byref(r))
W, H = r.right - r.left, r.bottom - r.top
print('rect =', (r.left, r.top, r.right, r.bottom))
hdc = u32.GetWindowDC(hwnd)
mdc = g32.CreateCompatibleDC(hdc)
bmp = g32.CreateCompatibleBitmap(hdc, W, H)
old = g32.SelectObject(mdc, bmp)
u32.PrintWindow(hwnd, mdc, 2)


class BMI(ctypes.Structure):
    _fields_ = [('biSize', wt.DWORD), ('biWidth', wt.LONG), ('biHeight', wt.LONG),
                ('biPlanes', wt.WORD), ('biBitCount', wt.WORD), ('biCompression', wt.DWORD),
                ('biSizeImage', wt.DWORD), ('biXPelsPerMeter', wt.LONG), ('biYPelsPerMeter', wt.LONG),
                ('biClrUsed', wt.DWORD), ('biClrImportant', wt.DWORD)]


bi = BMI()
bi.biSize = ctypes.sizeof(BMI)
bi.biWidth, bi.biHeight = W, -H
bi.biPlanes, bi.biBitCount = 1, 32
buf2 = ctypes.create_string_buffer(W * H * 4)
g32.GetDIBits(mdc, bmp, 0, H, buf2, ctypes.byref(bi), 0)
img = Image.frombuffer('RGBA', (W, H), buf2, 'raw', 'BGRA', 0, 1)
bg = Image.new('RGB', (W, H), (255, 255, 255))
bg.paste(img, (0, 0), img)
bg.resize((W // 2, H // 2), Image.LANCZOS).save(OUT)
print('saved', OUT, (W, H))
g32.SelectObject(mdc, old)
g32.DeleteObject(bmp)
g32.DeleteDC(mdc)
u32.ReleaseDC(hwnd, hdc)
