# -*- coding: utf-8 -*-
"""取证：新页面 #p-plans 的父级链与宽度，判断是否被套进侧栏（div 嵌套错位）"""
import os
import re
import subprocess

import qa_lib as Q

PROBE = """
(function(){
  function put(id, txt){ var d=document.createElement('div'); d.id=id; d.textContent=txt; document.body.appendChild(d); }
  try {
    var el = document.querySelector('#p-plans');
    var chain = [];
    var n = el;
    while (n && n !== document.documentElement) {
      chain.push(n.tagName + (n.id ? '#' + n.id : '') + (n.className ? '.' + String(n.className).trim().replace(/\\s+/g, '.') : ''));
      n = n.parentElement;
    }
    var main = document.querySelector('.main') || document.querySelector('main');
    put('__probe', 'CHAIN ' + JSON.stringify({
      chain: chain.slice(0, 6),
      pplansW: Math.round(el.getBoundingClientRect().width),
      mainCls: main ? main.className + '#' + main.id : 'none',
      mainW: main ? Math.round(main.getBoundingClientRect().width) : -1,
      bodyW: document.body.getBoundingClientRect().width,
      docW: document.documentElement.clientWidth,
      sideW: (function(){ var s = document.querySelector('.side') || document.querySelector('.sidebar') || document.querySelector('aside'); return s ? Math.round(s.getBoundingClientRect().width) : -1; })(),
      bodyChildren: Array.prototype.map.call(document.body.children, function(c){ return c.tagName + (c.id ? '#' + c.id : '') + (c.className ? '.' + String(c.className).trim().split(/\\s+/)[0] : ''); })
    }));
  } catch(e) { put('__probe', 'ERR ' + e.message); }
})();
"""

src = open(os.path.join(Q.ROOT, 'panel', 'panel.html'), encoding='utf-8', errors='replace').read()
stub = "<script>window.__err=[];window.onerror=function(m,s,l){window.__err.push(m+'@'+l)};window.chrome={webview:{postMessage:function(){},addEventListener:function(){}}};</script>"
src = src.replace('<head>', '<head>' + stub, 1)
src = src.replace('</body>', '<script>setTimeout(function(){%s},600)</script></body>' % PROBE)
tmp = os.path.join(Q.OUT, '_nest_probe.html')
open(tmp, 'w', encoding='utf-8').write(src)

shell = None
for root, dirs, files in os.walk(os.path.join(os.environ.get('LOCALAPPDATA', ''), 'ms-playwright')):
    for f in files:
        if f == 'chrome-headless-shell.exe':
            shell = os.path.join(root, f)
p = subprocess.run([shell, '--no-sandbox', '--disable-gpu', '--virtual-time-budget=4000',
                    '--window-size=1440,1200', '--dump-dom', 'file:///' + tmp.replace('\\', '/')],
                   capture_output=True, timeout=120)
dom = p.stdout.decode('utf-8', 'replace')
m = re.search(r'id="__probe">([^<]*)<', dom)
print(m.group(1) if m else '未取到探针')
