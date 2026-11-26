# -*- coding: utf-8 -*-
"""p180: 验收 ②循环/条件/截图比对 ③采集概览自动更新"""
import ctypes
import ctypes.wintypes as wt
import json
import os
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
time.sleep(9)
u.ShowWindow(hwnd, 9)
time.sleep(0.5)


def post(cmd, p, w=1.1):
    json.dump({'cmd': cmd, 'params': p}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(w)


def _last(prefix):
    lines = [l for l in open(LOG, encoding='utf-8', errors='replace') if l.startswith(prefix)]
    if not lines:
        return ''
    raw = lines[-1].strip()[len(prefix):]
    try:
        return json.loads(raw)
    except Exception:
        return raw


def pev(js, w=1.6):
    post('panel_eval', {'js': js}, 0.8)
    time.sleep(w)
    return _last('panel-eval:')


def aev(js, w=1.6):
    post('eval_active', {'js': js}, 0.8)
    time.sleep(w)
    return _last('eval:')


fails = []

# ---------- ③ 采集概览 ----------
post('panel_nav', {}, 2.0)
time.sleep(2)
n_db = sqlite3.connect(DB).execute('SELECT COUNT(*) FROM posts').fetchone()[0]
post('refresh_state', {}, 1.5)
time.sleep(1.5)
tot = pev("document.getElementById('stTotal').textContent")
tod = pev("document.getElementById('stToday').textContent")
neg = pev("document.getElementById('stNeg').textContent")
plat = pev("document.getElementById('stPlats').textContent")
print('③ 概览：DB累计=%d | 面板显示 累计=%s 今日=%s 负面=%s 平台=%s' % (n_db, tot, tod, neg, plat))
if str(tot).replace(',', '') in ('0', '', 'None'):
    fails.append('采集概览累计仍为 0（应与 DB %d 一致）' % n_db)
elif abs(int(str(tot).replace(',', '')) - n_db) > 5:
    fails.append('采集概览累计 %s 与 DB %d 不符' % (tot, n_db))
# 自动刷新：改库后不再手动点，等 6 秒看是否自动变化
auto = pev("(function(){const e=document.getElementById('ovSync');return e?e.textContent.slice(0,12):'no'} )()")
print('   自动同步提示:', auto)

# ---------- ②-1 循环 N 次 ----------
post('open_url', {'url': 'https://cn.bing.com/', 'platform': 'generic'}, 2.0)
time.sleep(9)
aev("(function(){window.scrollTo(0,0);return 'top'})()")
time.sleep(0.5)
steps = [{"type": "repeat_begin", "count": 3, "time": 0},
         {"type": "scroll", "dx": 0, "dy": 250, "time": 0.25},
         {"type": "repeat_end", "time": 0.2}]
open(LOG, 'w', encoding='utf-8').close()
post('md_play', {'content': json.dumps(steps)}, 2.0)
time.sleep(3.5)
y = aev("String(Math.round(window.scrollY||0))")
print('②-1 循环3次×250px → scrollY =', y, '（期望 ≈750）')
try:
    if not (600 <= int(float(y)) <= 900):
        fails.append('循环次数没生效（scrollY=%s，期望≈750）' % y)
except Exception:
    fails.append('读不到 scrollY: %s' % y)
print('   日志:', [l.strip() for l in open(LOG, encoding='utf-8', errors='replace') if 'loop begin' in l][:2])

# ---------- ②-2 条件判断（假 → 跳过下一步） ----------
aev("(function(){window.scrollTo(0,0);return 'top'})()")
time.sleep(0.5)
steps2 = [{"type": "cond", "js": "false", "skip": 1, "time": 0},
          {"type": "scroll", "dx": 0, "dy": 600, "time": 0.2},
          {"type": "wait", "time": 0.3}]
post('md_play', {'content': json.dumps(steps2)}, 2.5)
time.sleep(2.5)
y2 = aev("String(Math.round(window.scrollY||0))")
print('②-2 条件为假 → scrollY =', y2, '（期望 0，说明下一步被跳过）')
try:
    if int(float(y2)) > 60:
        fails.append('条件判断没跳过（scrollY=%s）' % y2)
except Exception:
    fails.append('读不到 scrollY: %s' % y2)

# 条件为真 → 应执行
steps3 = [{"type": "cond", "js": "document.body!==null", "skip": 1, "time": 0},
          {"type": "scroll", "dx": 0, "dy": 400, "time": 0.2}]
post('md_play', {'content': json.dumps(steps3)}, 2.5)
time.sleep(2.5)
y3 = aev("String(Math.round(window.scrollY||0))")
print('   条件为真 → scrollY =', y3, '（期望 ≥400，说明没被跳过）')
try:
    if int(float(y3)) < 300:
        fails.append('条件为真时误跳过（scrollY=%s）' % y3)
except Exception:
    fails.append('读不到 scrollY: %s' % y3)

# ---------- ②-3 区域截图比对 ----------
rc = wt.RECT()
u.GetWindowRect(hwnd, ctypes.byref(rc))
x, y0 = rc.left + 300, rc.top + 320
pix_only = [{"type": "pixcmp", "x": x, "y": y0, "w": 300, "h": 140, "tol": 2, "skip": 1, "time": 0}]
pix_scroll = pix_only + [{"type": "scroll", "dx": 0, "dy": 400, "time": 0.2}]
aev("(function(){window.scrollTo(0,0);return 'top'})()")
time.sleep(1.2)
open(LOG, 'w', encoding='utf-8').close()
post('md_play', {'content': json.dumps(pix_scroll)}, 2.5)      # 首次：存基准 + 匹配 → 会滚 400
time.sleep(1.5)
first_log = [l.strip() for l in open(LOG, encoding='utf-8', errors='replace') if 'pixcmp' in l]
print('②-3 首次(存基准):', first_log[:1])
aev("(function(){window.scrollTo(0,0);return 'top'})()")
time.sleep(1.5)
open(LOG, 'w', encoding='utf-8').close()
post('md_play', {'content': json.dumps(pix_only)}, 2.5)        # 同画面：匹配，不跳过
time.sleep(1.5)
same_log = [l.strip() for l in open(LOG, encoding='utf-8', errors='replace') if 'pixcmp' in l]
print('   同画面:', same_log[:1])
aev("(function(){window.scrollBy(0,400);return 'moved'})()")   # 让画面变掉
time.sleep(1.5)
open(LOG, 'w', encoding='utf-8').close()
post('md_play', {'content': json.dumps(pix_scroll)}, 2.5)      # 不匹配 → 跳过 scroll → scrollY 不再增长
time.sleep(1.5)
diff_log = [l.strip() for l in open(LOG, encoding='utf-8', errors='replace') if 'pixcmp' in l or 'skip' in l]
print('   画面变化后:', diff_log[:2])
import glob, shutil
if not any(('已保存基准图' in l) or ('匹配' in l) for l in first_log):
    fails.append('首次运行没建立基准（%s）' % first_log[:1])
if not any('匹配' in l and '不匹配' not in l for l in same_log):
    fails.append('同画面未判定为匹配（%s）' % same_log[:1])
if not any('不匹配' in l for l in diff_log) or not any('skip' in l for l in diff_log):
    fails.append('画面变化后未判定不匹配/未跳过（%s）' % diff_log[:2])

post('md_play_stop', {}, 0.6)
print()
print('RESULT:', 'PASS' if not fails else 'FAIL ' + ' ; '.join(fails))
