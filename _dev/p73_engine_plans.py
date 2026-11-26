# -*- coding: utf-8 -*-
"""多方案浏览：阶段3 — 引擎按「生效方案」驱动（权重/幅度/时长/鼠标/键盘/采集间隔）+ 开始浏览时按站点解析方案"""
M = r'D:\AIbrower\MediaEyeBrowser\main.cpp'


def rep(old, new, tag):
    s = open(M, encoding='utf-8', errors='replace').read()
    n = s.count(old)
    assert n == 1, '%s: 锚点命中 %d 次' % (tag, n)
    open(M, 'w', encoding='utf-8', newline='').write(s.replace(old, new, 1))
    print('ok:', tag)


# 1) 平滑/瞬时滚动由方案决定 + 键盘翻页实现（CDP）
rep('''static void BrwScrollPct(int frac) {
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview) return;
    wchar_t js[120];
    swprintf(js, 120, L"window.scrollBy({top: window.innerHeight*%d/100, behavior:'smooth'}); true;", frac);
    t->webview->ExecuteScript(js, nullptr);
}''',
'''static void RunCdp(ICoreWebView2* wv, const std::wstring& method, const std::wstring& params,
                   std::function<void(HRESULT, const std::wstring&)> cb);   // 定义见本文件后部

// 键盘动作：真人常用 PageDown / PageUp / Home 翻页，而不是一直滚轮
static void BrwKeyScroll(int what) {   // 1=PageDown  -1=PageUp  0=Home
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview) return;
    int vk = what > 0 ? 0x22 : (what < 0 ? 0x21 : 0x24);
    const wchar_t* key = what > 0 ? L"PageDown" : (what < 0 ? L"PageUp" : L"Home");
    wchar_t ev[240];
    swprintf(ev, 240, L"{\\"type\\":\\"keyDown\\",\\"windowsVirtualKeyCode\\":%d,\\"code\\":\\"%s\\",\\"key\\":\\"%s\\"}",
             vk, key, key);
    RunCdp(t->webview.Get(), L"Input.dispatchKeyEvent", ev, [](HRESULT, const std::wstring&) {});
    swprintf(ev, 240, L"{\\"type\\":\\"keyUp\\",\\"windowsVirtualKeyCode\\":%d,\\"code\\":\\"%s\\",\\"key\\":\\"%s\\"}",
             vk, key, key);
    RunCdp(t->webview.Get(), L"Input.dispatchKeyEvent", ev, [](HRESULT, const std::wstring&) {});
}

static void BrwScrollPct(int frac) {
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview) return;
    const wchar_t* beh = AppCore::inst().bp.scrollSmooth ? L"'smooth'" : L"'auto'";   // 方案：平滑/瞬时
    wchar_t js[200];
    swprintf(js, 200, L"window.scrollBy({top: window.innerHeight*%d/100, behavior:%s}); true;", frac, beh);
    t->webview->ExecuteScript(js, nullptr);
}''', 'BrwScrollPct 平滑开关 + BrwKeyScroll')

# 2) 鼠标游移速度由方案决定
rep('''    // 随机游走 ±80px 平滑
    for (int s = 0; s < 6; s++) {
        cur.x += (x0 - cur.x) / 5 + (rand() % 17) - 8;
        cur.y += (y0 - cur.y) / 5 + (rand() % 11) - 5;
        POINT sc = { cur.x, cur.y };
        ClientToScreen(g_hwnd, &sc);
        SetCursorPos(sc.x, sc.y);
        Sleep(30);
    }''',
'''    // 移动速度由方案决定：1=慢（多步长间隔）… 10=快（少步短间隔）
    int spd = AppCore::inst().bp.mouseSpeed;
    if (spd < 1) spd = 1;
    if (spd > 10) spd = 10;
    const int steps = 14 - spd;        // 13 … 4 步
    const int sleepMs = 46 - spd * 3;  // 43 … 16 ms
    const int div = 4 + spd / 3;       // 每步逼近比例
    for (int s = 0; s < steps; s++) {
        cur.x += (x0 - cur.x) / div + (rand() % 17) - 8;
        cur.y += (y0 - cur.y) / div + (rand() % 11) - 5;
        POINT sc = { cur.x, cur.y };
        ClientToScreen(g_hwnd, &sc);
        SetCursorPos(sc.x, sc.y);
        Sleep(sleepMs);
    }''', 'BrwMouseWander 速度参数')

