# -*- coding: utf-8 -*-
"""p109: 采集脚本改用「结构自动识别」的视频卡片
   抖音精选/推荐流的卡片没有 a[href*=/video/]，class 也是哈希串 →
   改为「找重复结构的容器（同父下多个同尺寸且含文字的兄弟块）」再按块拆记录，
   记录 key 用 标题+文本指纹 合成 pseudo-url（稳定，便于 C++ 按 (标题,url) 去重成一条）。"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()

# 1) 替换 cards()/cardUrl()/cardTitle() 三个函数为结构识别版本
old = """  // 视频卡片选择器：抖音推荐流/详情、快手、头条、通用 article
  var CARD_SEL = ['[data-e2e="feed-active-video"]','div[data-e2e="feed-item"]',
                  '[data-e2e="recommend-list-item-container"]','[data-e2e="video-detail"]','article'];
  function cards(){
    for(var i=0;i<CARD_SEL.length;i++){
      var all = [].slice.call(document.querySelectorAll(CARD_SEL[i]));
      var vis = all.filter(function(e){
        var r=e.getBoundingClientRect();
        return r.width>240 && r.height>200 && r.bottom>80 && r.top<innerHeight;
      });
      if(vis.length) return vis;
    }
    return [];
  }
  function cardUrl(c){
    var a = c.querySelector('a[href*="/video/"],a[href*="/note/"],a[href*="/short-video/"],a[href*="/explore/"],a[href*="/watch"]');
    return a ? abs(a.getAttribute('href')) : '';
  }
  function cardTitle(c){
    var sels = ['[data-e2e="video-desc"]','[data-e2e="desc"]','[data-e2e="detail-video-desc"]',
                'h1','h3','[class*="title"]','[class*="desc"]'];
    for(var i=0;i<sels.length;i++){
      var e=c.querySelector(sels[i]); if(!e) continue;
      var t=(e.innerText||'').replace(/\\s+/g,' ').trim();
      if(t.length>=4) return t;
    }
    var best='', nodes=c.querySelectorAll('p,span,div,h1,h2,h3');
    for(var j=0;j<nodes.length;j++){ var n=nodes[j]; if(!n.offsetParent) continue;
      var x=(n.innerText||'').replace(/\\s+/g,' ').trim();
      if(x.length>best.length && x.length<=300 && good(x)) best=x; }
    return best;
  }"""

new = """  // ---- 卡片识别（结构优先，不依赖站点 class/href：抖音用哈希 class 且卡片无 <a>）----
  function bigEnough(r){ return r.width>=180 && r.height>=150; }
  function visibleNow(r){ return r.bottom>60 && r.top<innerHeight; }
  var CARD_SEL = ['[data-e2e="feed-active-video"]','div[data-e2e="feed-item"]',
                  '[data-e2e="recommend-list-item-container"]','[data-e2e="video-detail"]'];
  function cards(){
    var i, j, vis;
    // 1) 已知语义选择器（抖音/快手/头条部分版本仍在用）
    for(i=0;i<CARD_SEL.length;i++){
      vis = [].slice.call(document.querySelectorAll(CARD_SEL[i])).filter(function(e){
        var r=e.getBoundingClientRect(); return bigEnough(r) && visibleNow(r);
      });
      if(vis.length) return vis;
    }
    // 2) 结构识别：找「同父下 >=4 个同尺寸、都带文字的兄弟块」——列表/网格容器
    var best=null, bestN=0;
    var parents = document.querySelectorAll('div,ul,section,main');
    for(i=0;i<parents.length;i++){
      var p=parents[i]; if(!p.offsetParent) continue;
      var kids=[], ch=p.children;
      for(j=0;j<ch.length;j++){
        var c=ch[j]; if(!c.offsetParent) continue;
        var rr=c.getBoundingClientRect(); if(!bigEnough(rr)) continue;
        if(((c.innerText||'').trim()).length<8) continue;
        kids.push(c);
      }
      if(kids.length>=4 && kids.length>bestN){ best=kids; bestN=kids.length; }
    }
    if(best){
      var visKids = best.filter(function(e){ var r=e.getBoundingClientRect(); return visibleNow(r); });
      return visKids.length ? visKids : best.slice(0,6);
    }
    // 3) 退路：当前视口里最大的若干块（详情页/单视频页）
    var cands = [].slice.call(document.querySelectorAll('div,article,li')).filter(function(e){
      var r=e.getBoundingClientRect();
      return e.offsetParent && bigEnough(r) && visibleNow(r) && ((e.innerText||'').trim()).length>=20;
    });
    cands.sort(function(a,b){ return b.getBoundingClientRect().height - a.getBoundingClientRect().height; });
    return cands.slice(0,3);
  }
  function cardUrl(c){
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

if s.count(old) != 1:
    print('[FAIL] cards anchor count=%d' % s.count(old))
    sys.exit(1)
s = s.replace(old, new)
io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
print('[ok] structural card detection')
