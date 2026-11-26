# -*- coding: utf-8 -*-
"""量测：工作台 预警信息/账号中心/任务中心 三张表的列宽（换算成 13px 下的中文字符数）"""
import json
import os
import re
import subprocess

import qa_lib as Q

PROBE = r"""
(function(){
  var out = {};
  function cols(pageSel, tbodyId, longIdx, sample) {
    var p = document.querySelector(pageSel);
    if (!p) return null;
    switchPage(pageSel.replace('#p-', ''));   // 必须先切到该页，否则 display:none 宽度为 0

    var tb = p.querySelector(tbodyId);
    if (tb) tb.innerHTML = sample(longIdx);
    var table = p.querySelector('table');
    if (!table) return null;
    var ths = [].slice.call(table.querySelectorAll('thead th'));
    var wrap = table.parentElement;
    return {
      table: table.getBoundingClientRect().width,
      wrap: wrap.clientWidth,
      overflow: Math.max(0, table.scrollWidth - wrap.clientWidth),
      cols: ths.map(function(t){ return Math.round(t.getBoundingClientRect().width); })
    };
  }
  var long = '超长中文标题内容用于测列宽自适应'.repeat(6);
  var longUrl = 'https://www.example.com/' + 'a'.repeat(200);
  function td(c) { return '<td>' + c + '</td>'; }
  out.alerts = cols('#p-alerts', '#alBody', 2, function(){
    return '<tr>' + td('<input type=checkbox>') + td('抖音') + td('<b>' + long + '</b>')
      + td('中性') + td('备注') + td('2026-09-11 21:20') + td('编辑') + '</tr>';
  });
  out.accounts = cols('#p-accounts', '#accBody', 2, function(){
    return '<tr>' + td('抖音') + td('13800000000') + td(long) + td('已登录') + td('打开 删除') + '</tr>';
  });
  out.tasks = cols('#p-tasks', '#taskBody', 3, function(){
    return '<tr>' + td(long) + td('抖音') + td('搜索') + td(long) + td('900s') + td('启用')
      + td('12') + td('运行 删除') + '</tr>';
  });
  out._page = { sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth };
  var d = document.createElement('div'); d.id = '__cols';
  d.textContent = 'COLS:' + JSON.stringify(out) + ';ERR:' + window.__err.length;
  document.body.appendChild(d);
})();
"""

shell = None
for root, dirs, files in os.walk(os.path.join(os.environ.get('LOCALAPPDATA', ''), 'ms-playwright')):
    for f in files:
        if f == 'chrome-headless-shell.exe':
            shell = os.path.join(root, f)
assert shell, '未找到 chrome-headless-shell'

src = open(os.path.join(Q.ROOT, 'panel', 'panel.html'), 'r', encoding='utf-8', errors='replace').read()
stub = ("<script>window.__err=[];window.onerror=function(m,s,l){window.__err.push(m+'@'+l)};"
        "window.chrome={webview:{postMessage:function(){},addEventListener:function(){}}};</script>")
src = src.replace('<head>', '<head>' + stub, 1)
src = src.replace('</body>', '<script>setTimeout(function(){%s},1800)</script></body>' % PROBE)
tmp = os.path.join(Q.OUT, '_cols_probe.html')
open(tmp, 'w', encoding='utf-8').write(src)
p = subprocess.run([shell, '--no-sandbox', '--disable-gpu', '--virtual-time-budget=8000', '--dump-dom',
                    'file:///' + tmp.replace('\\', '/')], capture_output=True, timeout=120)
dom = p.stdout.decode('utf-8', 'replace')
m = re.search(r'COLS:(\{.*?\});ERR:(\d+)', dom, re.S)
assert m, '未取到列宽探针（DOM %d 字节）' % len(dom)
data = json.loads(m.group(1))
print('JS 错误:', m.group(2))
pg = data.get('_page', {})
print('页面级溢出: scrollWidth=%s clientWidth=%s → 溢出 %s px'
      % (pg.get('sw'), pg.get('cw'), (pg.get('sw', 0) - pg.get('cw', 0))))
for page in ('alerts', 'accounts', 'tasks'):
    d = data.get(page)
    if not d:
        print(page, '未测到'); continue
    cjk = [round(w / 13.0, 1) for w in d['cols']]
    print('%-9s 表格宽=%.0f 容器宽=%d 溢出=%d' % (page, d['table'], d['wrap'], d['overflow']))
    print('           列宽(px)=%s' % d['cols'])
    print('           折合中文字符=%s   ← 主文本列是否 <20 字: %s'
          % (cjk, [i for i, c in enumerate(cjk) if c < 20]))
