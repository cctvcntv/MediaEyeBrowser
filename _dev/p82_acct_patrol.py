# -*- coding: utf-8 -*-
"""账号中心：隐形标签后台巡检（不占标签栏、不抢焦点、不污染采集）"""
ROOT = r'D:\AIbrower\MediaEyeBrowser'
M = ROOT + r'\main.cpp'


def rep(old, new, tag, cnt=1):
    s = open(M, encoding='utf-8', errors='replace').read()
    n = s.count(old)
    assert n == cnt, '%s: 命中 %d' % (tag, n)
    open(M, 'w', encoding='utf-8', newline='').write(s.replace(old, new, cnt))
    print('ok:', tag)


# 1) 标签隐藏标记
rep('''struct BrowserTab {
    int tabW = 0;''', '''struct BrowserTab {
    int tabW = 0;
    bool hidden = false;   // 隐形巡检标签：不进标签栏、不进入布局、不抢焦点''', 'BrowserTab.hidden')

# 2) CreateTab 支持 hidden
rep('''static void CreateTab(const std::wstring& url, const std::string& platform = "", int bmId = 0) {''',
    '''static void CreateTab(const std::wstring& url, const std::string& platform = "", int bmId = 0,
                      bool hidden = false) {''', 'CreateTab 签名')
rep('''    tab.bmId = bmId;
    tab.title = platform.empty() ? url : u8to16(platform) + L" - 浏览";
    g_tabs.push_back(tab);
    g_activeTab = (int)g_tabs.size() - 1;
    for (int i = 0; i < (int)g_tabs.size() - 1; i++)
        if (g_tabs[i].controller) g_tabs[i].controller->put_IsVisible(FALSE);''',
    '''    tab.bmId = bmId;
    tab.hidden = hidden;
    tab.title = platform.empty() ? url : u8to16(platform) + L" - 浏览";
    g_tabs.push_back(tab);
    if (!hidden) {
        g_activeTab = (int)g_tabs.size() - 1;
        for (int i = 0; i < (int)g_tabs.size() - 1; i++)
            if (g_tabs[i].controller) g_tabs[i].controller->put_IsVisible(FALSE);
    }''', 'CreateTab 隐藏分支')

# 3) 控制器创建后：隐形标签放屏幕外
rep('''                c->get_CoreWebView2(&t.webview);
                if (!t.webview) return E_FAIL;''',
    '''                c->get_CoreWebView2(&t.webview);
                if (!t.webview) return E_FAIL;
                if (t.hidden) {                       // 隐形巡检：放屏幕外保持渲染（不抢焦点）
                    c->put_Bounds(RECT{ -20000, -20000, 2, 2 });
                    c->put_IsVisible(TRUE);
                }''', '隐形标签离屏')

# 4) 标签栏：跳过隐形标签（宽度与绘制）
rep('''    for (int i = 0; i < n; i++) {
        if (g_tabs[i].tabW <= 0) {''',
    '''    for (int i = 0; i < n; i++) {
        if (g_tabs[i].hidden) { ws[i] = 0; continue; }
        if (g_tabs[i].tabW <= 0) {''', '宽度跳过隐形')
rep('''    for (int i = 0; i < n; i++) {
        int w = ws[i];''',
    '''    for (int i = 0; i < n; i++) {
        if (g_tabs[i].hidden) continue;
        int w = ws[i];''', '绘制跳过隐形')

# 5) SetLayout：隐形标签不接受布局
rep('''            t->controller->put_Bounds(RECT{0, 0, D(midW), D(h)});''',
    '''            if (!t->hidden) t->controller->put_Bounds(RECT{0, 0, D(midW), D(h)});''', '布局跳过隐形')

# 6) 巡检队列 + 定时器
rep('''#define ID_ACCT_RECHECK_TIMER 3011''',
    '''#define ID_ACCT_VERIFY_TIMER 3013   // 隐形巡检：每个平台停留后再跑下一个
static std::vector<std::string> g_acctVerifyQ;   // 待巡检平台队列
static int g_acctVerifyTabId = 0;                // 当前巡检标签 id
#define ID_ACCT_RECHECK_TIMER 3011''', '巡检定时器/队列')

# 7) 巡检驱动函数（放在 SyncAccountStates 之前，CreateTab/CloseTab 均已定义）
rep('''// 全量刷新账号登录态（进入账号中心 / 伪装切换后调用）：逐个平台按登录 Cookie 更新 已登录/未登录''',
'''// 逐个平台用隐形标签打开首页做 Cookie+页面双判据（进入账号中心触发）
static void AccountVerifyNext();
static void AccountVerifyStart() {
    if (!g_acctVerifyQ.empty()) return;                 // 已在巡检中
    for (auto& a : AppCore::inst().listAccounts())
        if (!a.platform.empty() && a.platform != "generic") g_acctVerifyQ.push_back(a.platform);
    if (g_acctVerifyQ.empty()) return;
    Json st = Json::makeObj();
    st.set("msg", Json::makeStr("正在后台巡检 " + std::to_string(g_acctVerifyQ.size()) + " 个平台登录态…"));
    SendPanel("toast", st);
    AccountVerifyNext();
}
static void AccountVerifyNext() {
    if (g_acctVerifyQ.empty()) {
        KillTimer(g_hwnd, ID_ACCT_VERIFY_TIMER);
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr("账号巡检完成：登录状态与 Cookie 有效期已更新"));
        SendPanel("toast", st);
        PushState();
        return;
    }
    std::string plat = g_acctVerifyQ.front();
    g_acctVerifyQ.erase(g_acctVerifyQ.begin());
    std::string home = platformHomeUrl(plat);
    if (home.empty()) { AccountVerifyNext(); return; }
    CreateTab(u8to16(home), plat, 0, true);              // 隐形标签
    g_acctVerifyTabId = g_tabs.empty() ? 0 : g_tabs.back().id;
    SetTimer(g_hwnd, ID_ACCT_VERIFY_TIMER, 5200, nullptr);   // 停留 5.2s：等登录弹层渲染 + 复检
}

// 全量刷新账号登录态（进入账号中心 / 伪装切换后调用）：逐个平台按登录 Cookie 更新 已登录/未登录''',
    '巡检驱动函数')

# 8) 定时器分发
rep('''        if (wp == ID_ACCT_RECHECK_TIMER) {''',
'''        if (wp == ID_ACCT_VERIFY_TIMER) {
            KillTimer(g_hwnd, ID_ACCT_VERIFY_TIMER);
            int idx = TabIndexById(g_acctVerifyTabId);
            g_acctVerifyTabId = 0;
            if (idx >= 0) CloseTab(idx);
            AccountVerifyNext();
            return 0;
        }
        if (wp == ID_ACCT_RECHECK_TIMER) {''', '巡检定时器分发')

# 9) 进入账号中心/刷新状态时启动巡检
rep('''            st.set("err", Json::makeBool(n > 0));
            SendPanel("toast", st);
        }''',
'''            st.set("err", Json::makeBool(n > 0));
            SendPanel("toast", st);
        }
        AccountVerifyStart();     // 后台隐形标签逐个巡检（异步，不阻塞 UI）''', 'acc_state 触发巡检')

print('B 完成')
