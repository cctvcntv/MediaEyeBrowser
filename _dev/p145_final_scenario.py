# -*- coding: utf-8 -*-
"""p145: 最终版实测用户场景
工作台 → 实时信息 → 点列表链接（应新开标签、面板不被顶掉）→ 点工作台标签（应回到面板实时信息页）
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
OUT = os.path.join(ROOT, '_dev', 'final_back_to_workbench.png')


def shot(path):
    hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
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
    bg.crop((0, 0, 2400, 1500)).resize((1200, 750), Image.LANCZOS).save(path)
    print('shot ->', path)


def post(cmd, params=None):
    hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
    json.dump({'cmd': cmd, 'params': params or {}}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(1.0)


def click(x, y, wait=2.0):
    u.SetCursorPos(x, y)
    time.sleep(0.35)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.1)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(wait)


def tabs():
    hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
    out = []

    def cb(c, l):
        cid = u.GetDlgCtrlID(c)
        if 3000 <= cid < 4000:
            t = ctypes.create_unicode_buffer(90)
            u.GetWindowTextW(c, t, 90)
            out.append(t.value.strip())
        return True

    u.EnumChildWindows(hwnd, ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
    return out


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
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
u.ShowWindow(hwnd, 9)
u.SetForegroundWindow(hwnd)
time.sleep(0.8)

post('open_url', {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'})
rc = wt.RECT()
u.GetWindowRect(hwnd, ctypes.byref(rc))
u.SetCursorPos((rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2)
time.sleep(0.5)
for _ in range(3):
    u.mouse_event(0x0800, 0, 0, -420, 0)
    time.sleep(1.8)
time.sleep(4)

post('panel_nav')       # 回工作台
time.sleep(2.0)
click(150, 696)         # 左侧导航「实时信息」
time.sleep(2.5)
print('切到实时信息后的标签:', tabs())
click(860, 822, 4.0)    # 点第一条标题链接
print('点链接后的标签:', tabs())
click(60, 40, 3.0)      # 点「工作台」标签
print('回工作台后的标签:', tabs())
shot(OUT)
