# -*- coding: utf-8 -*-
"""p183: 抖音搜索结果页也能逐条采集（此前只抓到整页导航文字，视频一条不进实时信息）

现象：停在 douyin 搜索页，日志里 content: 「搜索 充钻石 客户端 壁纸 通知 … 筛选」blocks=34，
      但实时信息没有新增逐条视频记录。
根因：搜索结果卡的 DOM 不含 data-aweme-id，也不匹配 feed 的 data-e2e 选择器 →
      cards() 落到「结构识别/最大块」退路，把整页当成一张卡：url 拿到了某个 video id，
      title 却是导航文字 → 只入库一条垃圾，其它视频全丢。
修法：
  1) cards() 增加「搜索结果卡」分支：以 a[href*="/video/"] 为锚，向上找到卡片级容器；
  2) 页面导航文字（搜索/充钻石/客户端/壁纸/通知/投稿/综合/视频/用户/直播/多列/单列/筛选）不入库；
  3) 清理历史脏记录（标题就是这串导航文字的）。
"""
import io
import sys

ROOT = r'D:\AIbrower\MediaEyeBrowser'
P = ROOT + r'\main.cpp'
s = io.open(P, 'r', encoding='utf-8', newline='').read()


def rep(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(P, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# ---------------- ① JS：搜索结果卡分支 ----------------
rep("""  function cards(){
    var i, j, vis;
    // 0) 抖音新版卡片带 data-aweme-id（视频唯一 id）——最稳，优先""",
    """  // 搜索结果页专用：结果卡是 <li>/<div>，里面带 a[href*="/video/"]，但没有 data-aweme-id。
  // 以视频链接为锚向上找「卡片级容器」，否则整页会被当成一张卡（title=导航文字）。
  function searchCards(){
    var links = [].slice.call(document.querySelectorAll('a[href*="/video/"]'));
    if(links.length < 3) return null;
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
    // 0) 抖音新版卡片带 data-aweme-id（视频唯一 id）——最稳，优先""", '搜索页卡片分支')

# ---------------- ② C++：导航文字标题不入库 ----------------
rep("""static bool IsContentPageUrl(const std::string& plat, const std::string& url) {""",
    """// 页面导航/工具栏文字被当成标题（搜索结果页整页被抓时的典型产物）→ 不入库
static bool LooksLikeChromeTitle(const std::string& t) {
    if (t.empty()) return false;
    static const char* kChrome[] = { "充钻石", "客户端", "壁纸", "读屏标签", "多列", "单列",
                                     "大家都在搜", "京ICP备", "信息网络传播视听节目许可证" };
    for (auto w : kChrome) if (t.find(w) != std::string::npos) return true;
    // 「搜索 通知 消息 投稿 综合 视频 用户 直播 筛选」这类：<=40 字且命中 4 个以上导航词
    if (t.size() <= 120) {
        static const char* kNav[] = { "搜索", "通知", "消息", "投稿", "综合", "视频", "用户",
                                      "直播", "筛选", "关注", "推荐", "朋友", "我的" };
        int hit = 0;
        for (auto w : kNav) if (t.find(w) != std::string::npos) hit++;
        if (hit >= 4) return true;
    }
    return false;
}

static bool IsContentPageUrl(const std::string& plat, const std::string& url) {""", '导航标题判定')

rep("""    // 搜索页/个人主页/首页信息流不能当记录（否则列表里点开是搜索页，和标题对不上）
    if (!IsContentPageUrl(plat, url)) {
        XTrace("skip non-content page: plat=%s url=%.60s", plat.c_str(), url.c_str());
        return;
    }""",
    """    // 搜索页/个人主页/首页信息流不能当记录（否则列表里点开是搜索页，和标题对不上）
    if (!IsContentPageUrl(plat, url)) {
        XTrace("skip non-content page: plat=%s url=%.60s", plat.c_str(), url.c_str());
        return;
    }
    // 整页导航文字当标题 = 抓错了容器（搜索结果页/首页出现时）→ 丢弃，避免污染实时信息
    if (LooksLikeChromeTitle(pageTitle)) {
        XTrace("skip chrome-title: %.60s", pageTitle.c_str());
        return;
    }""", '入库前拦导航标题')

print('main.cpp done')
