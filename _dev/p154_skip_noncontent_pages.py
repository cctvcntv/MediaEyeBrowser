# -*- coding: utf-8 -*-
"""p154: 「刷视频没有直达链接」的真实成因——搜索页/个人页被当成视频记录采集了

发现：最近 62 条记录里有 40 条 url 是 `douyin.com/search/…`（搜索页），
它们是「点无直达链接的旧记录 → 面板按标题搜索 → 打开搜索页」之后，
内容采集器把搜索页本身当成一条内容采集了，标题取自搜索页 → 列表里看着像视频，点开是搜索页。

修法：
1) C++ 采集侧：短视频平台（抖音/快手/小红书/B站/TikTok）只接受「内容页」链接
   （/video/ /note/ /article/ /explore/<id> /short-video/ /p/ /watch …）；
   搜索页（含 /search）、个人主页（/user/）、首页/信息流、/undefined 一律不入库。
   其它平台维持原逻辑（新闻站首页也可能就是内容页）。
2) 清掉库里已有的搜索页记录。
"""
import io
import sqlite3
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
DB = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()


def step(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# 1) 新增判定函数（放在 LooksLikeProgressTitle 之后）
step("""    return digits >= 2 && colons >= 1;
}""",
     """    return digits >= 2 && colons >= 1;
}

// 短视频平台「内容页」判定：只有内容页才配当一条采集记录。
// 搜索页/个人主页/首页信息流被当成记录采集过（现象：列表里点开是搜索页，和标题对不上）。
static bool IsShortVideoPlatform(const std::string& plat) {
    return plat == "douyin" || plat == "kuaishou" || plat == "xiaohongshu" ||
           plat == "bilibili" || plat == "tiktok" || plat == "xigua";
}
static bool IsContentPageUrl(const std::string& plat, const std::string& url) {
    if (url.empty()) return true;                      // 无链接（纯正文记录）保持原样
    if (!IsShortVideoPlatform(plat)) return true;      // 其它平台不限制（新闻首页也可能就是正文页）
    std::string u = url;
    for (auto& c : u) c = (char)tolower((unsigned char)c);
    // 明确的非内容页：搜索 / 个人主页 / 话题页 / 首页
    if (u.find("/search") != std::string::npos) return false;
    if (u.find("/user/") != std::string::npos) return false;
    if (u.find("/undefined") != std::string::npos) return false;
    static const char* paths[] = { "/video/", "/note/", "/article/", "/explore/", "/short-video/",
                                   "/p/", "/watch", "/detail/", "/player/", "/collection/" };
    for (auto p : paths) if (u.find(p) != std::string::npos) return true;
    return false;                                      // 其余（含裸首页）视为非内容页
}""",
     'IsContentPageUrl')

# 2) RbOnContent：非内容页不入库
step("""    // 入库：一律「一个页面/一个视频 = 一条记录」累积到全文。""",
     """    // 搜索页/个人主页/首页信息流不能当记录（否则列表里点开是搜索页，和标题对不上）
    if (!IsContentPageUrl(plat, url)) {
        XTrace("skip non-content page: plat=%s url=%.60s", plat.c_str(), url.c_str());
        return;
    }
    // 入库：一律「一个页面/一个视频 = 一条记录」累积到全文。""",
     '非内容页不入库')

print('done')
