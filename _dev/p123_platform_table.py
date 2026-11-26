# -*- coding: utf-8 -*-
"""p123: 平台识别统一表
问题：1) 地址栏直接输网址进来的标签 platform 为空 → 采集记录平台显示「通用」；
      2) PlatformFromUrl 只认 15 个域名，其余直接返回裸域名（头条偶发走不到）；
      3) PlatGuess 用子串匹配 + 顺序不当（tieba.baidu.com 会被 baidu.com 先命中）。
做法：一张 {域名, 平台id, 中文名} 规范表（含 40+ 知名站点），
      按「最长后缀」匹配；未知站点一律 generic；PlatZh 由同一张表生成。
"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()

NEW_BLOCK = r'''// ==================== 平台识别（域名 → 平台 id / 中文名） ====================
// 一张表管到底：新增站点只在这里加一行（越具体的子域写在前面也无所谓，按最长后缀匹配）。
struct PlatformDef {
    const char* domain;   // 域名后缀（不含前导点）
    const char* id;       // 平台 id（落库/传参用）
    const wchar_t* zh;    // 中文名（列表显示用）
};
static const PlatformDef kPlatformDefs[] = {
    // ---- 短视频 / 社交 ----
    { "douyin.com",       "douyin",      L"抖音" },
    { "iesdouyin.com",    "douyin",      L"抖音" },
    { "ixigua.com",       "xigua",       L"西瓜视频" },
    { "tiktok.com",       "tiktok",      L"TikTok" },
    { "kuaishou.com",     "kuaishou",    L"快手" },
    { "gifshow.com",      "kuaishou",    L"快手" },
    { "xiaohongshu.com",  "xiaohongshu", L"小红书" },
    { "xhslink.com",      "xiaohongshu", L"小红书" },
    { "bilibili.com",     "bilibili",    L"B站" },
    { "b23.tv",           "bilibili",    L"B站" },
    { "weibo.com",        "weibo",       L"微博" },
    { "weibo.cn",         "weibo",       L"微博" },
    { "zhihu.com",        "zhihu",       L"知乎" },
    { "douban.com",       "douban",      L"豆瓣" },
    { "tieba.baidu.com",  "tieba",       L"贴吧" },
    { "mp.weixin.qq.com", "weixin",      L"微信公众号" },
    { "jianshu.com",      "jianshu",     L"简书" },
    { "maimai.cn",        "maimai",      L"脉脉" },
    { "zhipin.com",       "boss",        L"BOSS直聘" },
    { "t.me",             "telegram",    L"Telegram" },
    { "telegram.org",     "telegram",    L"Telegram" },
    { "twitter.com",      "x",           L"X（推特）" },
    { "x.com",            "x",           L"X（推特）" },
    { "facebook.com",     "facebook",    L"Facebook" },
    { "instagram.com",    "instagram",   L"Instagram" },
    { "reddit.com",       "reddit",      L"Reddit" },
    { "youtube.com",      "youtube",     L"YouTube" },
    { "youtu.be",         "youtube",     L"YouTube" },
    // ---- 新闻 / 资讯 ----
    { "toutiao.com",      "toutiao",     L"头条" },
    { "baidu.com",        "baidu",       L"百度" },
    { "news.cn",          "xinhua",      L"新华网" },
    { "xinhuanet.com",    "xinhua",      L"新华网" },
    { "people.com.cn",    "people",      L"人民网" },
    { "cctv.com",         "cctv",        L"央视网" },
    { "cctv.cn",          "cctv",        L"央视网" },
    { "chinanews.com",    "chinanews",   L"中国新闻网" },
    { "cnr.cn",           "cnr",         L"央广网" },
    { "gmw.cn",           "gmw",         L"光明网" },
    { "cyol.com",         "cyol",        L"中青网" },
    { "ifeng.com",        "ifeng",       L"凤凰网" },
    { "thepaper.cn",      "thepaper",    L"澎湃新闻" },
    { "jiemian.com",      "jiemian",     L"界面新闻" },
    { "caixin.com",       "caixin",      L"财新网" },
    { "huanqiu.com",      "huanqiu",     L"环球网" },
    { "guancha.cn",       "guancha",     L"观察者网" },
    { "81.cn",            "mil81",       L"中国军网" },
    { "163.com",          "netease",     L"网易" },
    { "sina.com.cn",      "sina",        L"新浪" },
    { "sina.cn",          "sina",        L"新浪" },
    { "sohu.com",         "sohu",        L"搜狐" },
    { "qq.com",           "qq",          L"腾讯网" },
    { "36kr.com",         "kr36",        L"36氪" },
    { "huxiu.com",        "huxiu",       L"虎嗅" },
    { "tmtpost.com",      "tmtpost",     L"钛媒体" },
    // ---- 财经 / 汽车 / 数码 / 社区 ----
    { "eastmoney.com",    "eastmoney",   L"东方财富" },
    { "xueqiu.com",       "xueqiu",      L"雪球" },
    { "dongchedi.com",    "dongchedi",   L"懂车帝" },
    { "autohome.com.cn",  "autohome",    L"汽车之家" },
    { "hupu.com",         "hupu",        L"虎扑" },
    { "smzdm.com",        "smzdm",       L"什么值得买" },
    { "douyu.com",        "douyu",       L"斗鱼" },
    { "huya.com",         "huya",        L"虎牙" },
    { "taobao.com",       "taobao",      L"淘宝" },
    { "tmall.com",        "tmall",       L"天猫" },
    { "jd.com",           "jd",          L"京东" },
    { "pinduoduo.com",    "pdd",         L"拼多多" },
    { "goofish.com",      "xianyu",      L"闲鱼" },
    { "dewu.com",         "dewu",        L"得物" },
    { "csdn.net",         "csdn",        L"CSDN" },
    { "cnblogs.com",      "cnblogs",     L"博客园" },
    { "juejin.cn",        "juejin",      L"掘金" },
    { "github.com",       "github",      L"GitHub" },
};

// 平台 id → 中文名
static std::wstring PlatZh(const std::string& p) {
    if (p.empty() || p == "generic") return L"通用";
    for (auto& d : kPlatformDefs) {
        if (p == d.id) return d.zh;
    }
    return u8to16(p);   // 未登记的自定义站点：原样显示域名
}

// URL → 平台 id：按「最长域名后缀」匹配；未知站点一律 generic
static std::string PlatformFromUrl(const std::string& url) {
    std::string host = url;
    size_t q = host.find("://");
    if (q != std::string::npos) host = host.substr(q + 3);
    q = host.find_first_of("/?#");
    if (q != std::string::npos) host = host.substr(0, q);
    q = host.find('@');                       // 去掉 user:pass@
    if (q != std::string::npos) host = host.substr(q + 1);
    q = host.find(':');                       // 去掉端口
    if (q != std::string::npos) host = host.substr(0, q);
    for (auto& c : host) c = (char)tolower((unsigned char)c);
    if (host.rfind("www.", 0) == 0) host = host.substr(4);   // 归一化，便于后缀比对
    if (host.empty()) return "generic";

    const char* bestId = nullptr;
    size_t bestLen = 0;
    for (auto& d : kPlatformDefs) {
        std::string dom = d.domain;
        bool hit = (host == dom) ||
                   (host.size() > dom.size() &&
                    host.compare(host.size() - dom.size() - 1, dom.size() + 1, "." + dom) == 0);
        if (hit && dom.size() > bestLen) { bestLen = dom.size(); bestId = d.id; }
    }
    return bestId ? std::string(bestId) : "generic";
}

// 收藏导入用：URL → 平台 id（未知返回空串，保持原有"无归属"语义）
static std::string PlatGuess(const std::string& url) {
    std::string p = PlatformFromUrl(url);
    return (p == "generic") ? std::string() : p;
}
'''

# 用新块替换旧的三段实现
start = s.find('static std::string PlatformFromUrl(const std::string& url) {')
end = s.find('static void LlmAskAsync(int kind, int id, const std::string& sys, const std::string& user);')
if start < 0 or end < 0 or end < start:
    print('[FAIL] anchors not found'); sys.exit(1)
# 旧块里还夹着别的函数吗？确认区间内只含 PlatformFromUrl / PlatGuess / PlatZh
seg = s[start:end]
for fn in ('PlatformFromUrl', 'PlatGuess', 'PlatZh'):
    if seg.count('static std::string ' + fn) + seg.count('static std::wstring ' + fn) == 0:
        print('[WARN] %s not inside replaced range' % fn)
s = s[:start] + NEW_BLOCK + '\n' + s[end:]
io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
print('[ok] unified platform table (%d domains)' % NEW_BLOCK.count('{ "'))
