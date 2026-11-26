# -*- coding: utf-8 -*-
"""p148: 验证「有直达链接的记录」标题与打开页面的内容是否一致
做法：取 4 条 douyin /video/ 记录，逐条打开，读页面里的视频描述，
      与库里的标题做「字符覆盖率」比对（>=0.5 视为同一条内容）。
"""
import ctypes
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

READ_JS = r"""(() => {
  function pick() {
    const sels = ['[data-e2e="video-desc"]', '[data-e2e="detail-video-desc"]', 'h1', '[data-e2e="desc"]'];
    for (const s of sels) { const e = document.querySelector(s); if (e && (e.innerText||'').trim().length > 3) return e.innerText.trim(); }
    const m = document.querySelector('meta[name="description"]');
    return (m && m.content) || '';
  }
  return JSON.stringify({t: document.title || '', d: (pick()||'').slice(0, 200), u: location.href});
})()"""

subprocess.run(['powershell', '-NoProfile', '-Command',
                'Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force'],
               capture_output=True)
time.sleep(2.5)
env = dict(os.environ, MEB_TEST_PANEL_CMD='1')
subprocess.Popen([os.path.join(ROOT, 'MediaEyeBrowser.exe')], cwd=ROOT, env=env)
t0 = time.time()
hwnd = 0
while time.time() - t0 < 30:
    hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
    if hwnd:
        break
    time.sleep(0.2)
time.sleep(7)
print('window', hwnd)

db = sqlite3.connect(DB)
db.text_factory = lambda b: b.decode('utf-8', 'replace')
rows = db.execute("SELECT id,title,url FROM posts WHERE platform='douyin' AND url GLOB '*douyin.com/video/*' "
                  "ORDER BY id DESC LIMIT 4").fetchall()
db.close()
print('抽样记录:', [(r[0], (r[1] or '')[:24]) for r in rows])


def post(cmd, params, wait=1.0):
    json.dump({'cmd': cmd, 'params': params}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(wait)


def read_page():
    open(LOG, 'w', encoding='utf-8').close()
    post('eval_active', {'js': READ_JS})
    time.sleep(2.5)
    for line in open(LOG, encoding='utf-8', errors='replace'):
        if line.startswith('eval:'):
            raw = line[5:].strip()
            if raw.startswith('"'):
                raw = json.loads(raw)
            try:
                return json.loads(raw)
            except Exception:
                return {'raw': raw[:200]}
    return {}


def cover(a, b):
    """a 的字符有多少比例出现在 b 中"""
    a = ''.join(ch for ch in (a or '') if ch.strip())
    b = ''.join(ch for ch in (b or '') if ch.strip())
    if not a:
        return 0.0
    hit = sum(1 for ch in set(a) if ch in b)
    return hit / len(set(a))


for idx, (pid, title, url) in enumerate(rows, 1):
    post('open_url', {'url': url, 'platform': 'douyin'}, 1.5)
    time.sleep(7.5)
    page = read_page()
    c1 = cover((title or '')[:40], page.get('d', ''))
    c2 = cover((title or '')[:40], page.get('t', ''))
    print('--- %d) 记录 id=%s' % (idx, pid))
    print('    库内标题: %s' % (title or '')[:56])
    print('    页面地址: %s' % (page.get('u', '') or '')[:72])
    print('    页面标题: %s' % (page.get('t', '') or '')[:56])
    print('    页面描述: %s' % (page.get('d', '') or '')[:56])
    print('    标题字符覆盖：描述 %.0f%% / 页面标题 %.0f%% → %s'
          % (c1 * 100, c2 * 100, 'MATCH' if max(c1, c2) >= 0.5 else 'MISMATCH'))
