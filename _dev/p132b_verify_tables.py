# -*- coding: utf-8 -*-
"""p132b: 无头渲染对比「实时信息」表格与「预警信息」表格的计算样式（稳健版：先挂 div 再取数）"""
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(r'D:\AIbrower\MediaEyeBrowser', 'tests', 'factory'))
import t4_integrity as T  # noqa: E402

PROBE = r"""
(function(){
  var log = [];
  function t(n, f){ try{ f(); log.push(n+':ok'); }catch(e){ log.push(n+':ERR '+((e&&e.message)||e)); } }
  var out = {};
  function sty(el){
    if(!el) return null;
    var c = getComputedStyle(el);
    return {pad:c.padding, fs:c.fontSize, fw:c.fontWeight, color:c.color, bg:c.backgroundColor,
            bb:c.borderBottomWidth, ta:c.textAlign, lh:c.lineHeight};
  }
  t('assignSt', function(){
    stItems=[{id:1,platform:'toutiao',title:'同一标题',url:'https://www.toutiao.com/a/1',
              sentiment:'中性',author:'作者A',time:'11-06 12:00'}];
    stTotal=1; stPage=1; stSize=20; stKw='';
  });
  t('renderSt', function(){ renderStreamPage(); });
  t('assignAl', function(){
    P.alerts=[{id:1,platform:'toutiao',title:'同一标题',url:'https://www.toutiao.com/a/1',
               sentiment:'中性',severity:3,note:'作者A',time:'11-06 12:00'}];
  });
  t('renderAl', function(){ renderAlertManage(); });
  t('collect', function(){
    var stHead=document.querySelector('#stScroll thead th'), alHead=document.querySelector('#alScroll thead th');
    var stTd=document.querySelector('#stBody tr td'), alTd=document.querySelector('#alBody tr td');
    var stRow=document.querySelector('#stBody tr'), alRow=document.querySelector('#alBody tr');
    out.stHead=sty(stHead); out.alHead=sty(alHead);
    out.stTd=sty(stTd); out.alTd=sty(alTd);
    // 两个栏目默认是隐藏的（display:none → 量不到尺寸）：量谁就临时把谁所在页显示出来
    function withPage(id, fn){
      var p=document.getElementById(id); if(!p) return;
      var had=p.classList.contains('on'); p.classList.add('on'); fn(); if(!had) p.classList.remove('on');
    }
    out.cols={};
    withPage('p-stream', function(){
      out.cols.st=[].map.call(document.querySelectorAll('#stScroll thead th'), function(x){return x.offsetWidth;});
      var r=document.querySelector('#stBody tr'); out.stRowH=r?r.offsetHeight:0;
      var h=document.querySelector('#stScroll thead th'); out.stHeadH=h?h.offsetHeight:0;
    });
    withPage('p-alerts', function(){
      out.cols.al=[].map.call(document.querySelectorAll('#alScroll thead th'), function(x){return x.offsetWidth;});
      var r=document.querySelector('#alBody tr'); out.alRowH=r?r.offsetHeight:0;
      var h=document.querySelector('#alScroll thead th'); out.alHeadH=h?h.offsetHeight:0;
    });
    var stc=getComputedStyle(document.querySelector('#stScroll table'));
    var alc=getComputedStyle(document.querySelector('#alScroll table'));
    out.table={st:{collapse:stc.borderCollapse,layout:stc.tableLayout,fs:stc.fontSize},
               al:{collapse:alc.borderCollapse,layout:alc.tableLayout,fs:alc.fontSize}};
    out.rows={st:document.querySelectorAll('#stBody tr').length, al:document.querySelectorAll('#alBody tr').length};
    out.empty={st:document.querySelector('#stEmpty')?getComputedStyle(document.querySelector('#stEmpty')).display:'missing',
               al:document.querySelector('#alEmpty')?getComputedStyle(document.querySelector('#alEmpty')).display:'missing'};
  });
  out.log=log; out.err=window.__err||[];
  var d=document.createElement('div'); d.id='__p'; d.textContent='PROBE'+JSON.stringify(out);
  document.body.appendChild(d);
})();
"""

dom = T._headless(9000, PROBE)
m = re.search(r'PROBE(\{.*?\})</div>', dom, re.S)
if not m:
    print('probe not found; dom tail:'); print(dom[-500:]); raise SystemExit(1)
d = json.loads(html.unescape(m.group(1)))
print('step log:', d.get('log'))
if d.get('err'):
    print('page errors:', d['err'])
if not d.get('cols'):
    print('RESULT: FAIL 取数失败'); raise SystemExit(1)

fail = []


def cmp(name, a, b):
    if not a or not b:
        fail.append('%s 缺失' % name); return
    for k in ('pad', 'fs', 'fw', 'color', 'bg', 'bb', 'ta', 'lh'):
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
    fail.append('table %s ≠ %s' % (d['table']['st'], d['table']['al']))

print('实时信息 列宽:', d['cols']['st'], '行高:', d['stRowH'], '表头高:', d['stHeadH'])
print('预警信息 列宽:', d['cols']['al'], '行高:', d['alRowH'], '表头高:', d['alHeadH'])
print('渲染行数:', d['rows'], '| 空态 display:', d['empty'])
print('RESULT:', 'FAIL' if fail else 'PASS 两个列表表格样式完全一致')
for f in fail:
    print('   -', f)