# 3) 采集间隔由方案决定
rep('''    if (C.browseSec % 4 == 1) {  // 阅读节律中每 4 秒提取一次新内容''',
'''    int extrSec = C.bp.extractSec < 2 ? 2 : (C.bp.extractSec > 60 ? 60 : C.bp.extractSec);
    if (C.browseSec % extrSec == 1) {  // 按方案设定的间隔提取新内容''', '采集间隔')

# 4) 详情页深读时长由方案决定
rep('''        C.browseRem = 9 + (rand() % 8) + (C.bp.speed == 0 ? 4 : (C.bp.speed == 2 ? -3 : 0));
        if (C.browseRem < 6) C.browseRem = 6;''',
'''        int dmin = C.bp.deepMin < 3 ? 3 : C.bp.deepMin;
        int dmax = C.bp.deepMax < dmin ? dmin : (C.bp.deepMax > 120 ? 120 : C.bp.deepMax);
        C.browseRem = dmin + (rand() % (dmax - dmin + 1)) + (C.bp.speed == 0 ? 2 : (C.bp.speed == 2 ? -2 : 0));
        if (C.browseRem < 3) C.browseRem = 3;''', '详情页深读时长')

# 5) 动作权重 + 翻屏/回看幅度由方案决定（含键盘翻页）
rep('''    if (readBase < 2) readBase = 2;
    int r = rand() % 100;
    if (r < 55) {  // 正常下翻一屏（幅度随机 45%-95% 视口）
        int frac = 45 + rand() % 50;
        BrwScrollPct(frac);
        C.browseAct = 1;
        C.browseRem = readBase + (rand() % 4);
        C.browseActName = "翻屏浏览";
    } else if (r < 74) {  // 小幅回看（真人会回头确认）
        int frac = -(4 + rand() % 12);
        BrwScrollPct(frac);
        C.browseAct = 2;
        C.browseRem = 1 + (rand() % 3);
        C.browseActName = "回看上一段";
    } else if (r < 92 && C.bp.clickLinks) {  // 物色并点开一条正文内容''',
'''    if (readBase < 2) readBase = 2;
    int dwellHi = C.bp.dwellMax < 0 ? 0 : (C.bp.dwellMax > 15 ? 15 : C.bp.dwellMax);
    int backP = C.bp.backPct < 0 ? 0 : (C.bp.backPct > 45 ? 45 : C.bp.backPct);
    int clickP = !C.bp.clickLinks ? 0 : (C.bp.clickPct < 0 ? 0 : (C.bp.clickPct > 60 ? 60 : C.bp.clickPct));
    int topP = C.bp.topPct < 0 ? 0 : (C.bp.topPct > 30 ? 30 : C.bp.topPct);
    int scrollP = 100 - backP - clickP - topP;
    if (scrollP < 10) scrollP = 10;                 // 翻屏永远是主行为
    int r = rand() % 100;
    if (r < scrollP) {  // 正常下翻（幅度与翻页方式由方案决定）
        int lo = C.bp.scrollMin < 10 ? 10 : (C.bp.scrollMin > 100 ? 100 : C.bp.scrollMin);
        int hi = C.bp.scrollMax < lo ? lo : (C.bp.scrollMax > 100 ? 100 : C.bp.scrollMax);
        if (C.bp.keyPct > 0 && (rand() % 100) < C.bp.keyPct) BrwKeyScroll(1);   // PageDown
        else BrwScrollPct(lo + (int)(rand() % (hi - lo + 1)));
        C.browseAct = 1;
        C.browseRem = readBase + (int)(rand() % (dwellHi + 1));
        C.browseActName = "翻屏浏览";
    } else if (r < scrollP + backP) {  // 小幅回看（真人会回头确认）
        int lo = C.bp.backMin < 1 ? 1 : (C.bp.backMin > 45 ? 45 : C.bp.backMin);
        int hi = C.bp.backMax < lo ? lo : (C.bp.backMax > 45 ? 45 : C.bp.backMax);
        BrwScrollPct(-(lo + (int)(rand() % (hi - lo + 1))));
        C.browseAct = 2;
        C.browseRem = 1 + (int)(rand() % 3);
        C.browseActName = "回看上一段";
    } else if (r < scrollP + backP + clickP) {  // 物色并点开一条正文内容''', '动作权重与幅度')

