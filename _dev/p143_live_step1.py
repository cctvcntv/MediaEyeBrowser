# -*- coding: utf-8 -*-
"""p143: 真实链路验证「工作台-实时信息-点链接 → 新标签打开 → 还能回到工作台」
步骤：打开抖音产出记录 → panel_nav 进控制台 → 点左侧「实时信息」→ 点第一条标题 →
      截图 → (下一步脚本)点工作台标签 → 再截图确认仍是面板
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import subprocess
import time

from PIL import Image

u = ctypes.windll.user32
g32 = ctypes.windll.gdi32
u.SetProcessDPIAware()
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')


def shot(path, crop=None):
    hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
    r = wt.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(r))
    W, H = r.right - r.left, r.bottom - r.top
    hdc = u.GetWindowDC(hwnd)
    mdc = g32.CreateCompatibleDC(hdc)
    bmp = g32.CreateCompatibleBitmap(hdc, W, H)
    old = g32.SelectObject(mdc, bmp)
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
    if crop:
        bg = bg.crop(crop)
    bg.resize((bg.width // 2, bg.height // 2), Image.LANCZOS).save(path)
    g32.SelectObject(mdc, old)
    g32.DeleteObject(bmp)
    g32.DeleteDC(mdc)
    u.ReleaseDC(hwnd, hdc)
    print('shot ->', path)


def post(cmd, params=None):
    hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
    json.dump({'cmd': cmd, 'params': params or {}}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(1.0)


subprocess.run(['powershell', '-NoProfile', '-Command',
                'Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force'],
               capture_output=True)
time.sleep(2.5)
env = dict(os.environ, MEB_TEST_PANEL_CMD='1')
subprocess.Popen([os.path.join(ROOT, 'MediaEyeBrowser.exe')], cwd=ROOT, env=env)
t0 = time.time()
while time.time() - t0 < 30:
    if u.FindWindowW('MediaEyeBrowserClass', None):
        break
    time.sleep(0.2)
time.sleep(7)

post('open_url', {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'})
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
rc = wt.RECT()
u.GetWindowRect(hwnd, ctypes.byref(rc))
u.SetCursorPos((rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2)
time.sleep(0.5)
for _ in range(4):
    u.mouse_event(0x0800, 0, 0, -420, 0)
    time.sleep(1.8)
time.sleep(5)

post('panel_nav')          # 进入控制台（工作台）
time.sleep(2.0)
shot(os.path.join(ROOT, '_dev', 'step1_workbench.png'), crop=(0, 0, 2400, 1500))
print('现在请用 vision 读 step1_workbench.png 找「实时信息」导航项坐标')
