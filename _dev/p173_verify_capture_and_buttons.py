# -*- coding: utf-8 -*-
"""p173: 验收 ① 自动刷屏期间能采到视频+评论 ② 右栏标题行按钮宽度贴合文字"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import sqlite3
import subprocess
import time

from PIL import Image

u = ctypes.windll.user32
g32 = ctypes.windll.gdi32
u.SetProcessDPIAware()
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
DB = os.path.join(ROOT, 'mediaeye.db')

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
time.sleep(0.5)
u.SetForegroundWindow(hwnd)
time.sleep(0.8)


def post(cmd, p, w=1.2):
    json.dump({'cmd': cmd, 'params': p}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(w)


def dbq(sql, args=()):
    c = sqlite3.connect(DB)
    c.text_factory = lambda b: b.decode('utf-8', 'replace')
    r = c.execute(sql, args).fetchall()
    c.close()
    return r


def rect(cid):
    h = u.GetDlgItem(hwnd, cid)
    if not h:
        return None
    rc = wt.RECT()
    u.GetWindowRect(h, ctypes.byref(rc))
    t = ctypes.create_unicode_buffer(32)
    u.GetWindowTextW(h, t, 32)
    return (t.value, rc.right - rc.left, rc.bottom - rc.top)


# ---------- ② 按钮尺寸 ----------
u.SendMessageW(hwnd, 0x0111, 5090, 0)     # 展开右栏
time.sleep(1.5)
print('② 右栏标题行控件（文字 / 宽 / 高）:')
for cid, name in ((5092, '启用'), (6093, 'AI过滤'), (6096, '开始/停止刷屏')):
    r = rect(cid)
    print('   %-10s %s' % (name, r))

# ---------- ① 自动刷屏 + 采集 ----------
post('open_url', {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'}, 2.0)
time.sleep(12)
cut = dbq('SELECT COALESCE(MAX(id),0) FROM posts')[0][0]
n0 = dbq('SELECT COUNT(*) FROM posts')[0][0]
print('① 起始记录数:', n0)
post('as_set', {'interval': 3, 'jitter': 0.25, 'step': 800, 'dur': 0}, 1.0)
post('as_start', {}, 1.5)
time.sleep(36)
rows = dbq("SELECT id,substr(coalesce(title,''),1,26),coalesce(url,''),length(coalesce(content,'')) "
           "FROM posts WHERE id>? ORDER BY id", (cut,))
print('   36 秒后新增: %d 条' % len(rows))
for r in rows[:6]:
    print('      id=%s %-28s %s 正文%s字' % (r[0], r[1], (r[2] or '(空)')[-20:], r[3]))
vid = sum(1 for r in rows if 'douyin.com/video/' in (r[2] or ''))
withc = sum(1 for r in rows if (r[3] or 0) > 60)
print('   带直达链接 %d / 带正文(>60字) %d / 共 %d' % (vid, withc, len(rows)))
post('as_stop', {}, 1.2)

# 截图（右栏标题行）
def shot(p):
    r = wt.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r)); W, H = r.right - r.left, r.bottom - r.top
    hdc = u.GetWindowDC(hwnd); mdc = g32.CreateCompatibleDC(hdc); bmp = g32.CreateCompatibleBitmap(hdc, W, H)
    g32.SelectObject(mdc, bmp); u.PrintWindow(hwnd, mdc, 2)
    class BMI(ctypes.Structure):
        _fields_ = [('biSize', wt.DWORD), ('biWidth', wt.LONG), ('biHeight', wt.LONG), ('biPlanes', wt.WORD),
                    ('biBitCount', wt.WORD), ('biCompression', wt.DWORD), ('biSizeImage', wt.DWORD),
                    ('biXPelsPerMeter', wt.LONG), ('biYPelsPerMeter', wt.LONG), ('biClrUsed', wt.DWORD),
                    ('biClrImportant', wt.DWORD)]
    bi = BMI(); bi.biSize = ctypes.sizeof(BMI); bi.biWidth, bi.biHeight = W, -H; bi.biPlanes, bi.biBitCount = 1, 32
    buf = ctypes.create_string_buffer(W * H * 4); g32.GetDIBits(mdc, bmp, 0, H, buf, ctypes.byref(bi), 0)
    img = Image.frombuffer('RGBA', (W, H), buf, 'raw', 'BGRA', 0, 1)
    bg = Image.new('RGB', (W, H), (255, 255, 255)); bg.paste(img, (0, 0), img)
    bg.crop((max(0, W - 900), 150, W, 700)).save(p)
    print('shot ->', p)


shot(os.path.join(ROOT, '_dev', 'rail_buttons.png'))
ok = len(rows) > 0 and vid > 0
print('RESULT:', 'PASS 自动刷屏期间正常采集' if ok else 'FAIL 刷屏期间没采到内容')
