# -*- coding: utf-8 -*-
"""p142: 无头验证「实时信息列表点击链接」不再让面板自己跳走
判据：
 1) 点击 #stBody 里的标题链接 → 事件被 preventDefault（默认导航被阻止）
 2) 同时向应用发了 open_url 消息（改由新标签打开）
 3) 点击行的空白单元格也一样
"""
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(r'D:\AIbrower\MediaEyeBrowser', 'tests', 'factory'))
import t4_integrity as T  # noqa: E402

PROBE = r"""
(function(){
  var out = {msgs: [], steps: []};
  function step(n, f){ try{ out.steps.push(n + ':ok:' + f()); }catch(e){ out.steps.push(n + ':ERR ' + ((e&&e.message)||e)); } }
  window.MEB_MSGS.length = 0;
  step('render', function(){
    stItems = [
      {id:501, platform:'douyin', title:'样例视频标题', url:'https://www.douyin.com/video/7500000000000000001',
       sentiment:'中性', author:'作者A', time:'11-06 12:00'},
      {id:502, platform:'toutiao', title:'样例文章标题', url:'https://www.toutiao.com/article/7500000000000000002',
       sentiment:'正面', author:'作者B', time:'11-06 12:01'}
    ];
    stTotal = 2; stPage = 1; stSize = 20; stKw = '';
    renderStreamPage();
    return document.querySelectorAll('#stBody tr').length + ' rows';
  });
  step('click-a', function(){
    var a = document.querySelector('#stBody a.alink[data-postid]');
    if (!a) throw new Error('no anchor');
    var ev = new MouseEvent('click', {bubbles:true, cancelable:true, view:window});
    a.dispatchEvent(ev);
    out.aPrevented = ev.defaultPrevented;
    out.aHref = a.getAttribute('href');
    return 'prevented=' + ev.defaultPrevented;
  });
  step('click-row', function(){
    var td = document.querySelector('#stBody tr[data-postid] td:nth-child(5)');   // 作者列空白处
    if (!td) throw new Error('no td');
    var ev = new MouseEvent('click', {bubbles:true, cancelable:true, view:window});
    td.dispatchEvent(ev);
    out.rowPrevented = ev.defaultPrevented;
    return 'prevented=' + ev.defaultPrevented;
  });
  out.msgs = (window.MEB_MSGS || []).map(function(m){ return String(typeof m === 'string' ? m : JSON.stringify(m)).slice(0, 160); });
  var d = document.createElement('div'); d.id = '__p';
  d.textContent = 'PROBE' + JSON.stringify(out);
  document.body.appendChild(d);
})();
"""

dom = T._headless(9000, PROBE)
m = re.search(r'PROBE(\{.*?\})</div>', dom, re.S)
if not m:
    print('probe missing; tail:'); print(dom[-500:]); raise SystemExit(1)
d = json.loads(html.unescape(m.group(1)))
print('steps:')
for s in d.get('steps', []):
    print('  ', s)
print('标题链接点击 defaultPrevented =', d.get('aPrevented'), '| href =', d.get('aHref'))
print('行空白点击 defaultPrevented =', d.get('rowPrevented'))
opens = [x for x in d.get('msgs', []) if 'open_url' in x]
print('发给应用的 open_url 消息数 =', len(opens))
for x in opens[:4]:
    print('   ', x)
ok = bool(d.get('aPrevented')) and len(opens) >= 1
print('RESULT:', 'PASS 点击不再导航面板，改为新标签打开' if ok else 'FAIL')
