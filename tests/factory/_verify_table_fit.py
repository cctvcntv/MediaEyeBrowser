# -*- coding: utf-8 -*-
"""验证：预警信息表格在超长标题/链接下不再溢出容器（headless 注入长数据 + 溢出宽度量化）"""
import json
import os
import re
import subprocess

import qa_lib as Q

PROBE = r"""
(function(){
  try {
    switchPage('alerts');
    var tb = document.getElementById('alBody');
    var long = '超长标题用于测试自适应'.repeat(12);
    var longUrl = 'https://www.example.com/' + 'a'.repeat(300);
    tb.innerHTML = '<tr><td><input type="checkbox"></td>'
      + '<td><span class="pill">抖音</span></td>'
      + '<td><a class="alink" href="' + longUrl + '" title="' + longUrl + '"><b>' + long + '</b></a></td>'
      + '<td>中性</td><td>一段备注</td><td>2026-09-11 21:20</td><td>编辑 删除</td></tr>';
    var wrap = document.querySelector('#p-alerts .scroll-y');
    var table = wrap.querySelector('table');
    function m(){ return { wrap: [wrap.scrollWidth, wrap.clientWidth],
                           table: [table.scrollWidth, table.clientWidth],
                           page: [document.documentElement.scrollWidth, document.documentElement.clientWidth] }; }
    var fixed = m();
    table.style.tableLayout = 'auto';       // 还原修复前行为做对照
    var autoM = m();
    table.style.tableLayout = '';
    var d = document.createElement('div'); d.id = '__fit';
    d.textContent = 'FIT:' + JSON.stringify({ fixed: fixed, auto: autoM }) + ';ERR:' + window.__err.length;
    document.body.appendChild(d);
  } catch (e) {
    var d2 = document.createElement('div'); d2.id = '__fit';
    d2.textContent = 'FIT:ERR:' + e.message; document.body.appendChild(d2);
  }
})();
"""

shell = None
base = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'ms-playwright')
for root, dirs, files in os.walk(base):
    for f in files:
        if f == 'chrome-headless-shell.exe':
            shell = os.path.join(root, f)
assert shell, '未找到 chrome-headless-shell'

src = open(os.path.join(Q.ROOT, 'panel', 'panel.html'), 'r', encoding='utf-8', errors='replace').read()
stub = ("<script>window.__err=[];window.onerror=function(m,s,l){window.__err.push(m+'@'+l)};"
        "window.chrome={webview:{postMessage:function(){},addEventListener:function(){}}};</script>")
src = src.replace('<head>', '<head>' + stub, 1)
src = src.replace('</body>', '<script>setTimeout(function(){%s},1800)</script></body>' % PROBE)

tmp = os.path.join(Q.OUT, '_fit_probe.html')
open(tmp, 'w', encoding='utf-8').write(src)
p = subprocess.run([shell, '--no-sandbox', '--disable-gpu', '--virtual-time-budget=8000', '--dump-dom',
                    'file:///' + tmp.replace('\\', '/')], capture_output=True, timeout=120)
dom = p.stdout.decode('utf-8', 'replace')
m = re.search(r'FIT:(\{.*?\});ERR:(\d+)', dom, re.S)
assert m, '未取到探针（DOM %d 字节）' % len(dom)
data = json.loads(m.group(1))
errs = int(m.group(2))
print('JS 错误数:', errs)
fx, au = data['fixed'], data['auto']
print('修复后(table-layout:fixed): 容器 %s 表格 %s 页面 %s' % (tuple(fx['wrap']), tuple(fx['table']), tuple(fx['page'])))
print('修复前(auto)对照        : 容器 %s 表格 %s 页面 %s' % (tuple(au['wrap']), tuple(au['table']), tuple(au['page'])))
ow_fixed = fx['wrap'][0] - fx['wrap'][1]
ow_auto = au['wrap'][0] - au['wrap'][1]
print('容器水平溢出：修复后 %d px / 修复前 %d px' % (ow_fixed, ow_auto))
assert errs == 0, '面板 JS 报错 %d' % errs
assert ow_fixed <= 2, '修复后仍溢出 %d px' % ow_fixed
assert ow_auto > 20, '对照组未复现溢出（原缺陷不成立？%d px）' % ow_auto
print('\n结论：超长标题/链接下不再撑出容器 ✓（对照：修复前溢出 %d px）' % ow_auto)
