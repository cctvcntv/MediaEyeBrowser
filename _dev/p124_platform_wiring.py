# -*- coding: utf-8 -*-
"""p124: 平台识别三处接线
1) 采集时标签 platform 为空（地址栏直接输网址）→ 用 URL 反查平台，不再一律「通用」
2) core.cpp platformHomeUrl：补全新平台首页（任务中心开标签用）
3) 面板 PLATS：补全新平台名称/配色（筛选、任务、预警下拉）
"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
CORE = r'D:\AIbrower\MediaEyeBrowser\core.cpp'
PANEL = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'


def rep(path, old, new, tag):
    s = io.open(path, 'r', encoding='utf-8', newline='').read()
    if s.count(old) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    io.open(path, 'w', encoding='utf-8', newline='').write(s.replace(old, new))
    print('[ok] %s' % tag)


# 1) 采集侧：标签没有平台标记时按 URL 判定
rep(MAIN, """    std::string plat = t ? t->platform : "";""",
    """    std::string plat = t ? t->platform : "";
    // 地址栏直接输网址 / 收藏没填平台的标签：platform 为空 → 按 URL 反查（否则记录一律显示「通用」）
    if (plat.empty() || plat == "generic") {
        std::string byUrl = PlatformFromUrl(url);
        if (byUrl != "generic") plat = byUrl;
    }""", 'collect platform from url')

# 2) core：平台首页表补全
rep(CORE, """        {"tieba", "https://tieba.baidu.com"}, {"netease", "https://www.163.com"},""",
    """        {"tieba", "https://tieba.baidu.com"}, {"netease", "https://www.163.com"},
        {"sina", "https://www.sina.com.cn"}, {"sohu", "https://www.sohu.com"},
        {"qq", "https://news.qq.com"}, {"csdn", "https://www.csdn.net"},
        {"xigua", "https://www.ixigua.com"}, {"tiktok", "https://www.tiktok.com"},
        {"douban", "https://www.douban.com"}, {"weixin", "https://mp.weixin.qq.com"},
        {"xinhua", "https://www.news.cn"}, {"people", "https://www.people.com.cn"},
        {"cctv", "https://www.cctv.com"}, {"chinanews", "https://www.chinanews.com.cn"},
        {"cnr", "https://www.cnr.cn"}, {"gmw", "https://www.gmw.cn"},
        {"ifeng", "https://www.ifeng.com"}, {"thepaper", "https://www.thepaper.cn"},
        {"jiemian", "https://www.jiemian.com"}, {"caixin", "https://www.caixin.com"},
        {"huanqiu", "https://world.huanqiu.com"}, {"guancha", "https://www.guancha.cn"},
        {"mil81", "https://www.81.cn"}, {"kr36", "https://36kr.com"},
        {"huxiu", "https://www.huxiu.com"}, {"eastmoney", "https://www.eastmoney.com"},
        {"xueqiu", "https://xueqiu.com"}, {"dongchedi", "https://www.dongchedi.com"},
        {"hupu", "https://bbs.hupu.com"}, {"juejin", "https://juejin.cn"},""",
    'core platformHomeUrl')

# 3) 面板平台表补全（名称 + 配色），保持 generic / custom 在最后
rep(PANEL, """  {p:'netease',n:'网易',c:'#d62000'},{p:'sohu',n:'搜狐',c:'#e03518'},{p:'sina',n:'新浪',c:'#e6162d'},
  {p:'qq',n:'腾讯网',c:'#1157d1'},{p:'csdn',n:'CSDN',c:'#e3342f'},{p:'generic',n:'通用浏览',c:'#7c6cf0'},{p:'custom',n:'自定义',c:'#22c55e'},""",
    """  {p:'netease',n:'网易',c:'#d62000'},{p:'sohu',n:'搜狐',c:'#e03518'},{p:'sina',n:'新浪',c:'#e6162d'},
  {p:'qq',n:'腾讯网',c:'#1157d1'},{p:'csdn',n:'CSDN',c:'#e3342f'},
  {p:'xigua',n:'西瓜视频',c:'#ff6a00'},{p:'tiktok',n:'TikTok',c:'#111827'},{p:'douban',n:'豆瓣',c:'#2e963d'},
  {p:'weixin',n:'微信公众号',c:'#07c160'},{p:'xinhua',n:'新华网',c:'#c8102e'},{p:'people',n:'人民网',c:'#c8102e'},
  {p:'cctv',n:'央视网',c:'#c51b1f'},{p:'chinanews',n:'中国新闻网',c:'#1e6fbf'},{p:'cnr',n:'央广网',c:'#0f6bbd'},
  {p:'gmw',n:'光明网',c:'#d0342c'},{p:'ifeng',n:'凤凰网',c:'#e2452c'},{p:'thepaper',n:'澎湃新闻',c:'#0b6bb5'},
  {p:'jiemian',n:'界面新闻',c:'#2f7ed8'},{p:'caixin',n:'财新网',c:'#0b4f8a'},{p:'huanqiu',n:'环球网',c:'#123f8f'},
  {p:'guancha',n:'观察者网',c:'#b4231d'},{p:'mil81',n:'中国军网',c:'#3a5f2b'},{p:'kr36',n:'36氪',c:'#4285f4'},
  {p:'huxiu',n:'虎嗅',c:'#e5a11f'},{p:'tmtpost',n:'钛媒体',c:'#1f2937'},{p:'eastmoney',n:'东方财富',c:'#d5372f'},
  {p:'xueqiu',n:'雪球',c:'#2b6cb0'},{p:'dongchedi',n:'懂车帝',c:'#111827'},{p:'autohome',n:'汽车之家',c:'#1f6fd0'},
  {p:'hupu',n:'虎扑',c:'#d92b2b'},{p:'jianshu',n:'简书',c:'#ea6f5a'},{p:'juejin',n:'掘金',c:'#1e80ff'},
  {p:'cnblogs',n:'博客园',c:'#2b7bb9'},{p:'github',n:'GitHub',c:'#24292e'},{p:'youtube',n:'YouTube',c:'#ff0000'},
  {p:'x',n:'X（推特）',c:'#111827'},{p:'telegram',n:'Telegram',c:'#229ed9'},{p:'facebook',n:'Facebook',c:'#1877f2'},
  {p:'reddit',n:'Reddit',c:'#ff4500'},{p:'taobao',n:'淘宝',c:'#ff5000'},{p:'jd',n:'京东',c:'#e1251b'},
  {p:'smzdm',n:'什么值得买',c:'#e63a3a'},{p:'douyu',n:'斗鱼',c:'#ff7f0e'},{p:'huya',n:'虎牙',c:'#f90'},
  {p:'generic',n:'通用浏览',c:'#7c6cf0'},{p:'custom',n:'自定义',c:'#22c55e'},""",
    'panel PLATS')

print('done')
