# -*- coding: utf-8 -*-
"""在正在运行的抖音页上探查「网格容器」结构（用 eval_active 钩子）"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import time

u32 = ctypes.windll.user32
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
LOG = os.path.join(ROOT, 'mobile_debug.log')

hwnd = u32.FindWindowW('MediaEyeBrowserClass', None)
print('hwnd', hwnd)
if not hwnd:
    raise SystemExit('app not running (先跑 _dev/p106_live_douyin.py 打开抖音)')

PROBE = r"""
(() => {
  const out=[];
  document.querySelectorAll('div,ul,section,main').forEach(p=>{
    if(!p.offsetParent) return;
    const kids=[...p.children].filter(c=>{const r=c.getBoundingClientRect();
        return r.width>=180&&r.height>=150&&(c.innerText||'').trim().length>=8;});
    if(kids.length>=4){
      const a=[]; let q=p;
      for(let i=0;i<4&&q;i++){ a.push(q.tagName+(typeof q.className==='string'&&q.className?'.'+q.className.split(' ')[0]:'')); q=q.parentElement; }
      const r0=kids[0].getBoundingClientRect();
      out.push({chain:a.join('<'), n:kids.length, w:Math.round(r0.width), h:Math.round(r0.height),
                sample:(kids[0].innerText||'').replace(/\s+/g,' ').slice(0,40)});
    }
  });
  out.sort((x,y)=>y.n-x.n);
  const imgs=[...document.querySelectorAll('img')].filter(i=>i.offsetParent).slice(0,4)
              .map(i=>(i.getAttribute('src')||'').split('?')[0].slice(-40));
  return JSON.stringify({containers: out.slice(0,8), imgs: imgs, url: location.href});
})()
"""


def post(cmd, params):
    json.dump({'cmd': cmd, 'params': params}, open(CMD, 'w', encoding='utf-8'))
    u32.PostMessageW(hwnd, 0x8000 + 21, 0, 0)
    time.sleep(1.0)


open(LOG, 'w', encoding='utf-8').close()
post('eval_active', {'js': PROBE})
time.sleep(2.5)
for line in open(LOG, encoding='utf-8', errors='replace'):
    if line.startswith('eval:'):
        raw = line[5:].strip()
        try:
            if raw.startswith('"'):
                raw = json.loads(raw)
            data = json.loads(raw)
        except Exception as e:
            print('parse fail', e, raw[:300]); break
        print('url:', data['url'])
        print('cover imgs:', data['imgs'])
        for c in data['containers']:
            print('  n=%-3s %dx%-4s %-46s %s' % (c['n'], c['w'], c['h'], c['chain'][:46], c['sample'][:40]))
