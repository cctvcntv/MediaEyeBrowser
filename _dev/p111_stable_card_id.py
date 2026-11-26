# -*- coding: utf-8 -*-
"""p111: 记录身份稳定化 —— 同一条视频只建一条记录
问题：标题取的是「卡片整段文本前 120 字」，卡片内容随评论/懒加载变化 → 每次 grab 的 title 都不同
      → C++ 以 (title,url) 建记录，于是一条视频被拆成几十条。
修法：卡片首次出现时算出「描述行 + 指纹 url」并缓存到 DOM 节点上（c.__mebMeta），后续不再变。"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()

old = """  function cardUrl(c){
    // 卡片自带视频链接时优先用它
    var a = c.querySelector('a[href*="/video/"],a[href*="/note/"],a[href*="/short-video/"],a[href*="/explore/"]');
    if(a) return abs(a.getAttribute('href'));
    // 否则用「页面地址 + 标题指纹」合成稳定 key：同一视频每次滚动都是同一条记录
    var t=(c.innerText||'').replace(/\\s+/g,' ').trim().slice(0,80);
    return location.href.split('#')[0] + '#v=' + hash(t);
  }
  function cardTitle(c){
    var sels = ['[data-e2e="video-desc"]','[data-e2e="desc"]','[data-e2e="detail-video-desc"]',
                'h1','h3','[class*="title"]','[class*="desc"]'];
    for(var i=0;i<sels.length;i++){
      var e=c.querySelector(sels[i]);
      if(!e || !e.offsetParent) continue;
      var t=(e.innerText||'').replace(/\\s+/g,' ').trim();
      if(t.length>=4) return t;
    }
    // 退化：卡片首行文字（抖音卡片首行形如「@作者 · 6天前 标题…」）
    var txt=(c.innerText||'').replace(/\\s+/g,' ').trim();
    if(txt.length>=4) return txt.slice(0,120);
    return '';
  }"""

new = """  function bestTitle(c){
    var sels = ['[data-e2e="video-desc"]','[data-e2e="desc"]','[data-e2e="detail-video-desc"]','h1','h3'];
    for(var i=0;i<sels.length;i++){
      var e=c.querySelector(sels[i]);
      if(!e || !e.offsetParent) continue;
      var t=(e.innerText||'').replace(/\\s+/g,' ').trim();
      if(t.length>=4) return t.slice(0,120);
    }
    // 逐行找「像标题的那一行」：跳过 时长 / 播放量 / 作者行
    var txt=(c.innerText||'').trim();
    var lines=txt.split('\\n');
    var skip=/^(\\d{1,2}:\\d{2}(:\\d{2})?|[\\d.]+\\s*[万千百]?\\s*|@[^·]{0,24}( · .*)?)$/;
    for(var j=0;j<lines.length;j++){
      var ln=lines[j].replace(/\\s+/g,' ').trim();
      if(ln.length>=6 && !skip.test(ln)) return ln.slice(0,120);
    }
    var one=txt.replace(/\\s+/g,' ').trim();
    return one.length>=4 ? one.slice(0,120) : '';
  }
  // 卡片身份（首帧确定后缓存到 DOM 节点：卡片内容会随懒加载/评论变化，不能每次重算）
  function cardMeta(c){
    if(c.__mebMeta) return c.__mebMeta;
    var a=c.querySelector('a[href*="/video/"],a[href*="/note/"],a[href*="/short-video/"],a[href*="/explore/"]');
    var title=bestTitle(c) || document.title || '';
    var url = a ? abs(a.getAttribute('href'))
                : (location.href.split('#')[0] + '#v=' + hash(title));
    c.__mebMeta = {title:title, url:url};
    return c.__mebMeta;
  }"""

if s.count(old) != 1:
    print('[FAIL] card meta anchor count=%d' % s.count(old))
    sys.exit(1)
s = s.replace(old, new)

# grab() 里改用 cardMeta
old2 = """        var c=cs[i], url=cardUrl(c), title=cardTitle(c) || document.title || '';
        var items=cardBlocks(c).concat(commentBlocks());"""
new2 = """        var meta=cardMeta(cs[i]), c=cs[i];
        var url=meta.url, title=meta.title || document.title || '';
        var items=cardBlocks(c).concat(commentBlocks());"""
if s.count(old2) != 1:
    print('[FAIL] grab anchor count=%d' % s.count(old2))
    sys.exit(1)
s = s.replace(old2, new2)

io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
print('[ok] stable per-card identity')
