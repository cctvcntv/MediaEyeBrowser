# -*- coding: utf-8 -*-
"""p130: 截图右栏（实时信息 + 预警 两个列表）做视觉确认"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import subprocess
import time

from PIL import Image

u32 = ctypes.windll.user32
g32 = ctypes.windll.gdi32
u32.SetProcessDPIAware()
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
OUT = os.path.join(ROOT, '_dev', 'shot_right_rail.png')

subprocess.run(['powershell', '-NoProfile', '-Command',
                'Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force'],
               capture_output=True)
time.sleep(2)
env = dict(os.environ, MEB_TEST_PANEL_CMD='1')
subprocess.Popen([os.path.join(ROOT, 'MediaEyeBrowser.exe')], cwd=ROOT, env=env)
t0 = time.time()
hwnd = 0
while time.time() - t0 < 25:
    hwnd = u32.FindWindowW('MediaEyeBrowserClass', None)
    if hwnd:
        break
    time.sleep(0.2)
time.sleep(6)
print('window', hwnd)

# 展开右栏
u32.SendMessageW(hwnd, 0x0111, 5090, 0)
time.sleep(1.0)
# 打开一个会持续产出信息流的页面（抖音推荐流），让两个列表都有内容对比
json.dump({'cmd': 'open_url', 'params': {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'}},
          open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
u32.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
time.sleep(22)

found = {}


def enum(h, _):
    cid = u32.GetDlgCtrlID(h)
    if cid in (6101, 6102):
        found[cid] = h
    return True


cb = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(enum)
u32.EnumChildWindows(hwnd, cb, 0)
print('列表:', sorted(found))

r = wt.RECT()
u32.GetWindowRect(hwnd, ctypes.byref(r))
W, H = r.right - r.left, r.bottom - r.top
hdc = u32.GetWindowDC(hwnd)
mdc = g32.CreateCompatibleDC(hdc)
bmp = g32.CreateCompatibleBitmap(hdc, W, H)
g32.SelectObject(mdc, bmp)
u32.PrintWindow(hwnd, mdc, 2)      # PW_RENDERFULLCONTENT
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
img = Image.frombuffer('RGBA', (W, H), buf, 'raw', 'BGRA', 0, 1).convert('RGB')

# 只裁右栏（最右侧 300 逻辑 px * 2.5 = 750 物理 px）
rail_w = 760
img.crop((W - rail_w, 0, W, H)).save(OUT)
print('saved', OUT, img.size)
g32.DeleteObject(bmp)
g32.DeleteDC(mdc)
u32.ReleaseDC(hwnd, hdc)
