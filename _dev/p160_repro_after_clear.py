# -*- coding: utf-8 -*-
"""p160: 复现「清空列表后采集不到抖音视频/评论」
流程：打开推荐流 → 滚动采集 → 发送 post_clear（面板一键清空同一命令）→ 再滚动
观测：DB 新增条数 + 右栏实时信息 ListView 行数 + 面板 post_page 总数
"""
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
DB = os.path.join(ROOT, 'mediaeye.db')
LVM_GETITEMCOUNT = 0x1000 + 4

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


def post(cmd, p, w=1.2):
    json.dump({'cmd': cmd, 'params': p}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(w)


def dbcount():
    c = sqlite3.connect(DB)
    v = c.execute('SELECT COUNT(*) FROM posts').fetchone()[0]
    c.close()
    return v


def rail_rows():
    """右栏实时信息 ListView（控件 id 6101）行数"""
    found = {}

    def cb(h, l):
        cid = u.GetDlgCtrlID(h)
        if cid in (6101, 6102):
            found[cid] = h
        return True

    u.EnumChildWindows(hwnd, ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
    return {k: u.SendMessageW(v, LVM_GETITEMCOUNT, 0, 0) for k, v in found.items()}


def scroll(n=4):
    rc = wt.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(rc))
    u.SetCursorPos((rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2)
    time.sleep(0.5)
    for _ in range(n):
        u.mouse_event(0x0800, 0, 0, -420, 0)
        time.sleep(1.8)


# 右栏展开（信息流开关）
u.SendMessageW(hwnd, 0x0111, 5090, 0)
time.sleep(1.5)

post('open_url', {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'}, 2.0)
time.sleep(12)
scroll(3)
time.sleep(6)
print('阶段1（清空前）：DB=%d 右栏=%s' % (dbcount(), rail_rows()))

post('post_clear', {}, 2.0)
print('清空后：DB=%d 右栏=%s' % (dbcount(), rail_rows()))

scroll(3)
time.sleep(7)
after_db = dbcount()
print('阶段2（清空后再刷）：DB=%d 右栏=%s' % (after_db, rail_rows()))

c = sqlite3.connect(DB)
c.text_factory = lambda b: b.decode('utf-8', 'replace')
rows = c.execute("SELECT id,substr(coalesce(title,''),1,26),coalesce(url,'') FROM posts ORDER BY id DESC LIMIT 5").fetchall()
c.close()
for r in rows:
    print('   id=%s %-28s %s' % (r[0], r[1], (r[2] or '(空)')[:56]))
print('RESULT:', 'PASS 清空后仍能采集' if after_db > 0 else 'FAIL 清空后采集不到（DB 仍为 0）')
