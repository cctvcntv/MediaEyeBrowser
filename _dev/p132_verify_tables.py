# -*- coding: utf-8 -*-
"""p132: 无头渲染对比「实时信息」表格与「预警信息」表格的计算样式是否一致
注入同构数据 → 分别调用 renderStreamPage() / renderAlertManage()
→ 读 thead th / tbody td / 容器 的 computed style 与列宽，逐项比对。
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
  var out = {});
  try {
    function sty(el){
      if(!el) return null;
      var c = getComputedStyle(el);
      return {pad:c.padding, fs:c.fontSize, fw:c.fontWeight, color:c.color, bg:c.backgroundColor,
              bb:c.borderBottomWidth, ta:c.textAlign, lh:c.lineHeight};
    }
    // 1) 实时信息表格：注入同构数据后走真实渲染函数
    stItems = [{id:1, platform:'toutiao', title:'同一标题用于对比', url:'https://www.toutiao.com/a/1',
                sentiment:'中性', author:'作者A', time:'11-06 12:00'}];
    stTotal = 1; stPage = 1; stSize = 20; stKw = '';
    renderStreamPage();
    // 2) 预警信息表格
    P.alerts = [{id:1, platform:'toutiao', title:'同一标题用于对比', url:'https://www.toutiao.com/a/1',
                 sentiment:'中性', severity:3, note:'作者A', time:'11-06 12:00'}];
    renderAlertManage();

    var stHead = document.querySelector('#stScroll thead th');
    var alHead = document.querySelector('#alScroll thead th');
    var stTd   = document.querySelector('#stBody tr td');
    var alTd   = document.querySelector('#alBody tr td');
    var stRow  = document.querySelector('#stBody tr');
    var alRow  = document.querySelector('#alBody tr');
    out.stHead = sty(stHead); out.alHead = sty(alHead);
    out.stTd = sty(stTd);     out.alTd = sty(alTd);
    out.stRowH = stRow ? stRow.offsetHeight : 0;
    out.alRowH = alRow ? alRow.offsetHeight : 0;
    out.stHeadH = stHead ? stHead.offsetHeight : 0;
    out.alHeadH = alHead ? alHead.offsetHeight : 0;
    out.cols = {
      st: [].map.call(document.querySelectorAll('#stScroll thead th'), function(t){ return t.offsetWidth; }),
      al: [].map.call(document.querySelectorAll('#alScroll thead th'), function(t){ return t.offsetWidth; })
    };
    var stc = getComputedStyle(document.querySelector('#stScroll table'));
    var alc = getComputedStyle(document.querySelector('#alScroll table'));
    out.table = { st:{collapse:stc.borderCollapse, layout:stc.tableLayout, fs:stc.fontSize},
                  al:{collapse:alc.borderCollapse, layout:alc.tableLayout, fs:alc.fontSize} };
    out.emptyShown = { st: getComputedStyle(document.querySelector('#stEmpty')).display,
                       al: getComputedStyle(document.querySelector('#alEmpty')).display };
  } catch(e) { out.err = String(e && e.message || e); }
  var d = document.createElement('div'); d.id = '__p';
  d.textContent = 'PROBE' + JSON.stringify(out);
  document.body.appendChild(d);
})();
"""

dom = T._headless(9000, PROBE)
m = re.search(r'PROBE(\{.*?\})</div>', dom, re.S) or re.search(r'PROBE(\{.*?\})', dom, re.S)
if not m:
    print('probe not found:', dom[:400]); raise SystemExit(1)
d = json.loads(html.unescape(m.group(1)))
print(json.dumps(d, ensure_ascii=False, indent=1))

if d.get('err'):
    print('RESULT: FAIL 注入异常')
    raise SystemExit(1)

fail = []


def cmp(name, a, b, keys=('pad', 'fs', 'fw', 'color', 'bg', 'bb', 'ta', 'lh')):
    if not a or not b:
        fail.append('%s 缺失' % name); return
    for k in keys:
        if a.get(k) != b.get(k):
            fail.append('%s.%s: %r ≠ %r' % (name, k, a.get(k), b.get(k)))


cmp('表头 th', d['stHead'], d['alHead'])
cmp('单元格 td', d['stTd'], d['alTd'])
if d['stRowH'] != d['alRowH']:
    fail.append('行高 %s ≠ %s' % (d['stRowH'], d['alRowH']))
if d['stHeadH'] != d['alHeadH']:
    fail.append('表头高 %s ≠ %s' % (d['stHeadH'], d['alHeadH']))
if d['cols']['st'] != d['cols']['al']:
    fail.append('列宽 %s ≠ %s' % (d['cols']['st'], d['cols']['al']))
if d['table']['st'] != d['table']['al']:
    fail.append('table 样式 %s ≠ %s' % (d['table']['st'], d['table']['al']))
if d['emptyShown']['st'] != d['emptyShown']['al']:
    fail.append('空态提示显示状态 %s ≠ %s' % (d['emptyShown']['st'], d['emptyShown']['al']))

print('列宽一致:', d['cols']['st'] == d['cols']['al'], d['cols']['st'])
print('行高:', d['stRowH'], d['alRowH'], '| 表头高:', d['stHeadH'], d['alHeadH'])
if fail:
    print('RESULT: FAIL')
    for f in fail:
        print('   -', f)
else:
    print('RESULT: PASS 两个列表的表格样式完全一致')
