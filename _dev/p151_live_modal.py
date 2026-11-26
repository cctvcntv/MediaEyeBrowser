# -*- coding: utf-8 -*-
"""p151: 实测全文弹层（打开 → 滚动 → 截图），确认新版不再闪烁/渲染正常"""
import ctypes
import ctypes.wintypes as wt
import os
import subprocess
import time

from PIL import Image

u = ctypes.windll.user32
g32 = ctypes.windll.gdi32
u.SetProcessDPIAware()
ROOT = r'D:\AIbrower\MediaEyeBrowser'

subprocess.run(['powershell', '-NoProfile', '-Command',
                'Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force'],
               capture_output=True)
time.sleep(2.5)
subprocess.Popen([os.path.join(ROOT, 'MediaEyeBrowser.exe')], cwd=ROOT)
t0 = time.time()
while time.time() - t0 < 30:
    if u.FindWindowW('MediaEyeBrowserClass', None):
        break
    time.sleep(0.2)
time.sleep(8)
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
u.ShowWindow(hwnd, 9)
time.sleep(0.8)
u.SetForegroundWindow(hwnd)
time.sleep(0.8)


def click(x, y, w=2.0):
    u.SetCursorPos(x, y)
    time.sleep(0.3)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.1)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(w)


def shot(path, crop=(0, 0, 2600, 1600)):
    r = wt.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(r))
    W, H = r.right - r.left, r.bottom - r.top
    hdc = u.GetWindowDC(hwnd)
    mdc = g32.CreateCompatibleDC(hdc)
    bmp = g32.CreateCompatibleBitmap(hdc, W, H)
    g32.SelectObject(mdc, bmp)
    u.PrintWindow(hwnd, mdc, 2)

    class BMI(ctypes.Structure):
        _fields_ = [('biSize', wt.DWORD), ('biWidth', wt.LONG), ('biHeight', wt.LONG),
                    ('biPlanes', wt.WORD), ('biBitCount', wt.WORD), ('biCompression', wt.DWORD),
                    ('biSizeImage', wt.DWORD), ('biXPelsPerMeter', wt.LONG), ('biYPelsPerMeter', wt.LONG),
                    ('biClrUsed', wt.DWORD), ('biClrImportant', wt.DWORD)]

    bi = BMI()
    bi.biSize = ctypes.sizeof(BMI)
    bi.biWidth, bi.biHeight = W, -H
    bi.biPlanes, bi.biBitCount = 1, 32
    buf = ctypes.create_string_buffer(W * H * 4)
    g32.GetDIBits(mdc, bmp, 0, H, buf, ctypes.byref(bi), 0)
    img = Image.frombuffer('RGBA', (W, H), buf, 'raw', 'BGRA', 0, 1)
    bg = Image.new('RGB', (W, H), (255, 255, 255))
    bg.paste(img, (0, 0), img)
    part = bg.crop(crop)
    part.resize((part.width // 2, part.height // 2), Image.LANCZOS).save(path)
    print('shot ->', path)


click(150, 696, 2.5)        # 左侧导航「实时信息」
shot(os.path.join(ROOT, '_dev', 'modal_step1_list.png'))
click(2130, 822, 2.5)        # 第一行操作列「全文」
shot(os.path.join(ROOT, '_dev', 'modal_step2_open.png'))
# 在弹层里滚动
u.SetCursorPos(1280, 800)
time.sleep(0.3)
for _ in range(6):
    u.mouse_event(0x0800, 0, 0, -300, 0)
    time.sleep(0.35)
time.sleep(1.0)
shot(os.path.join(ROOT, '_dev', 'modal_step3_scrolled.png'))
