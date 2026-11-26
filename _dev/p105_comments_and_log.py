# -*- coding: utf-8 -*-
"""p105: 评论容器并入当前视频记录 + 采集日志可观测"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()


def rep(old, new, tag):
    global s
    if s.count(old) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new)
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# 1) 评论容器：评论区常挂在视频卡片外面的浮层里，单独抓再并入当前记录
rep("""  function pageBlocks(){""",
    """  function commentBlocks(){
    var out=[];
    var box=document.querySelector('[data-e2e="comment-list"],[class*="comment-list"],[class*="CommentList"],[class*="commentList"]');
    if(!box) return out;
    var nodes=box.querySelectorAll('p,span,div,li,a');
    for(var i=0;i<nodes.length && out.length<40;i++){
      var e=nodes[i]; if(e.offsetParent===null) continue;
      var t=(e.innerText||'').replace(/\\s+/g,' ').trim();
      if(!good(t)) continue;
      t=clip(t,900);
      var h=hash(t); if(seen[h]) continue; seen[h]=1; out.push(t);
    }
    return out;
  }
  function pageBlocks(){""", 'comment container')

# 2) 记录 = 卡片内容 + 评论区内容
rep("""        var c=cs[i], url=cardUrl(c), title=cardTitle(c) || document.title || '';
        var items=cardBlocks(c);""",
    """        var c=cs[i], url=cardUrl(c), title=cardTitle(c) || document.title || '';
        var items=cardBlocks(c).concat(commentBlocks());""", 'merge comments')

# 3) 采集日志：每条记录一行，便于排障与验收
rep("""    if (snap) MobileDebug(("content-snap: " + url).c_str());""",
    """    {
        char dbg[300];
        _snprintf_s(dbg, sizeof(dbg), _TRUNCATE, "content: %s%s blocks=%d url=%.60s",
                    pageTitle.c_str(), "", (int)nBlocks, url.c_str());
        MobileDebug(dbg);
    }
    if (snap) MobileDebug(("content-snap: " + url).c_str());""", 'content log')

# 需要在循环里统计块数
rep("""    size_t it = json.find("\\"items\\":[");
    if (it == std::string::npos) return;
    size_t i = it + 9;""",
    """    size_t it = json.find("\\"items\\":[");
    if (it == std::string::npos) return;
    size_t i = it + 9;
    int nBlocks = 0;""", 'block counter')

rep("""        if (g_streamEnabled) {
            // 信息流启用：同一标题+链接只有一条记录，所有正文/评论持续追加到「全文」
            C.appendContent(plat, pageTitle, url, txt, nullptr);""",
    """        nBlocks++;
        if (g_streamEnabled) {
            // 信息流启用：同一标题+链接只有一条记录，所有正文/评论持续追加到「全文」
            C.appendContent(plat, pageTitle, url, txt, nullptr);""", 'count blocks')

print('done')
