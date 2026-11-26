# -*- coding: utf-8 -*-
"""p152: 诊断「抖音推荐流视频没有直达链接」
检查页面卡片是否带 data-aweme-id、值是否纯数字、正则是否通过；再看新入库记录的 url 形态。
"""
import ctypes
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

PROBE = r"""(function(){
  var els=[].slice.call(document.querySelectorAll('[data-aweme-id]'));
  var vals=els.slice(0,10).map(function(e){return e.getAttribute('data-aweme-id');});
  var re=/^\d{6,}$/;
  var pass=vals.filter(function(v){return re.test(v||'');}).length;
  function cardUrlSample(){
    var out=[];
    for(var i=0;i<Math.min(els.length,5);i++){
      var e=els[i], r=e.getBoundingClientRect();
      var vis=(r.bottom>-200&&r.top<innerHeight+200);
      out.push({id:e.getAttribute('data-aweme-id'), w:Math.round(r.width), h:Math.round(r.height), vis:vis});
    }
    return out;
  }
  return JSON.stringify({n:els.length, vals:vals, reOk:pass, sample:cardUrlSample(), href:location.href});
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
cutoff = db.execute('SELECT COALESCE(MAX(id),0) FROM posts').fetchone()[0]
db.close()
print('cutoff', cutoff)


def post(cmd, params, wait=1.0):
    json.dump({'cmd': cmd, 'params': params}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(wait)


post('open_url', {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'}, 2.0)
time.sleep(12)

open(LOG, 'w', encoding='utf-8').close()
post('eval_active', {'js': PROBE})
time.sleep(3)
for line in open(LOG, encoding='utf-8', errors='replace'):
    if line.startswith('eval:'):
        raw = line[5:].strip()
        if raw.startswith('"'):
            raw = json.loads(raw)
        try:
            d = json.loads(raw)
            print('卡片数:', d.get('n'), '| 正则通过数:', d.get('reOk'))
            print('样例 aweme 值:', d.get('vals')[:5])
            print('可见性样例:', d.get('sample')[:3])
            print('页面:', d.get('href'))
        except Exception as e:
            print('parse fail', e, raw[:200])

# 滚动几屏
rc = ctypes.wintypes.RECT()
u.GetWindowRect(hwnd, ctypes.byref(rc))
u.SetCursorPos((rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2)
time.sleep(0.5)
for _ in range(4):
    u.mouse_event(0x0800, 0, 0, -420, 0)
    time.sleep(1.8)
time.sleep(6)

db = sqlite3.connect(DB)
db.text_factory = lambda b: b.decode('utf-8', 'replace')
rows = db.execute("SELECT id,substr(coalesce(title,''),1,26),coalesce(url,'') FROM posts WHERE id>? ORDER BY id LIMIT 12",
                  (cutoff,)).fetchall()
db.close()
print('新入库 %d 条：' % len(rows))
for r in rows:
    print('   id=%s %-28s url=%s' % (r[0], r[1], r[2][:60] or '(空)'))
vid = sum(1 for r in rows if re.search(r'douyin\.com/video/\d+', r[2] or ''))
print('其中带 /video/<id> 直达链接: %d / %d' % (vid, len(rows)))
