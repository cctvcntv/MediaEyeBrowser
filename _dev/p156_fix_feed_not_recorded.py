# -*- coding: utf-8 -*-
"""p156: 修「推荐栏目往下刷不记录了」

原因：上一轮加的「只接受内容页」闸门过严 —— 推荐流/精选页的**页面 URL** 是
`douyin.com/jingxuan`（非内容页），当卡片拿不到 data-aweme-id 时 JS 会退回发页面 URL，
于是这条消息被整条丢弃 → 用户看到「刷了不记录」。

修法：
1) C++ 闸门只拦**明确的非内容页**：/search、/user/、/undefined（这些确实不该当记录）；
   首页/推荐流页一律放行（推荐流本身就是用户要采集的内容流）。
2) JS 侧尽量补出直达链接：卡片没有 data-aweme-id 时，若页面 URL 带 `?modal_id=<id>`
   （详情浮层/推荐单视频播放时就是这种），且该卡片是画面里最大的那块，就用它拼 /video/<id>。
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


# 1) 闸门放宽：只拦明确非内容页
step("""    // 明确的非内容页：搜索 / 个人主页 / 话题页 / 首页
    if (u.find("/search") != std::string::npos) return false;
    if (u.find("/user/") != std::string::npos) return false;
    if (u.find("/undefined") != std::string::npos) return false;
    static const char* paths[] = { "/video/", "/note/", "/article/", "/explore/", "/short-video/",
                                   "/p/", "/watch", "/detail/", "/player/", "/collection/" };
    for (auto p : paths) if (u.find(p) != std::string::npos) return true;
    return false;                                      // 其余（含裸首页）视为非内容页
}""",
     """    // 只拦「明确的非内容页」：搜索页 / 作者页 / undefined。
    // 首页与推荐流页必须放行 —— 推荐流本身就是用户要边刷边采的内容流，
    // 卡片拿不到 video id 时消息里带的就是页面 URL，拦掉就等于「刷了不记录」。
    if (u.find("/search") != std::string::npos) return false;
    if (u.find("/user/") != std::string::npos) return false;
    if (u.find("/undefined") != std::string::npos) return false;
    return true;
}""", '闸门放宽（只拦搜索/作者/undefined）')

# 2) JS：用 ?modal_id= 补直达链接（仅当大画面卡片且自身没有 aweme id）
step("""    var aweme = aweme0;
    if(!aweme){
      var host=(c.querySelector('[data-aweme-id]')||{}).getAttribute;
      if(host) aweme = c.querySelector('[data-aweme-id]').getAttribute('data-aweme-id') || '';
    }""",
     """    var aweme = aweme0;
    if(!aweme){
      var hc = c.querySelector('[data-aweme-id]');
      if(hc) aweme = hc.getAttribute('data-aweme-id') || '';
      if(aweme && !/^\\d{6,}$/.test(aweme)) aweme = '';
    }
    if(!aweme){
      // 详情浮层/单视频播放时，页面 URL 会带 ?modal_id=<视频id>：
      // 只给「画面里最大的那块卡片」用，避免整屏卡片都被并成同一条记录。
      var mm = /[?&]modal_id=(\\d{6,})/.exec(location.href);
      if(mm){
        var rr = c.getBoundingClientRect();
        if(rr.width >= 600) aweme = mm[1];
      }
    }""", 'JS 用 modal_id 补直达链接')

print('done')
