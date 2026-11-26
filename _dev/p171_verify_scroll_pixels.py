# -*- coding: utf-8 -*-
"""p171: 用「截图像素差」客观验证自动刷屏真的滚了
① 从工作台（面板）里开始刷屏 → 应自动回浏览模式
② 开始前/后各截一张图，内容区像素差 > 阈值 = 画面真的变了（滚动）
③ 日志看 CDP 滚轮 hr / pos / stuck
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import subprocess
import time

from PIL import Image, ImageChops

u = ctypes.windll.user32
g32 = ctypes.windll.gdi32
u.SetProcessDPIAware()
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
LOG = os.path.join(ROOT, 'mobile_debug.log')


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
    bg.save(path)
    return path


def diff_ratio(a, b, box):
    ia, ib = Image.open(a).convert('L').crop(box), Image.open(b).convert('L').crop(box)
    d = ImageChops.difference(ia, ib)
    hist = d.histogram()
    changed = sum(hist[16:])          # 灰度差 >16 的像素数
    total = ia.width * ia.height
    return changed / max(1, total)


subprocess.run(['powershell', '-NoProfile', '-Command',
                'Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force'],
               capture_output=True)
time.sleep(3)
env = dict(os.environ, MEB_TEST_PANEL_CMD='1')
subprocess.Popen([os.path.join(ROOT, 'MediaEyeBrowser.exe')], cwd=ROOT, env=env)
t0 = time.time()
hwnd = 0
while time.time() - t0 < 30:
    hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
    if hwnd:
        break
    time.sleep(0.2)
time.sleep(8)
u.ShowWindow(hwnd, 9)
time.sleep(0.6)
u.SetForegroundWindow(hwnd)
time.sleep(0.8)


def post(cmd, p, w=1.2):
    json.dump({'cmd': cmd, 'params': p}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(w)


post('open_url', {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'}, 2.0)
time.sleep(14)
post('panel_nav', {}, 2.0)          # 进工作台（模拟用户在面板里点开始刷屏）
time.sleep(2)
shot(os.path.join(ROOT, '_dev', 'as_before.png'))
post('as_set', {'interval': 2, 'jitter': 0.2, 'step': 800, 'dur': 5}, 1.0)
open(LOG, 'w', encoding='utf-8').close()
post('as_start', {}, 1.5)
time.sleep(3)          # 先等它从面板切回浏览模式，再取基准图（避免把“切模式”算成滚动）
shot(os.path.join(ROOT, '_dev', 'as_before2.png'))
time.sleep(12)
shot(os.path.join(ROOT, '_dev', 'as_after.png'))

W, H = Image.open(os.path.join(ROOT, '_dev', 'as_before.png')).size
box = (int(W * 0.1), int(H * 0.15), int(W * 0.85), int(H * 0.9))
ratio = diff_ratio(os.path.join(ROOT, '_dev', 'as_before2.png'), os.path.join(ROOT, '_dev', 'as_after.png'), box)
print('内容区像素变化比例: %.1f%%（>5%% 视为画面真的滚动了）' % (ratio * 100))

txt = open(LOG, encoding='utf-8', errors='replace').read()
for key in ('autoscroll: start', 'autoscroll: wheel', 'autoscroll: pos=', 'js-fallback'):
    lines = [l for l in txt.splitlines() if key in l]
    print('%-22s %s' % (key, lines[:2]))
post('as_stop', {}, 1.2)
print('RESULT:', 'PASS 画面确实在滚动' if ratio > 0.05 else 'FAIL 画面几乎没变化')
