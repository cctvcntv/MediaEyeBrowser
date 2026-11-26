# -*- coding: utf-8 -*-
"""p103: 抖音推荐流「一视频一条记录」+ 全文可读
1) 采集脚本改为按「视频卡片」抓取：标题/链接取卡片自身的（抖音/快手/头条），
   卡片内文字、文字→链接、评论区文本都进该记录全文；无卡片时退回整页采集。
2) 内容入库后节流刷新右栏「实时信息」列表（否则界面一直空白）。
3) 面板「全文」弹层：修正响应体路径（C++ 发的是 {type,data:{id,content}}，
   前端读成了顶层 d.content → 永远停在「加载中」）。
"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
PANEL = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'

s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()

# ---------------- 1) 整体替换采集脚本 ----------------
start = s.find('static const wchar_t* kContentWatchJs = LR"JS((function(){')
end = s.find('})())JS";', start)
if start < 0 or end < 0:
    print('[FAIL] kContentWatchJs anchors'); sys.exit(1)
end += len('})())JS";')

NEW_JS = r'''static const wchar_t* kContentWatchJs = LR"JS((function(){
  if (window.__mebCap) return 'already';
  var seen = {}, timer = null, lastUrl = location.href, sentCount = {};
  function hash(s){ var h=5381; for(var i=0;i<s.length;i++){ h=((h*33)^s.charCodeAt(i))>>>0; } return h+'_'+s.length; }
  function clip(s,n){ s=(s||'').replace(/["\\\r\n\t]+/g,' ').replace(/\s+/g,' ').trim(); return s.length>n?s.slice(0,n):s; }
  function good(t){ if(!t) return false; t=t.replace(/\s+/g,' ').trim();
    if(t.length<4||t.length>1200) return false;
    if(/^(登录|注册|关注|点赞|收藏|分享|评论|回复|更多|展开|收起|查看翻译|复制链接)$/.test(t)) return false;
    return true; }
  function abs(u){ try{ return new URL(u, location.href).href; }catch(e){ return ''; } }
  function post(cmd,title,url,items){
    if(!(window.chrome && chrome.webview)) return;
    try{
      var clean = [];
      for(var i=0;i<items.length;i++){ var x=clip(items[i],900); if(x.length>=4) clean.push(x); }
      if(!clean.length) return;
      chrome.webview.postMessage(JSON.stringify({cmd:cmd, title:clip(title,120), url:clip(url,300), items:clean}));
    }catch(e){}
  }
  // 视频卡片选择器：抖音推荐流/详情、快手、头条、通用 article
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
      var t=(e.innerText||'').replace(/\s+/g,' ').trim();
      if(t.length>=4) return t;
    }
    var best='', nodes=c.querySelectorAll('p,span,div,h1,h2,h3');
    for(var j=0;j<nodes.length;j++){ var n=nodes[j]; if(!n.offsetParent) continue;
      var x=(n.innerText||'').replace(/\s+/g,' ').trim();
      if(x.length>best.length && x.length<=300 && good(x)) best=x; }
    return best;
  }
  function cardBlocks(c){
    var out=[], nodes=c.querySelectorAll('p,span,div,a,li,h1,h2,h3,h4,em,strong,img');
    for(var i=0;i<nodes.length;i++){
      var e=nodes[i]; if(e.offsetParent===null) continue;
      var t = (e.tagName==='IMG') ? (e.getAttribute('alt')||'') : (e.innerText||'');
      t = t.replace(/\s+/g,' ').trim();
      if(!good(t)) continue;
      t=clip(t,900);
      var h=hash(t); if(seen[h]) continue; seen[h]=1; out.push(t);
      if(out.length>=70) break;
    }
    var as=c.querySelectorAll('a[href]');
    for(var j=0;j<as.length && out.length<90;j++){
      var a=as[j], tt=(a.innerText||'').replace(/\s+/g,' ').trim();
      if(tt.length<2) continue;
      var href=abs(a.getAttribute('href'));
      if(!href || href.indexOf('javascript')===0) continue;
      var line=clip(tt,80)+' -> '+href;
      var hh=hash(line); if(seen[hh]) continue; seen[hh]=1; out.push(line);
    }
    return out;
  }
  function pageBlocks(){
    var out=[], nodes=document.querySelectorAll('p,span,div,a,li,h1,h2,h3,h4,em,strong');
    for(var i=0;i<nodes.length;i++){
      var e=nodes[i]; if(!e.offsetParent) continue;
      var t=(e.innerText||'').replace(/\s+/g,' ').trim();
      if(!good(t)) continue;
      t=clip(t,900);
      var h=hash(t); if(seen[h]) continue; seen[h]=1; out.push(t);
      if(out.length>=40) break;
    }
    return out;
  }
  function grab(snap){
    var cs = cards();
    if(cs.length){                                  // 一视频一条记录
      for(var i=0;i<cs.length;i++){
        var c=cs[i], url=cardUrl(c), title=cardTitle(c) || document.title || '';
        var items=cardBlocks(c);
        if(!items.length) continue;
        post('content_inc', title, url || location.href, items);
      }
      return;
    }
    var items=pageBlocks();                         // 回退：整页一条
    if(items.length) post(snap?'content_snap':'content_inc', document.title||'', location.href, items);
  }
  window.__mebCap = 1;
  grab(true);
  var mo = new MutationObserver(function(){ if(timer) return;
    timer = setTimeout(function(){ timer=null;
      if(location.href!==lastUrl){ lastUrl=location.href; seen={}; sentCount={}; grab(true); }
      else grab(false); }, 900); });
  try{ mo.observe(document.body, {childList:true, subtree:true, characterData:true}); }catch(e){}
  window.addEventListener('scroll', function(){ if(timer) return;
    timer=setTimeout(function(){ timer=null; grab(false); }, 700); }, {passive:true});
  window.addEventListener('click', function(){ if(timer) return;
    timer=setTimeout(function(){ timer=null; grab(false); }, 500); }, true);
  return 'ok';
})())JS";'''

s = s[:start] + NEW_JS + s[end:]
io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
print('[ok] content watcher: per-video cards')


def rep(old, new, tag):
    global s
    if s.count(old) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new)
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# ---------------- 2) 允许短评论文本进全文 ----------------
rep("""        i++;
        if (txt.size() < 12) continue;
        if (IsJunkTitle(txt)) continue;                       // 广告/噪声块丢弃（AI 过滤同样作用到全文字段）""",
    """        i++;
        if (txt.size() < 4) continue;                         // 评论常在 4~12 字，别把评论区整段过滤掉
        if (IsJunkTitle(txt)) continue;                       // 广告/噪声块丢弃（AI 过滤同样作用到全文字段）""",
    'RbOnContent min length')

