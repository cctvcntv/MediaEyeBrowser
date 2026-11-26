# -*- coding: utf-8 -*-
"""p139: 三处修复的端到端验证
阶段1：信息流「启用」关闭 → 刷抖音不得新增任何记录
阶段2：打开「启用」→ 刷 8 屏 → 记录数应≈看过的视频数（不是 3 条）
阶段3：点「工作台」标签 → 面板必须能打开（网页层被隐藏，不再是抖音盖住）
"""
import ctypes
import ctypes.wintypes as wt
import io
import json
import os
import sqlite3
import subprocess
import time

u = ctypes.windll.user32
u.SetProcessDPIAware()
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
DB = os.path.join(ROOT, 'mediaeye.db')
INI = os.path.join(ROOT, 'mediaeye.ini')


def set_stream(on):
    s = io.open(INI, 'r', encoding='utf-8', newline='').read()
    s = s.replace('stream_enabled=1', 'stream_enabled=%d' % (1 if on else 0))
    s = s.replace('stream_enabled=0', 'stream_enabled=%d' % (1 if on else 0))
    io.open(INI, 'w', encoding='utf-8', newline='').write(s)
    print('  ini stream_enabled=%d' % (1 if on else 0))


def kill():
    subprocess.run(['powershell', '-NoProfile', '-Command',
                    'Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force'],
                   capture_output=True)
    time.sleep(2.5)


def launch():
    env = dict(os.environ, MEB_TEST_PANEL_CMD='1')
    subprocess.Popen([os.path.join(ROOT, 'MediaEyeBrowser.exe')], cwd=ROOT, env=env)
    t0 = time.time()
    hwnd = 0
    while time.time() - t0 < 30:
        hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
        if hwnd:
            break
        time.sleep(0.2)
    time.sleep(7)      # 等账号巡检隐形标签建完（正是它盖住了工作台）
    return hwnd


def cutoff():
    db = sqlite3.connect(DB)
    v = db.execute('SELECT COALESCE(MAX(id),0) FROM posts').fetchone()[0]
    db.close()
    return v


def open_url(hwnd, url, plat='douyin'):
    json.dump({'cmd': 'open_url', 'params': {'url': url, 'platform': plat}},
              open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(1.0)


def scroll(hwnd, times=8, gap=1.5):
    rc = wt.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(rc))
    cx, cy = (rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2
    u.SetCursorPos(cx, cy)
    time.sleep(0.4)
    for _ in range(times):
        u.mouse_event(0x0800, 0, 0, -420, 0)
        time.sleep(gap)


def new_posts(after):
    db = sqlite3.connect(DB)
    db.text_factory = lambda b: b.decode('utf-8', 'replace')
    rows = db.execute('SELECT id,platform,substr(coalesce(title,""),1,40),url FROM posts WHERE id>? ORDER BY id',
                      (after,)).fetchall()
    db.close()
    return rows


def browser_view_visible(hwnd):
    out = []

    def cb(c, l):
        cls = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(c, cls, 64)
        if 'Chrome_WidgetWin_1' in cls.value:
            rr = wt.RECT()
            u.GetWindowRect(c, ctypes.byref(rr))
            out.append((bool(u.IsWindowVisible(c)), (rr.left, rr.top, rr.right - rr.left, rr.bottom - rr.top)))
        return True

    u.EnumChildWindows(hwnd, ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
    return out


fails = []

# ---------------- 阶段1：启用关闭 → 不得采集 ----------------
print('=== 阶段1：信息流「启用」关闭')
kill()
set_stream(False)
hwnd = launch()
c1 = cutoff()
open_url(hwnd, 'https://www.douyin.com/?recommend=1')
scroll(hwnd, 6, 1.4)
time.sleep(4)
r1 = new_posts(c1)
print('  关闭状态下新增记录：%d 条' % len(r1))
for x in r1[:3]:
    print('    ', x)
if len(r1) > 0:
    fails.append('阶段1 启用关闭仍采集了 %d 条' % len(r1))

# ---------------- 阶段3：工作台能否打开 ----------------
print('=== 阶段3：点「工作台」标签')
before = browser_view_visible(hwnd)
u.SetCursorPos(60, 40)
time.sleep(0.3)
u.mouse_event(0x0002, 0, 0, 0, 0)
time.sleep(0.1)
u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(2.5)
after = browser_view_visible(hwnd)
print('  点击前网页层：', before)
print('  点击后网页层：', after)
hidden_ok = all((not vis) for vis, _ in after) if after else False
if not hidden_ok:
    fails.append('阶段3 点工作台后网页层仍可见（面板被盖住）：%s' % (after,))

# ---------------- 阶段2：启用打开 → 逐屏采集 ----------------
print('=== 阶段2：信息流「启用」打开，刷 8 屏')
kill()
set_stream(True)
hwnd = launch()
c2 = cutoff()
open_url(hwnd, 'https://www.douyin.com/?recommend=1')
scroll(hwnd, 8, 1.8)
time.sleep(6)
r2 = new_posts(c2)
urls = [x[3] for x in r2 if x[3]]
uniq = len(set(urls))
print('  新增记录：%d 条，去重 URL：%d 个' % (len(r2), uniq))
for x in r2[:10]:
    print('    id=%s plat=%s %s | %s' % (x[0], x[1], x[2][:34], (x[3] or '')[-22:]))
if len(r2) < 5:
    fails.append('阶段2 只入库 %d 条（刷了 8 屏，期望 >=5）' % len(r2))

print()
if fails:
    print('RESULT: FAIL')
    for f in fails:
        print('   -', f)
else:
    print('RESULT: PASS 三处修复均生效')
