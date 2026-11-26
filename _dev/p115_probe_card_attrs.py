# -*- coding: utf-8 -*-
"""探查单张卡片的属性（找稳定 id 特征）"""
import ctypes
import json
import os
import time

u32 = ctypes.windll.user32
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
LOG = os.path.join(ROOT, 'mobile_debug.log')
hwnd = u32.FindWindowW('MediaEyeBrowserClass', None)
if not hwnd:
    raise SystemExit('app not running')

PROBE = r"""
(() => {
  const grid=[...document.querySelectorAll('div')].filter(p=>{
      if(!p.offsetParent) return false;
      const kids=[...p.children].filter(c=>{const r=c.getBoundingClientRect();return r.width>=180&&r.height>=150&&(c.innerText||'').trim().length>=8;});
      return kids.length>=6;}).sort((a,b)=>b.children.length-a.children.length)[0];
  if(!grid) return JSON.stringify({err:'no grid'});
  const card=grid.children[0];
  const attrs={}; for(const a of card.attributes) attrs[a.name]=String(a.value).slice(0,60);
  const desc={}; for(const a of card.querySelectorAll('*')) { for(const at of a.attributes){ if(/vid|video|id|e2e/i.test(at.name)) { desc[a.tagName+'.'+at.name]=String(at.value).slice(0,60); } } if(Object.keys(desc).length>8) break; }
  return JSON.stringify({gridClass:(typeof grid.className==='string'?grid.className:'').slice(0,40),
                         gridChildren:grid.children.length, cardAttrs:attrs, attrHits:desc,
                         cardText:(card.innerText||'').replace(/\s+/g,' ').slice(0,90)});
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
        if raw.startswith('"'):
            raw = json.loads(raw)
        print(json.dumps(json.loads(raw), ensure_ascii=False, indent=1)[:1500])
