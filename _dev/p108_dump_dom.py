# -*- coding: utf-8 -*-
"""开抖音推荐流并 dump DOM 结构（用 eval_active 调试钩子）"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import subprocess
import time

ctypes.windll.user32.SetProcessDPIAware()
u32 = ctypes.windll.user32
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
LOG = os.path.join(ROOT, 'mobile_debug.log')

subprocess.run(['powershell', '-NoProfile', '-Command',
                'Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force'],
               capture_output=True)
time.sleep(2)
env = dict(os.environ, MEB_TEST_PANEL_CMD='1')
subprocess.Popen([os.path.join(ROOT, 'MediaEyeBrowser.exe')], cwd=ROOT, env=env)
t0 = time.time()
hwnd = 0
while time.time() - t0 < 25:
    hwnd = u32.FindWindowW('MediaEyeBrowserClass', None)
    if hwnd:
        break
    time.sleep(0.2)
time.sleep(6)


def post(cmd, params):
    json.dump({'cmd': cmd, 'params': params}, open(CMD, 'w', encoding='utf-8'))
    u32.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(0.8)


open(LOG, 'w', encoding='utf-8').close()
post('open_url', {'url': 'https://www.douyin.com/?recommend=1', 'platform': 'douyin'})
time.sleep(18)

PROBE = r"""
(() => {
  const out = {url: location.href, title: document.title.slice(0,60)};
  const vids = [...document.querySelectorAll('a[href*="/video/"]')];
  out.videoLinks = vids.length;
  out.sampleHref = vids.slice(0,3).map(a=>a.getAttribute('href'));
  const e2e = [...new Set([...document.querySelectorAll('[data-e2e]')].map(e=>e.getAttribute('data-e2e')))];
  out.e2e = e2e.slice(0,60);
  // 找出包含最多文字、且视口可见的容器层级
  function chain(el){ const a=[]; let p=el; for(let i=0;i<6&&p;i++){ a.push(p.tagName+(p.getAttribute&&p.getAttribute('data-e2e')?'['+p.getAttribute('data-e2e')+']':'')+(typeof p.className==='string'&&p.className?'.'+p.className.split(' ').slice(0,2).join('.'):'')); p=p.parentElement;} return a; }
  const longs = [...document.querySelectorAll('div,article,li')].filter(e=>{
     const r=e.getBoundingClientRect(); return r.width>300&&r.height>300&&r.top<innerHeight&&r.bottom>0;});
  out.visibleBig = longs.slice(0,6).map(e=>({chain: chain(e), text: (e.innerText||'').replace(/\s+/g,' ').slice(0,60), cls: (e.className||'').toString().slice(0,60)}));
  return JSON.stringify(out);
})()
"""
post('eval_active', {'js': PROBE})
time.sleep(3)
txt = open(LOG, encoding='utf-8', errors='replace').read()
for line in txt.splitlines():
    if line.startswith('eval:'):
        raw = line[5:].strip()
        if raw.startswith('"') and raw.endswith('"'):
            raw = json.loads(raw)
        print(raw[:3000])