# ---------------- 3) 入库后节流刷新右栏 ----------------
rep("""    if (snap) MobileDebug(("content-snap: " + url).c_str());
}""",
    """    if (snap) MobileDebug(("content-snap: " + url).c_str());
    {   // 有内容进来就刷新右栏「实时信息」（1s 节流：评论滚动时避免刷屏闪烁）
        static DWORD s_lastStreamPush = 0;
        DWORD nowTick = GetTickCount();
        if (nowTick - s_lastStreamPush >= 1000) {
            s_lastStreamPush = nowTick;
            PostMessageW(g_hwnd, WM_APP_STREAM_UPDATE, 0, 0);
        }
    }
}""", 'stream refresh after content')

# ---------------- 4) 面板全文弹层：读 data.content ----------------
p = io.open(PANEL, 'r', encoding='utf-8', newline='').read()
old_js = """      if (typeof d.content === 'string' && d.id !== undefined && d.alerts === undefined && d.stream === undefined) {
        cur = d.content || '';
        document.getElementById('fullBody').textContent = cur || '（暂无全文：该条目还没有累积正文，浏览页面或滚动评论区后会自动补齐）';
        document.getElementById('fullMeta').textContent += ' · ' + cur.length + ' 字';
      }"""
new_js = """      // C++ 侧 SendPanel("post_full", {id, content}) 发的是 {type, data:{...}}；
      // 老代码读顶层 d.content → 永远对不上，弹层就停在「加载中」。
      var pl = (d && d.data && typeof d.data === 'object') ? d.data : d;
      if (typeof pl.content === 'string' && pl.id !== undefined && pl.alerts === undefined && pl.stream === undefined) {
        cur = pl.content || '';
        var body = document.getElementById('fullBody');
        if (body) body.textContent = cur || '（暂无全文：该条目还没有累积正文，浏览页面或滚动评论区后会自动补齐）';
        var meta = document.getElementById('fullMeta');
        if (meta) {
          var stamp = meta.textContent.replace(/ · \\d+ 字$/, '');
          meta.textContent = stamp + ' · ' + cur.length + ' 字';
        }
      }"""
if p.count(old_js) != 1:
    print('[FAIL] panel full handler count=%d' % p.count(old_js)); sys.exit(1)
io.open(PANEL, 'w', encoding='utf-8', newline='').write(p.replace(old_js, new_js))
print('[ok] panel post_full payload path')

# 缓存键 bump
rep("panel/panel.html?v=20261106a", "panel/panel.html?v=20261106b", 'cache key')
print('done')
