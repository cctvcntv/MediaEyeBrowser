# -*- coding: utf-8 -*-
"""p116: 用抖音卡片的 data-aweme-id 作为记录主键（真视频链接）
探测结果：网格容器 .bigCardWaterfallContainer，每张卡片带 data-aweme-id="7672641867095362856"
 → 记录 url = https://www.douyin.com/video/<aweme-id>，身份绝对稳定，标题随意变化都合并到同一条。"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()

old = """  var CARD_SEL = ['[data-e2e="feed-active-video"]','div[data-e2e="feed-item"]',
                  '[data-e2e="recommend-list-item-container"]','[data-e2e="video-detail"]'];
  function cards(){
    var i, j, vis;
    // 1) 已知语义选择器（抖音/快手/头条部分版本仍在用）
    for(i=0;i<CARD_SEL.length;i++){
      vis = [].slice.call(document.querySelectorAll(CARD_SEL[i])).filter(function(e){
        var r=e.getBoundingClientRect(); return bigEnough(r) && visibleNow(r);
      });
      if(vis.length) return vis;
    }"""
new = """  var CARD_SEL = ['[data-aweme-id]','[data-e2e="feed-active-video"]','div[data-e2e="feed-item"]',
                  '[data-e2e="recommend-list-item-container"]','[data-e2e="video-detail"]'];
  function cards(){
    var i, j, vis;
    // 0) 抖音新版卡片带 data-aweme-id（视频唯一 id）——最稳，优先
    vis = [].slice.call(document.querySelectorAll('[data-aweme-id]')).filter(function(e){
      var r=e.getBoundingClientRect();
      return r.width>=150 && r.height>=100 && visibleNow(r);
    });
    if(vis.length) return vis;
    // 1) 已知语义选择器（抖音/快手/头条部分版本仍在用）
    for(i=0;i<CARD_SEL.length;i++){
      vis = [].slice.call(document.querySelectorAll(CARD_SEL[i])).filter(function(e){
        var r=e.getBoundingClientRect(); return bigEnough(r) && visibleNow(r);
      });
      if(vis.length) return vis;
    }"""
if s.count(old) != 1:
    print('[FAIL] cards anchor count=%d' % s.count(old)); sys.exit(1)
s = s.replace(old, new)

old2 = """  function cardMeta(c){
    if(c.__mebMeta) return c.__mebMeta;
    var a=c.querySelector('a[href*="/video/"],a[href*="/note/"],a[href*="/short-video/"],a[href*="/explore/"]');
    var title=bestTitle(c) || document.title || '';
    var url;
    if(a) url = abs(a.getAttribute('href'));
    else {
      var ck = coverKey(c);
      url = location.href.split('#')[0] + '#v=' + (ck ? ck : hash(title));
    }
    c.__mebMeta = {title:title, url:url};
    return c.__mebMeta;
  }"""
new2 = """  function cardMeta(c){
    if(c.__mebMeta) return c.__mebMeta;
    var aweme = c.getAttribute('data-aweme-id') || '';
    if(!aweme){
      var host=(c.querySelector('[data-aweme-id]')||{}).getAttribute;
      if(host) aweme = c.querySelector('[data-aweme-id]').getAttribute('data-aweme-id') || '';
    }
    var a=c.querySelector('a[href*="/video/"],a[href*="/note/"],a[href*="/short-video/"],a[href*="/explore/"]');
    var title=bestTitle(c) || document.title || '';
    var url;
    if(aweme)          url = 'https://www.douyin.com/video/' + aweme;   // 真视频链接（身份稳定）
    else if(a)         url = abs(a.getAttribute('href'));
    else {
      var ck = coverKey(c);
      url = location.href.split('#')[0] + '#v=' + (ck ? ck : hash(title));
    }
    c.__mebMeta = {title:title, url:url};
    return c.__mebMeta;
  }"""
if s.count(old2) != 1:
    print('[FAIL] cardMeta anchor count=%d' % s.count(old2)); sys.exit(1)
s = s.replace(old2, new2)
io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
print('[ok] aweme-id based identity')