# 6) 回页顶：方案可切键盘 Home
rep('''    } else {  // 回到顶部，重新顺流浏览（像人翻完回看）
        BrwScrollTo(0);''',
'''    } else {  // 回到顶部，重新顺流浏览（像人翻完回看）
        if (C.bp.keyPct > 0 && (rand() % 100) < C.bp.keyPct) BrwKeyScroll(0);   // Home
        else BrwScrollTo(0);''', '回页顶键盘 Home')

# 7) 开始浏览：按站点解析专属方案
rep('''    C.activePlatform = platform;
    C.browseTick = 0;
    C.browseSec = 0;''',
'''    C.activePlatform = platform;
    // 站点专属方案：按当前页面域名匹配（方案自带域名 > 收藏项绑定 > 默认方案）
    {
        std::string curUrl = u16to8(t->url);
        LPWSTR src = nullptr;
        if (t->webview && SUCCEEDED(t->webview->get_Source(&src)) && src) {
            curUrl = u16to8(src);
            CoTaskMemFree(src);
        }
        if (const AppCore::BrowsePlan* pl = C.planForUrl(curUrl)) {
            C.bp = pl->p;
            C.activePlanId = pl->id;
            C.activePlanName = pl->name;
        } else {
            C.activePlanId = 0;
            C.activePlanName = "默认";
        }
        C.storePosts = C.bp.store;
    }
    C.browseTick = 0;
    C.browseSec = 0;''', 'StartBrowse 方案解析')

# 8) 开始提示带方案名
rep('''    BrwReport("拟人浏览开始 — 将模拟监测员翻页、停读、点开内容详情，全程采集");''',
'''    BrwReport("拟人浏览开始（方案：" + (C.activePlanName.empty() ? std::string("默认") : C.activePlanName) +
              "）— 翻页 · 停读 · 回看 · 点读详情，全程采集");''', '开始提示带方案名')

# 9) 启动时加载方案（LoadBrowseFromIni 之后）
rep('''        LoadBrowseFromIni();             // 恢复拟人浏览参数''',
'''        LoadBrowseFromIni();             // 恢复拟人浏览参数（兼容旧 ini）
        AppCore::inst().loadPlans();     // 多方案：读库（空库写入 4 套内置预设）
        if (const AppCore::BrowsePlan* dp = AppCore::inst().defaultPlan()) {
            AppCore::inst().bp = dp->p;  // 生效参数以默认方案为准
            AppCore::inst().activePlanId = dp->id;
            AppCore::inst().activePlanName = dp->name;
        }''', '启动加载方案')

# 10) browse_set 同步写回默认方案（保持旧路径不回退）
rep('''        SaveBrowseToIni();
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr("拟人浏览设置已保存"));''',
'''        SaveBrowseToIni();
        // 同步写回默认方案，避免"页面保存了但方案里没变"
        if (const AppCore::BrowsePlan* dp = C.defaultPlan()) {
            for (auto& pl : C.plans) {
                if (pl.id != dp->id) continue;
                pl.p = C.bp;
                C.savePlan(pl);
                break;
            }
            C.loadPlans();
        }
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr("拟人浏览设置已保存"));''', 'browse_set 写回默认方案')

print('阶段3 引擎接线完成')
