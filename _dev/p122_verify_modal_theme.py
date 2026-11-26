# -*- coding: utf-8 -*-
"""p122: 无头渲染 panel.html，检查全文弹层在「浅色主题」下是否真的跟随主题
判据（计算样式）：.fm-card 背景应为浅色（亮度>200），#fullBody 文字应为深色（亮度<120），
                 暗色主题（d0）下则相反；两处都读 getComputedStyle，不靠肉眼。
"""
import json
import os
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
  var modal = document.getElementById('fullModal');
  var card  = document.querySelector('#fullModal .fm-card');
  var body  = document.getElementById('fullBody');
  if (!modal || !card || !body) { out.err = 'elements missing'; }
  else {
    ['l7','l1','d0','d2'].forEach(function(t){
      document.documentElement.setAttribute('data-theme', t);
      var cs = getComputedStyle(card), bs = getComputedStyle(body);
      out[t] = {
        cardBg: cs.backgroundColor, cardBgLum: Math.round(lum(cs.backgroundColor)),
        cardColor: cs.color,
        bodyBg: bs.backgroundColor, bodyColor: bs.color, bodyLum: Math.round(lum(bs.color)),
        headBg: getComputedStyle(document.querySelector('#fullModal .fm-head')).backgroundColor
      };
    });
    document.documentElement.setAttribute('data-theme', 'd0');
  }
  out.vars = {
    cardVar: getComputedStyle(document.documentElement).getPropertyValue('--card').trim()
  };
  var d = document.createElement('div'); d.id = '__p121';
  d.textContent = 'PROBE:' + JSON.stringify(out);
  document.body.appendChild(d);
})();
"""

dom = T._headless(9000, PROBE)
i = dom.find('PROBE:')
print('probe found:', i > 0)
if i < 0:
    print(dom[:600])
    raise SystemExit(1)
raw = dom[i + 6: dom.find('</div>', i)]
print('RAW HEAD:', raw[:260].replace('
',' '))
data = json.loads(raw)
print(json.dumps(data, ensure_ascii=False, indent=1))

ok = True
for t, want in (('l7', 'light'), ('l1', 'light'), ('d0', 'dark'), ('d2', 'dark')):
    v = data.get(t)
    if not v:
        ok = False
        print('MISSING theme', t)
        continue
    if want == 'light':
        if v['cardBgLum'] < 200 or v['bodyLum'] > 120:
            ok = False
            print('FAIL %s: 卡片底 %s(%.0f) 文字 %s' % (t, v['cardBg'], v['cardBgLum'], v['bodyColor']))
    else:
        if v['cardBgLum'] > 90 or v['bodyLum'] < 150:
            ok = False
            print('FAIL %s: 卡片底 %s(%.0f) 文字 %s' % (t, v['cardBg'], v['cardBgLum'], v['bodyColor']))
print('RESULT:', 'PASS 弹层已跟随主题' if ok else 'FAIL')
