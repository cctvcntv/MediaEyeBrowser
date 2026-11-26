# -*- coding: utf-8 -*-
"""p138: #3b 抖音刷 7~8 条只入库 3 条
两个原因：
1) 网格滚动的 DOM 节点会被复用，而 cardMeta 用「元素」缓存 __mebMeta → 新视频沿用旧视频的 url，被合并成一条；
2) 卡片必须「完全在视口内」才采集，快速下滑时大量视频一闪而过被漏掉。
改法：缓存按 data-aweme-id 失效；采集范围上下各放宽 200px。
"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()


def step(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# 1) 卡片缓存按 aweme-id 失效（DOM 节点复用）
step("""  function cardMeta(c){
    if(c.__mebMeta) return c.__mebMeta;
    var aweme = c.getAttribute('data-aweme-id') || '';""",
     """  function cardMeta(c){
    // 抖音网格滚动时会复用 DOM 节点：缓存必须绑定 data-aweme-id，否则新视频会沿用上一个视频的 url 被合并成一条
    var aweme0 = c.getAttribute('data-aweme-id') || '';
    if(c.__mebMeta && c.__mebKey === aweme0) return c.__mebMeta;
    var aweme = aweme0;""", '#3b-1 缓存按视频 id 失效')

step("""    c.__mebMeta = {title:title, url:url};
    return c.__mebMeta;""",
     """    c.__mebMeta = {title:title, url:url};
    c.__mebKey = aweme;
    return c.__mebMeta;""", '#3b-2 记录缓存键')

# 2) 采集范围上下各放宽 200px
step("""    vis = [].slice.call(document.querySelectorAll('[data-aweme-id]')).filter(function(e){
      var r=e.getBoundingClientRect();
      return r.width>=150 && r.height>=100 && visibleNow(r);
    });""",
     """    vis = [].slice.call(document.querySelectorAll('[data-aweme-id]')).filter(function(e){
      var r=e.getBoundingClientRect();
      // 上下各放宽 200px：快速下滑时「刚划过去的视频」也能采到（此前严格要求完全在视口内，漏采严重）
      return r.width>=150 && r.height>=100 && r.bottom>-200 && r.top<innerHeight+200;
    });""", '#3b-3 采集范围放宽')

print('done part3')
