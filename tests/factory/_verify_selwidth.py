# -*- coding: utf-8 -*-
"""验证：三个栏目的平台下拉框宽度上限 = 18 个中文字符（13px 字体 ≈ 234px）"""
import json
import os
import re
import subprocess

import qa_lib as Q

PROBE = r"""
(function(){
  var out = {};
  // 注入一个超长网站名（模拟自定义网站里最长的名字），看下拉框会被撑多宽
  var LONG = '这是一个非常非常长的自定义网站名称用于测试下拉框宽度限制';
  function probe(page, sel) {
    switchPage(page);
    var s = document.querySelector(sel);
    if (!s) return null;
    s.innerHTML = '<option>' + LONG + '</option>' + '<option>抖音</option>' + '<option>舆情AI工作室</option>';
    s.selectedIndex = 0;
    var cs = getComputedStyle(s);
    return { w: Math.round(s.getBoundingClientRect().width),
             maxW: cs.maxWidth, ch: Math.round(s.getBoundingClientRect().width / 13 * 10) / 10 };
  }
  out.alerts = probe('alerts', '#alPlatform');
  out.accounts = probe('accounts', '#accPlatform');
  out.tasks = probe('tasks', '#taskPlatform');
  out._page = { sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth };
  var d = document.createElement('div'); d.id = '__sel';
  d.textContent = 'SEL:' + JSON.stringify(out) + ';ERR:' + window.__err.length;
  document.body.appendChild(d);
})();
"""


def run():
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
    tmp = os.path.join(Q.OUT, '_sel_probe.html')
    open(tmp, 'w', encoding='utf-8').write(src)
    p = subprocess.run([shell, '--no-sandbox', '--disable-gpu', '--virtual-time-budget=8000', '--dump-dom',
                        'file:///' + tmp.replace('\\', '/')], capture_output=True, timeout=120)
    dom = p.stdout.decode('utf-8', 'replace')
    m = re.search(r'SEL:(\{.*?\});ERR:(\d+)', dom, re.S)
    assert m, '未取到下拉框探针（DOM %d 字节）' % len(dom)
    return json.loads(m.group(1)), int(m.group(2))


data, errs = run()
print('JS 错误:', errs)
pg = data.get('_page', {})
print('页面级溢出: %d px' % (pg.get('sw', 0) - pg.get('cw', 0)))
ok = True
for k, name in (('alerts', '预警信息'), ('accounts', '账号中心'), ('tasks', '任务中心')):
    d = data.get(k)
    if not d:
        print('%-6s 未测到' % name); ok = False; continue
    flag = 'OK' if d['w'] <= 236 else '超限 ✗'
    print('%-6s 下拉框宽=%3dpx (%.1f 中文字符) max-width=%s → %s' % (name, d['w'], d['ch'], d['maxW'], flag))
    if d['w'] > 236:
        ok = False
assert errs == 0, '面板 JS 报错 %d' % errs
assert ok, '存在下拉框宽度超过 18 个中文字符'
assert pg.get('sw', 0) - pg.get('cw', 0) <= 2, '页面出现水平溢出'
print('\n结论：三个下拉框宽度均 ≤ 18 个中文字符（≈234px），页面无溢出 ✓')
