# -*- coding: utf-8 -*-
"""重跑面板「浏览方案」渲染验证：把 DOM 落盘 + 提取探针与 JS 错误（探针不再依赖正则巧劲）"""
import json
import os
import re
import subprocess

import qa_lib as Q

STATE = {
    "plans": [
        {"id": 1, "name": "稳健慢读", "site": "", "builtin": True, "isDefault": False, "speed": 0,
         "readSec": 6, "dwellMax": 4, "scrollMin": 35, "scrollMax": 70, "scrollSmooth": True,
         "backMin": 3, "backMax": 10, "backPct": 24, "clickPct": 10, "topPct": 6, "deepMin": 14,
         "deepMax": 24, "mouseSpeed": 3, "keyPct": 0, "extractSec": 5, "store": True, "maxMin": 10},
        {"id": 2, "name": "标准监测", "site": "", "builtin": True, "isDefault": True, "speed": 1,
         "readSec": 4, "dwellMax": 3, "scrollMin": 45, "scrollMax": 95, "scrollSmooth": True,
         "backMin": 4, "backMax": 16, "backPct": 19, "clickPct": 18, "topPct": 8, "deepMin": 9,
         "deepMax": 16, "mouseSpeed": 6, "keyPct": 0, "extractSec": 4, "store": True, "maxMin": 5},
        {"id": 3, "name": "抖音-快速扫读", "site": "douyin.com", "builtin": False, "isDefault": False,
         "speed": 2, "readSec": 2, "dwellMax": 1, "scrollMin": 60, "scrollMax": 100, "scrollSmooth": True,
         "backMin": 2, "backMax": 8, "backPct": 12, "clickPct": 6, "topPct": 10, "deepMin": 5,
         "deepMax": 9, "mouseSpeed": 9, "keyPct": 35, "extractSec": 3, "store": True, "maxMin": 3},
        {"id": 4, "name": "深度精读", "site": "", "builtin": True, "isDefault": False, "speed": 0,
         "readSec": 8, "dwellMax": 6, "scrollMin": 30, "scrollMax": 60, "scrollSmooth": True,
         "backMin": 5, "backMax": 14, "backPct": 18, "clickPct": 35, "topPct": 8, "deepMin": 25,
         "deepMax": 45, "mouseSpeed": 4, "keyPct": 15, "extractSec": 4, "store": True, "maxMin": 15}
    ],
    "bp": {"planId": 2, "planName": "标准监测", "browsing": False, "store": True},
    "bookmarks": [
        {"id": 11, "name": "抖音精选", "url": "https://www.douyin.com/jingxuan", "isFolder": False, "planId": 3},
        {"id": 12, "name": "小红书", "url": "https://www.xiaohongshu.com/explore", "isFolder": False, "planId": 0},
        {"id": 13, "name": "B站", "url": "https://www.bilibili.com/", "isFolder": False, "planId": 0},
        {"id": 14, "name": "研究资料", "url": "", "isFolder": True, "planId": 0}
    ],
    "stats": {}, "alerts": [], "tasks": [], "accounts": [], "stream": [], "history": []
}

BOOT = """
(function(){
  function put(id, txt){ var d=document.createElement('div'); d.id=id; d.textContent=txt; document.body.appendChild(d); }
  var tries = 0;
  var iv = setInterval(function(){
    tries++;
    if (!window.__handlers || !window.__handlers.length) { if (tries > 80) { clearInterval(iv); put('__probe','NO_HANDLERS'); } return; }
    clearInterval(iv);
    try {
      window.__handlers.forEach(function(fn){ fn({ data: { type:'init', data: __STATE__ } }); });
      switchPage('plans');
    } catch(e) { put('__probe', 'INIT_THROW:' + e.message); return; }
    setTimeout(function(){
      var cards = document.querySelectorAll('#planList .plan').length;
      var rows = document.querySelectorAll('#assignBody tr').length;
      var opts = ((document.querySelector('#brPlanSel')||{}).innerHTML||'').match(/<option/g)||[];
      var sel = document.querySelector('#assignBody select');
      put('__probe', 'PROBE ' + JSON.stringify({cards:cards, rows:rows, selOpts:opts.length,
            firstAssignValue: sel?sel.value:null, err:(window.__err||[]).slice(0,3)}));
      var b = document.querySelector('#btnPlanNew'); if (b) b.click();
      setTimeout(function(){
        put('__probe2', 'PROBE2 ' + JSON.stringify({
          vis: (document.querySelector('#planEditor')||{}).style.display !== 'none',
          name: (document.querySelector('#peName')||{}).value,
          speed: (document.querySelector('#peSpeed')||{}).value,
          scrollOut: (document.querySelector('#peScrollOut')||{}).textContent,
          scrollPct: (document.querySelector('#peScrollPct')||{}).textContent
        }));
      }, 400);
    }, 800);
  }, 60);
})();
"""

src = open(os.path.join(Q.ROOT, 'panel', 'panel.html'), encoding='utf-8', errors='replace').read()
stub = ("<script>window.__err=[];window.onerror=function(m,s,l){window.__err.push(m+'@'+l)};"
        "window.__handlers=[];window.chrome={webview:{postMessage:function(){},"
        "addEventListener:function(ev,fn){window.__handlers.push(fn);}}};</script>")
src = src.replace('<head>', '<head>' + stub, 1)
src = src.replace('</body>', '<script>' + BOOT.replace('__STATE__', json.dumps(STATE, ensure_ascii=False)) + '</script></body>')

tmp = os.path.join(Q.OUT, '_plan_ui.html')
open(tmp, 'w', encoding='utf-8').write(src)

shell = None
for root, dirs, files in os.walk(os.path.join(os.environ.get('LOCALAPPDATA', ''), 'ms-playwright')):
    for f in files:
        if f == 'chrome-headless-shell.exe':
            shell = os.path.join(root, f)
assert shell

shot = os.path.join(Q.SHOTS, 'plans_page.png')
p = subprocess.run([shell, '--no-sandbox', '--disable-gpu', '--virtual-time-budget=9000',
                    '--window-size=1400,1600', '--screenshot=' + shot.replace('\\', '/'),
                    '--dump-dom', 'file:///' + tmp.replace('\\', '/')], capture_output=True, timeout=180)
dom = p.stdout.decode('utf-8', 'replace')
open(os.path.join(Q.OUT, '_plan_ui_dom.html'), 'w', encoding='utf-8').write(dom)
print('DOM 字节:', len(dom), '| 截图:', os.path.exists(shot))
for m in re.finditer(r'id="__probe2?">([^<]*)<', dom):
    print('  ', m.group(1)[:400])
if '__probe' not in dom:
    print('  未找到探针；DOM 里是否含 planList 卡片:', 'class="plan' in dom, '| 含 p-plans:', 'id="p-plans"' in dom)
