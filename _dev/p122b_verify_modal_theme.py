# -*- coding: utf-8 -*-
"""p122b: 无头渲染校验全文弹层主题跟随（修复探针解析：DOM dump 里中文/引号可能被实体化）"""
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(r'D:\AIbrower\MediaEyeBrowser', 'tests', 'factory'))
import t4_integrity as T  # noqa: E402

PROBE = r"""
(function(){
  function lum(rgb){
    var m = rgb.match(/\d+/g) || [0,0,0];
    return 0.299*+m[0] + 0.587*+m[1] + 0.114*+m[2];
  }
  var out = {};
  var card  = document.querySelector('#fullModal .fm-card');
  var body  = document.getElementById('fullBody');
  var head  = document.querySelector('#fullModal .fm-head');
  if (!card || !body) { out.err = 'elements missing'; }
  else {
    ['l7','l1','d0','d2'].forEach(function(t){
      document.documentElement.setAttribute('data-theme', t);
      var cs = getComputedStyle(card), bs = getComputedStyle(body);
      out[t] = {
        bg: cs.backgroundColor, bgLum: Math.round(lum(cs.backgroundColor)),
        fg: bs.color, fgLum: Math.round(lum(bs.color)),
        headBg: getComputedStyle(head).backgroundColor,
        cardVar: getComputedStyle(document.documentElement).getPropertyValue('--card').trim()
      };
    });
    document.documentElement.setAttribute('data-theme', 'd0');
  }
  var d = document.createElement('div');
  d.id = '__p';
  d.textContent = 'PROBE' + JSON.stringify(out);
  document.body.appendChild(d);
})();
"""

dom = T._headless(9000, PROBE)
m = re.search(r'PROBE(\{.*?\})</div>', dom, re.S)
if not m:
    m = re.search(r'PROBE(\{.*?\})', dom, re.S)
if not m:
    print('probe not found; dom head:')
    print(dom[:500])
    raise SystemExit(1)
raw = html.unescape(m.group(1))
data = json.loads(raw)
print(json.dumps(data, ensure_ascii=False, indent=1))

ok = True
for t, want in (('l7', 'light'), ('l1', 'light'), ('d0', 'dark'), ('d2', 'dark')):
    v = data.get(t)
    if not v:
        ok = False
        print('MISSING', t)
        continue
    if want == 'light':
        good = v['bgLum'] >= 200 and v['fgLum'] <= 130
    else:
        good = v['bgLum'] <= 90 and v['fgLum'] >= 150
    print('%-3s %s  bg=%s(%.0f) fg=%s(%.0f) head=%s' % (
        t, 'OK ' if good else 'BAD', v['bg'], v['bgLum'], v['fg'], v['fgLum'], v['headBg']))
    ok = ok and good
print('RESULT:', 'PASS 弹层跟随主题' if ok else 'FAIL')
