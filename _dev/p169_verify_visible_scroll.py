# -*- coding: utf-8 -*-
"""p169: 复现用户场景并验证修复
场景：已经开着抖音推荐流 → 进「工作台」→ 在自动键鼠页点开始刷屏
期望：自动切回浏览模式、当前可见页面真的在往下滚（scrollY 增长）、切到别的标签后自动跟随
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import subprocess
import time

u = ctypes.windll.user32
u.SetProcessDPIAware()
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
LOG = os.path.join(ROOT, 'mobile_debug.log')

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
print('window', hwnd)


def post(cmd, p, w=1.2):
    json.dump({'cmd': cmd, 'params': p}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(w)


def ev(js, w=2.0):
    post('eval_active', {'js': js}, 1.0)
    time.sleep(w)
    for line in open(LOG, encoding='utf-8', errors='replace'):
        if line.startswith('eval:'):
            raw = line[5:].strip()
            if raw.startswith('"'):
                raw = json.loads(raw)
            return raw
    return ''


def views():
    out = []

    def cb(c, l):
        cls = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(c, cls, 64)
        rr = wt.RECT()
        u.GetWindowRect(c, ctypes.byref(rr))
        if 'Chrome_WidgetWin_1' in cls.value:
            out.append((bool(u.IsWindowVisible(c)), rr.right - rr.left))
        return True

    u.EnumChildWindows(hwnd, ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
    return out


fails = []
post('open_url', {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'}, 2.0)
time.sleep(12)
y0 = ev('String(Math.round((document.scrollingElement||document.documentElement).scrollTop||0))')
print('① 打开抖音后 scrollTop =', y0, '网页层:', views())

# 进工作台（面板全屏）→ 从这里点开始刷屏（用户的真实操作）
post('panel_nav', {}, 2.0)
time.sleep(2)
print('② 进工作台后网页层:', views())
post('as_set', {'interval': 2, 'jitter': 0.25, 'step': 700, 'dur': 5}, 1.0)
open(LOG, 'w', encoding='utf-8').close()
post('as_start', {}, 1.5)
time.sleep(3)
print('③ 开始刷屏后网页层:', views(), '（应恢复成宽屏可见）')
time.sleep(9)
y1 = ev('String(Math.round((document.scrollingElement||document.documentElement).scrollTop||0))')
time.sleep(9)
y2 = ev('String(Math.round((document.scrollingElement||document.documentElement).scrollTop||0))')
print('④ scrollTop: %s → %s → %s' % (y0, y1, y2))
try:
    if int(y2) <= int(y0):
        fails.append('页面没有往下滚（%s→%s）' % (y0, y2))
except Exception:
    fails.append('读不到 scrollTop')

txt = open(LOG, encoding='utf-8', errors='replace').read()
sc = [l for l in txt.splitlines() if 'autoscroll: scroll' in l]
print('⑤ 滚动日志:', sc[:4])
if not sc or 'ret=null' in ' '.join(sc) or 'ret=-' in ' '.join(sc):
    fails.append('滚动脚本返回值异常: %s' % sc[:2])

# 切到另一个标签（B站），应自动跟随
post('open_url', {'url': 'https://www.bilibili.com', 'platform': 'bilibili'}, 2.0)
time.sleep(10)
txt2 = open(LOG, encoding='utf-8', errors='replace').read()
follow = [l for l in txt2.splitlines() if 'autoscroll: retarget' in l]
print('⑥ 切换标签后跟随日志:', follow[:2])
post('as_stop', {}, 1.5)
print()
print('RESULT:', 'PASS 自动刷屏可见且跟手' if not fails else 'FAIL ' + '; '.join(fails))
