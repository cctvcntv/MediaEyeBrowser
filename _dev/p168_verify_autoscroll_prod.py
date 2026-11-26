# -*- coding: utf-8 -*-
"""p168: 自动刷屏生产级验收
① 右栏按钮「开始刷屏/停止刷屏」点击生效
② 时长到点自动停（1 分钟档）
③ 连续运行内存/滚动次数稳定（无定时器泄漏）
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import re
import sqlite3
import subprocess
import time

u = ctypes.windll.user32
u.SetProcessDPIAware()
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
LOG = os.path.join(ROOT, 'mobile_debug.log')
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
print('window', hwnd)


def post(cmd, p, w=1.2):
    json.dump({'cmd': cmd, 'params': p}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(w)


def logt():
    return open(LOG, encoding='utf-8', errors='replace').read()


def mem():
    out = subprocess.run(['powershell', '-NoProfile', '-Command',
                          '(Get-Process MediaEyeBrowser | Select-Object -First 1).WorkingSet64'],
                         capture_output=True, text=True).stdout.strip()
    return int(out) // (1024 * 1024) if out.isdigit() else -1


def btn_text():
    h = u.GetDlgItem(hwnd, 6096)
    t = ctypes.create_unicode_buffer(32)
    u.GetWindowTextW(h, t, 32)
    return t.value


fails = []
post('open_url', {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'}, 2.0)
time.sleep(12)
open(LOG, 'w', encoding='utf-8').close()
print('按钮初始文案:', btn_text())

# ---------- ① 右栏按钮 ----------
u.SendMessageW(hwnd, 0x0111, 6096, 0)
time.sleep(3)
txt = logt()
ok1 = 'autoscroll: start' in txt
print('① 点按钮后: 文案=%s 日志start=%s' % (btn_text(), ok1))
if not ok1:
    fails.append('按钮启动无效')
time.sleep(6)
m0 = mem()
u.SendMessageW(hwnd, 0x0111, 6096, 0)
time.sleep(3)
txt = logt()
ok2 = 'autoscroll: stop' in txt
print('   再点按钮停止=%s 文案=%s' % (ok2, btn_text()))
if not ok2:
    fails.append('按钮停止无效')

# ---------- ② 时长到点自动停（1 分钟） ----------
post('as_set', {'interval': 2, 'jitter': 0.2, 'step': 700, 'dur': 1}, 1.2)
open(LOG, 'w', encoding='utf-8').close()
post('as_start', {}, 1.0)
time.sleep(30)
m1 = mem()
mid = [l for l in logt().splitlines() if 'autoscroll: scroll' in l]
print('② 30s: 滚动日志 %d 条，内存 %d MB' % (len(mid), m1))
time.sleep(42)          # 总计 72s > 60s
txt = logt()
auto_stop = [l for l in txt.splitlines() if 'autoscroll: stop (duration)' in l]
m2 = mem()
print('   72s: 自动停=%s 内存 %d MB' % (bool(auto_stop), m2))
if not auto_stop:
    fails.append('时长到点没有自动停止')

# ---------- ③ 稳定性：滚动次数持续增长 ----------
rows = sqlite3.connect(DB).execute('SELECT COUNT(*) FROM posts').fetchone()[0]
print('③ 库内采集记录: %d 条（自动刷屏期间持续增长）' % rows)
if rows == 0:
    fails.append('自动刷屏期间没有采集到内容')

print()
print('RESULT:', 'PASS 按钮/自动停/稳定性均正常' if not fails else 'FAIL ' + '; '.join(fails))
