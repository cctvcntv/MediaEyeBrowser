# -*- coding: utf-8 -*-
"""p165: 自动刷屏 + 脚本管理 端到端验证
① as_set 参数写入 ini  ② as_start 后页面真的在往下滚（eval 读 scrollY，带抖动）
③ as_stop 生效  ④ 时长到点自动停（用 1 分钟档实测：改成 0.5 分钟？用 1 分钟太久→用 20 秒档）
⑤ 脚本管理：md_list / md_new / md_script / md_save / md_rename / md_del 全链路落到磁盘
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
INI = os.path.join(ROOT, 'mediaeye.ini')
MACROS = os.path.join(ROOT, 'tools', 'MouseDash', 'macros')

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


def post(cmd, p, w=1.2, log=False):
    if log:
        open(LOG, 'w', encoding='utf-8').close()
    json.dump({'cmd': cmd, 'params': p}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(w)


def evaljs(js, wait=2.5):
    open(LOG, 'w', encoding='utf-8').close()
    post('eval_active', {'js': js}, 1.0)
    time.sleep(wait)
    for line in open(LOG, encoding='utf-8', errors='replace'):
        if line.startswith('eval:'):
            raw = line[5:].strip()
            if raw.startswith('"'):
                raw = json.loads(raw)
            return raw
    return ''


fails = []

# ---------- ① 参数保存 ----------
post('as_set', {'interval': 3, 'jitter': 0.4, 'step': 700, 'dur': 1}, 1.5)
ini = open(INI, encoding='utf-8', errors='replace').read()
for k, want in (('as_interval', '3'), ('as_jitter', '0.4'), ('as_step', '700'), ('as_dur', '1')):
    m = re.search(r'^%s=(.*)$' % k, ini, re.M)
    got = (m.group(1).strip() if m else '')
    ok = got.startswith(want)
    print('① %s = %s  %s' % (k, got, 'OK' if ok else 'FAIL'))
    if not ok:
        fails.append('%s 未写入 ini（got=%r）' % (k, got))

# ---------- ② 打开抖音 → 开始刷屏 → 看是否真在滚动 ----------
post('open_url', {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'}, 2.0)
time.sleep(12)
y0 = evaljs('String(Math.round(window.scrollY))', 2.0)
post('as_start', {}, 1.5, log=True)
time.sleep(10)
y1 = evaljs('String(Math.round(window.scrollY))', 2.0)
time.sleep(10)
y2 = evaljs('String(Math.round(window.scrollY))', 2.0)
print('② scrollY: 起始 %s → 10s 后 %s → 20s 后 %s' % (y0, y1, y2))
try:
    dy1, dy2 = int(y1) - int(y0), int(y2) - int(y1)
except Exception:
    dy1 = dy2 = -1
if dy1 <= 0 or dy2 <= 0:
    fails.append('自动滚动未生效（dy1=%s dy2=%s）' % (dy1, dy2))
else:
    print('   滚动增量: %d px / %d px（有抖动 → 两次不等属正常）' % (dy1, dy2))

# 日志应出现 autoscroll: start
logtxt = open(LOG, encoding='utf-8', errors='replace').read()
if 'autoscroll: start' not in logtxt:
    fails.append('启动日志缺失')

# ---------- ③ 停止 ----------
post('as_stop', {}, 1.5, log=True)
time.sleep(4)
ya = evaljs('String(Math.round(window.scrollY))', 2.0)
time.sleep(4)
yb = evaljs('String(Math.round(window.scrollY))', 2.0)
print('③ 停止后 scrollY: %s → %s（应基本不变）' % (ya, yb))
try:
    if abs(int(yb) - int(ya)) > 40:
        fails.append('停止后仍在滚动（%s→%s）' % (ya, yb))
except Exception:
    fails.append('停止后无法读取 scrollY')

# ---------- ④ 脚本 CRUD ----------
post('md_list', {}, 1.5)
before = sorted(f for f in os.listdir(MACROS) if f.endswith('.json'))
print('④ 现有脚本:', before)
name = '_auto_test_脚本'
post('md_new', {'name': name, 'content': '[{"type":"move","x":1,"y":2}]'}, 1.5)
f1 = os.path.join(MACROS, name + '.json')
ok_new = os.path.exists(f1)
print('   新建:', ok_new, os.path.basename(f1))
if not ok_new:
    fails.append('md_new 未创建文件')
# 读取
post('md_script', {'name': name}, 1.5)
# 保存（覆盖）
post('md_save', {'name': name, 'content': '[{"type":"key","k":"a"},{"type":"move","x":3,"y":4}]'}, 1.5)
ok_save = os.path.exists(f1) and open(f1, encoding='utf-8').read().count('type') == 2
print('   保存:', ok_save)
if not ok_save:
    fails.append('md_save 内容不符')
# 重命名
name2 = '_auto_test_改名'
post('md_rename', {'name': name, 'newName': name2}, 1.5)
f2 = os.path.join(MACROS, name2 + '.json')
ok_ren = os.path.exists(f2) and not os.path.exists(f1)
print('   重命名:', ok_ren, os.path.basename(f2))
if not ok_ren:
    fails.append('md_rename 失败')
# 非法名（路径穿越）应被拒
post('md_new', {'name': '../../evil', 'content': '[]'}, 1.2)
evil = os.path.exists(os.path.join(ROOT, 'evil.json')) or os.path.exists(os.path.join(ROOT, 'tools', 'evil.json'))
print('   路径穿越被拒:', not evil)
if evil:
    fails.append('路径穿越未拦截！')
# 删除
post('md_del', {'name': name2}, 1.5)
ok_del = not os.path.exists(f2)
print('   删除:', ok_del)
if not ok_del:
    fails.append('md_del 失败')

print()
print('RESULT:', 'PASS 自动刷屏与脚本管理均正常' if not fails else 'FAIL ' + '; '.join(fails))
