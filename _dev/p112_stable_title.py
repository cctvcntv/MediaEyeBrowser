# -*- coding: utf-8 -*-
"""p112: 标题取「最稳定的一行」——优先带话题标签的描述行，其次最长行
原因：卡片被 SPA 重建时会先渲染出短行（时长/作者），上次取首行 → 同一视频换了标题 → 拆成多条记录。"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()

old = """    // 逐行找「像标题的那一行」：跳过 时长 / 播放量 / 作者行
    var txt=(c.innerText||'').trim();
    var lines=txt.split('\\n');
    var skip=/^(\\d{1,2}:\\d{2}(:\\d{2})?|[\\d.]+\\s*[万千百]?\\s*|@[^·]{0,24}( · .*)?)$/;
    for(var j=0;j<lines.length;j++){
      var ln=lines[j].replace(/\\s+/g,' ').trim();
      if(ln.length>=6 && !skip.test(ln)) return ln.slice(0,120);
    }
    var one=txt.replace(/\\s+/g,' ').trim();
    return one.length>=4 ? one.slice(0,120) : '';"""

new = """    // 卡片被 SPA 重建时会先渲染短行（时长/作者）→ 取「最稳定的一行」：
    // 先按「含话题标签」优先、再按长度取最长行（描述行几乎总是卡片里最长的那行）
    var txt=(c.innerText||'').trim();
    var lines=txt.split('\\n'), best='', tagged='';
    var skip=/^(\\d{1,2}:\\d{2}(:\\d{2})?|[\\d.]+\\s*[万千百]?|@[^·]{0,24}|@[^·]{0,24} · .{0,12}|\\S{1,3})$/;
    for(var j=0;j<lines.length;j++){
      var ln=lines[j].replace(/\\s+/g,' ').replace(/^\\d{1,2}:\\d{2}\\s+[\\d.]+\\s*[万千百]?\\s*/, '').trim();
      if(ln.length<8 || skip.test(ln)) continue;
      if(ln.indexOf('#')>=0 && ln.length>tagged.length) tagged=ln;
      if(ln.length>best.length) best=ln;
    }
    var pick = tagged || best;
    if(pick) return pick.slice(0,120);
    var one=txt.replace(/\\s+/g,' ').trim();
    return one.length>=8 ? one.slice(0,120) : '';"""

if s.count(old) != 1:
    print('[FAIL] bestTitle anchor count=%d' % s.count(old))
    sys.exit(1)
s = s.replace(old, new)
io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
print('[ok] bestTitle -> stable description line')
