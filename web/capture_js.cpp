// 由 main.cpp 搬出（p192）：纯字面量，零依赖
#include "capture_js.h"

const wchar_t* const kContentWatchJs = LR"JS((function(){
  if (window.__mebCap) return 'already';
  var seen = {}, timer = null, lastUrl = location.href, sentCount = {}, lastSig = '';
  function hash(s){ var h=5381; for(var i=0;i<s.length;i++){ h=((h*33)^s.charCodeAt(i))>>>0; } return h+'_'+s.length; }
  function clip(s,n){ s=(s||'').replace(/["\\\r\n\t]+/g,' ').replace(/\s+/g,' ').trim(); return s.length>n?s.slice(0,n):s; }
  function good(t){ if(!t) return false; t=t.replace(/\s+/g,' ').trim();
    if(t.length<4||t.length>1200) return false;
    if(/^(登录|注册|关注|点赞|收藏|分享|评论|回复|更多|展开|收起|查看翻译|复制链接)$/.test(t)) return false;
    // 播放进度/时长噪声：纯时间、"时长+播放量"、"…00:05 / 03:13"
    if(/^\d{1,2}:\d{2}(:\d{2})?(\s*\/\s*\d{1,2}:\d{2}(:\d{2})?)?$/.test(t)) return false;
    if(/^\d{1,2}:\d{2}\s+[\d.]+\s*[万千百]?$/.test(t)) return false;
    if(/\d{1,2}:\d{2}\s*\/\s*\d{1,2}:\d{2}$/.test(t) && t.length<40) return false;
    return true; }
  // 归一化：去掉尾部「00:05 / 03:13」，让同一块的不同进度帧落在同一个 hash 上
  function norm(t){ return t.replace(/\s*\d{1,2}:\d{2}\s*\/\s*\d{1,2}:\d{2}\s*$/,'').replace(/\s+/g,' ').trim(); }
  function abs(u){ try{ return new URL(u, location.href).href; }catch(e){ return ''; } }
  function post(cmd,title,url,items){
    if(!(window.chrome && chrome.webview)) return;
    try{
      var clean = [];
      for(var i=0;i<items.length;i++){ var x=clip(items[i],900); if(x.length>=4) clean.push(x); }
      if(!clean.length) return;
      chrome.webview.postMessage(JSON.stringify({cmd:cmd, tab:(window.__MEB_TAB||0), title:clip(title,120), url:clip(url,300), items:clean}));
    }catch(e){}
  }
  // ---- 卡片识别（结构优先，不依赖站点 class/href：抖音用哈希 class 且卡片无 <a>）----
  function bigEnough(r){ return r.width>=180 && r.height>=150; }
  function visibleNow(r){ return r.bottom>60 && r.top<innerHeight; }
  var CARD_SEL = ['[data-aweme-id]','[data-e2e="feed-active-video"]','div[data-e2e="feed-item"]',
                  '[data-e2e="recommend-list-item-container"]','[data-e2e="video-detail"]'];
)JS"
    LR"JS(  // 搜索结果页专用：结果卡是 <li>/<div>，里面带 a[href*="/video/"]，但没有 data-aweme-id。
  // 以视频链接为锚向上找「卡片级容器」，否则整页会被当成一张卡（title=导航文字）。
  function searchCards(){
    var isSearch = location.pathname.indexOf('/search') >= 0;
    var links = [].slice.call(document.querySelectorAll('a[href*="/video/"]'));
    if(links.length < 3){
      // 抖音搜索结果/瀑布流卡片：class 全是哈希、多数无 <a>、无 data-e2e、封面走背景图。
      // 判据放宽为「卡尺寸 + 视口内 + 有标题样文字 + 含时长/点赞量特征」，按标题去重（不依赖 class）。
      var all2 = document.querySelectorAll('div,li,article'), cs = [], seenT = [];
      for(var a2=0; a2<all2.length; a2++){
        var e2 = all2[a2], r2 = e2.getBoundingClientRect();
        if(r2.width < 120 || r2.width > 800 || r2.height < 100 || r2.height > 700) continue;
        if(r2.top > innerHeight + 100 || r2.bottom < 60) continue;
        if(!e2.offsetParent) continue;
        var tx = (e2.innerText || '').trim();
        if(tx.length < 8) continue;
        // 卡片特征：有时长 或 点赞/播放量，否则容易把导航/页脚也当卡片
        if(!/\d{1,2}:\d{2}/.test(tx) && !/[0-9.]+\s*[万亿]/.test(tx)) continue;
        // 标题：取最长的一行（去掉时长/点赞这类短行）
        var lines = tx.split('\n'), pick = '';
        for(var L=0; L<lines.length; L++){
          var ln = lines[L].replace(/\s+/g,' ').trim();
          if(ln.length < 8) continue;
          if(/^[0-9:./\-\s]+$/.test(ln)) continue;
          if(/^@/.test(ln)) continue;
          if(ln.length > pick.length) pick = ln;
        }
        if(!pick) continue;
        var nk = pick.slice(0, 40);
        if(seenT.indexOf(nk) >= 0) continue;
        seenT.push(nk);
        cs.push(e2);
        if(cs.length >= 20) break;
      }
      return cs.length ? cs : null;
    }
    var out = [], seenEl = [];
    for(var i=0;i<links.length;i++){
      var p = links[i], hops = 0, ok = null;
      while(p && hops < 7){
        var r = p.getBoundingClientRect();
        if(r.width >= 180 && r.height >= 120){ ok = p; break; }
        p = p.parentElement; hops++;
      }
      if(!ok) continue;
      var rr = ok.getBoundingClientRect();
      if(rr.bottom < -200 || rr.top > innerHeight + 200) continue;      // 屏幕外跳过
      if(seenEl.indexOf(ok) >= 0) continue;
      // 卡片里文字太少（纯封面）就再上一层
      if(((ok.innerText||'').trim()).length < 8 && ok.parentElement){
        ok = ok.parentElement;
        if(seenEl.indexOf(ok) >= 0) continue;
      }
      seenEl.push(ok); out.push(ok);
      if(out.length >= 12) break;
    }
    return out.length ? out : null;
  }
  function cards(){
    var i, j, vis;
    // 0) 搜索结果页优先（否则整页会被当成一张卡）
    var sc = searchCards();
    if(sc) return sc;
    // 0) 抖音新版卡片带 data-aweme-id（视频唯一 id）——最稳，优先
    vis = [].slice.call(document.querySelectorAll('[data-aweme-id]')).filter(function(e){
      var r=e.getBoundingClientRect();
      // 上下各放宽 200px：快速下滑时「刚划过去的视频」也能采到（此前严格要求完全在视口内，漏采严重）
      return r.width>=150 && r.height>=100 && r.bottom>-200 && r.top<innerHeight+200;
    });
    if(vis.length) return vis;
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
  function bestTitle(c){
    var sels = ['[data-e2e="video-desc"]','[data-e2e="desc"]','[data-e2e="detail-video-desc"]','h1','h3'];
    for(var i=0;i<sels.length;i++){
      var e=c.querySelector(sels[i]);
      if(!e || !e.offsetParent) continue;
      var t=(e.innerText||'').replace(/\s+/g,' ').trim();
      if(t.length>=4) return t.slice(0,120);
    }
    // 卡片被 SPA 重建时会先渲染短行（时长/作者）→ 取「最稳定的一行」：
    // 先按「含话题标签」优先、再按长度取最长行（描述行几乎总是卡片里最长的那行）
    var txt=(c.innerText||'').trim();
    var lines=txt.split('\n'), best='', tagged='';
    var skip=/^(\d{1,2}:\d{2}(:\d{2})?|[\d.]+\s*[万千百]?|@[^·]{0,24}|@[^·]{0,24} · .{0,12}|\S{1,3})$/;
    for(var j=0;j<lines.length;j++){
      var ln=lines[j].replace(/\s+/g,' ').replace(/^\d{1,2}:\d{2}\s+[\d.]+\s*[万千百]?\s*/, '').trim();
      if(ln.length<8 || skip.test(ln)) continue;
      if(ln.indexOf('#')>=0 && ln.length>tagged.length) tagged=ln;
      if(ln.length>best.length) best=ln;
    }
    var pick = tagged || best;
    if(pick) return pick.slice(0,120);
    var one=txt.replace(/\s+/g,' ').trim();
    return one.length>=8 ? one.slice(0,120) : '';
  }
  // 卡片身份：优先视频链接 → 其次封面图（去签名参数后很稳定）→ 最后描述行指纹
  function coverKey(c){
    var img=c.querySelector('img[src*="douyinpic"],img[src*="p3-"],img[src*="p9-"],img[src]');
    if(!img) return '';
    var src=img.getAttribute('src')||'';
    if(src.length<20) return '';
    return hash(src.split('?')[0]);
  }
  function cardMeta(c){
    // 抖音网格滚动时会复用 DOM 节点：缓存必须绑定 data-aweme-id，否则新视频会沿用上一个视频的 url 被合并成一条
    var aweme0 = c.getAttribute('data-aweme-id') || '';
    // 有些卡片属性值是字符串 "undefined" / 空 / 非数字 → 不能当视频 id（否则拼出 /video/undefined）
    if(!/^\d{6,}$/.test(aweme0)) aweme0 = '';
    if(c.__mebMeta && c.__mebKey === aweme0) return c.__mebMeta;
    var aweme = aweme0;
    if(!aweme){
      var hc = c.querySelector('[data-aweme-id]');
      if(hc) aweme = hc.getAttribute('data-aweme-id') || '';
      if(aweme && !/^\d{6,}$/.test(aweme)) aweme = '';
    }
    if(!aweme){
      // 详情浮层/单视频播放时，页面 URL 会带 ?modal_id=<视频id>：
      // 只给「画面里最大的那块卡片」用，避免整屏卡片都被并成同一条记录。
      var mm = /[?&]modal_id=(\d{6,})/.exec(location.href);
      if(mm){
        var rr = c.getBoundingClientRect();
        if(rr.width >= 600) aweme = mm[1];
      }
    }
    // 带 xsec_token 的锚点优先（小红书/微博这类"裸 id 打不开"的站点，token 就在 href 里）
    var a=c.querySelector('a[href*="xsec_token"]') ||
          c.querySelector('a[href*="/explore/"],a[href*="/video/"],a[href*="/note/"],a[href*="/short-video/"],a[href*="/status/"],a[href*="/question/"],a[href*="/article/"]');
    var title=bestTitle(c) || '';
    // 进度/时长/纯数字行不是标题（"00:01 / 02:00"）→ 置空，交给正文首块兜底
    if(/^[\d\s:/.\-]*\d\s*[:/]\s*\d[\d\s:/.]*$/.test(title)) title='';
    if(!title) title = document.title || '';
    var url;
    if(aweme)          url = 'https://www.douyin.com/video/' + aweme;   // 真视频链接（身份稳定）
    else if(a)         url = abs(a.getAttribute('href'));
    else if(location.pathname.indexOf('/search') >= 0){
      // 搜索结果卡拿不到视频 id / 链接：url 留空 → 入库后点标题「按标题搜索该平台」，
      // 而不是把搜索页 URL 当链接（那样点开会和标题对不上，且会被内容页闸门整条丢掉）。
      url = '';
    }
    else {
      var ck = coverKey(c);
      url = location.href.split('#')[0] + '#v=' + (ck ? ck : hash(title));
    }
    c.__mebMeta = {title:title, url:url};
    c.__mebKey = aweme;
    return c.__mebMeta;
  }
)JS"
    LR"JS(  function cardBlocks(c){
    var out=[], nodes=c.querySelectorAll('p,span,div,a,li,h1,h2,h3,h4,em,strong,img');
    for(var i=0;i<nodes.length;i++){
      var e=nodes[i]; if(e.offsetParent===null) continue;
      var t = (e.tagName==='IMG') ? (e.getAttribute('alt')||'') : (e.innerText||'');
      t = t.replace(/\s+/g,' ').trim();
      if(!good(t)) continue;
      t=clip(t,900);
      var key=norm(t), h=hash(key); if(seen[h]) continue; seen[h]=1; out.push(key);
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
  function commentBlocks(){
    var out=[];
    var box=document.querySelector('[data-e2e="comment-list"],[class*="comment-list"],[class*="CommentList"],[class*="commentList"]');
    if(!box) return out;
    var nodes=box.querySelectorAll('p,span,div,li,a');
    for(var i=0;i<nodes.length && out.length<40;i++){
      var e=nodes[i]; if(e.offsetParent===null) continue;
      var t=(e.innerText||'').replace(/\s+/g,' ').trim();
      if(!good(t)) continue;
      t=clip(t,900);
      var h=hash(t); if(seen[h]) continue; seen[h]=1; out.push(t);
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
    window.__mebGrab = (window.__mebGrab||0) + 1;
    var cs;
    try { cs = cards(); } catch(e) { window.__mebErr = 'cards:'+e.message; return; }
    window.__mebCards = cs ? cs.length : 0;
    // 可见卡片集合一变（滚到新媒体）就重置去重：否则「曾经发过的文本」会被永久挡住，
    // 表现为清空列表后 / 换一批视频后大面积漏采。
    var sig = '';
    for(var si=0; si<cs.length; si++){
      var idk = cs[si].getAttribute('data-aweme-id');
      if(!idk){ var tx0 = (cs[si].innerText||'').replace(/\s+/g,' ').trim(); idk = tx0.slice(0, 28); }
      sig += idk + ',';
    }
    if(sig !== lastSig){ lastSig = sig; seen = {}; }
    if(cs.length){                                  // 一视频一条记录
      for(var i=0;i<cs.length;i++){
        var meta=cardMeta(cs[i]), c=cs[i];
        var url=meta.url, title=meta.title || document.title || '';
        var items=cardBlocks(c).concat(commentBlocks());
        if(!items.length) continue;
        // 注意：url 为空表示「没有直达链接」（搜索页卡片），必须原样传空，
        // 早期回填 location.href 会把搜索页 URL 当链接，被内容页闸门整条丢弃。
        post('content_inc', title, url, items);
      }
      return;
    }
    var items=pageBlocks();                         // 回退：整页一条
    if(items.length) post(snap?'content_snap':'content_inc', document.title||'', location.href, items);
  }
  window.__mebCap = 1;
  // 清空列表后由应用调用：重置页内去重状态并立即重抓当前可见内容
  window.__mebReset = function(){
    try { seen={}; sentCount={}; lastUrl=''; grab(true); return 'ok'; } catch(e){ return 'err'; }
  };
  var __grabRaw = grab;
  grab = function(snap){
    try { __grabRaw(snap); }
    catch(e){
      try{ if(window.chrome && chrome.webview)
        chrome.webview.postMessage(JSON.stringify({cmd:'content_err', msg:String((e&&e.message)||e).slice(0,300)})); }catch(e2){}
    }
  };
  grab(true);
  var mo = new MutationObserver(function(){ if(timer) return;
    timer = setTimeout(function(){ timer=null;
      if(location.href!==lastUrl){ lastUrl=location.href; seen={}; sentCount={}; grab(true); }
      else grab(false); }, 900); });
  try{ mo.observe(document.body, {childList:true, subtree:true, characterData:true}); }catch(e){}
  window.addEventListener('scroll', function(){ if(timer) return;
    timer=setTimeout(function(){ timer=null; grab(false); }, 700); }, {passive:true});
  // 关键：CDP/自动刷屏滚的是页面内部容器，scroll 事件不冒泡但会走捕获阶段 →
  // 在 document 上捕获，任何元素的滚动都能触发抓取。
  document.addEventListener('scroll', function(){ if(timer) return;
    timer=setTimeout(function(){ timer=null; grab(false); }, 600); }, {passive:true, capture:true});
  // 兜底轮询：虚拟列表可能既不派发 scroll 也不改 DOM，用「最大 scrollTop 变化」判定
  var __lastSig = -1;
  setInterval(function(){
    try{
      var m = 0, d = document.scrollingElement || document.documentElement;
      if(d && d.scrollTop > m) m = d.scrollTop;
      var all = document.querySelectorAll('div,main,section,article');
      for(var i=0;i<all.length;i++){ var e=all[i];
        if(e.scrollHeight > e.clientHeight + 100 && e.scrollTop > m) m = e.scrollTop; }
      m = Math.round(m);
      if(__lastSig >= 0 && m !== __lastSig && !timer){
        timer = setTimeout(function(){ timer=null; grab(false); }, 500);
      }
      __lastSig = m;
    }catch(e){}
  }, 1500);
  window.addEventListener('click', function(){ if(timer) return;
    timer=setTimeout(function(){ timer=null; grab(false); }, 500); }, true);
  return 'ok';
})())JS";
