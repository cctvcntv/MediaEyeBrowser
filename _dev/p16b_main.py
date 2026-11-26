# -*- coding: utf-8 -*-
# p16b: 剩余 main.cpp 步骤（core/define 已落盘）
m = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(m, encoding='utf-8').read()
def rep(old, new, tag):
    global s
    assert s.count(old) == 1, 'anchor x%d: %s' % (s.count(old), tag)
    s = s.replace(old, new)
    print('ok:', tag)

A0 = s.find('static void DetectLogin(ICoreWebView2* wv, const std::string& platform, const std::string& url) {')
B0 = s.find('// 广告链接/广告文本特征判定', A0)
assert A0 != -1 and B0 > A0, 'slice %d %d' % (A0, B0)
newblk = '''static void DetectLogin(ICoreWebView2* wv, const std::string& platform, const std::string& url) {
    // 导航完成：检测平台登录态 → 有账号则实时更新状态，无账号且已登录则自动加入
    if (platform.empty() || platform == "generic" || !wv) return;
    std::string home = platformHomeUrl(platform);
    if (home.empty()) home = url;
    ComPtr<ICoreWebView2_12> wv12;
    if (FAILED(wv->QueryInterface(__uuidof(ICoreWebView2_12), (void**)&wv12))) return;
    ComPtr<ICoreWebView2CookieManager> cm;
    if (FAILED(wv12->get_CookieManager(&cm))) return;
    cm->GetCookies(u8to16(home).c_str(),
        Make<CookieHandler>([platform](ICoreWebView2CookieList* list) {
            bool logged = false;
            if (list) {
                UINT n = 0;
                list->get_Count(&n);
                for (UINT i = 0; i < n && !logged; i++) {
                    ComPtr<ICoreWebView2Cookie> ck;
                    list->GetValueAtIndex(i, &ck);
                    if (!ck) continue;
                    LPWSTR nm = nullptr;
                    ck->get_Name(&nm);
                    std::wstring name = nm ? nm : L"";
                    CoTaskMemFree(nm);
                    if (IsLoginCookie(platform, name)) logged = true;
                }
            }
            auto& C2 = AppCore::inst();
            bool exists = false;
            for (auto& a : C2.listAccounts()) {
                if (a.platform == platform) {
                    exists = true;
                    std::string want = logged ? "已登录" : "未登录";
                    if (a.status != want) { C2.setAccountStatusByPlatform(platform, want); PushState(); }
                    break;
                }
            }
            if (!exists && logged) {
                if (C2.addAccount(platform, "", u16to8(PlatZh(platform)), "")) {
                    C2.setAccountStatusByPlatform(platform, "已登录");
                    Json st = Json::makeObj();
                    st.set("msg", Json::makeStr("已检测到 " + u16to8(PlatZh(platform)) + " 登录态，已加入账号中心"));
                    SendPanel("browse", st);
                    PushState();
                }
            }
        }).Get());
}

// 全量刷新账号登录态（进入账号中心 / 伪装切换后调用）：逐个平台按登录 Cookie 更新 已登录/未登录
static void SyncAccountStates() {
    if (g_tabs.empty()) return;
    ICoreWebView2* wv = nullptr;
    for (auto& t : g_tabs) if (t.webview) { wv = t.webview.Get(); break; }
    if (!wv) return;
    auto& C = AppCore::inst();
    for (auto& a : C.listAccounts()) {
        if (a.platform.empty()) continue;
        std::string home = platformHomeUrl(a.platform);
        if (home.empty()) continue;
        ComPtr<ICoreWebView2_12> w12;
        if (FAILED(wv->QueryInterface(__uuidof(ICoreWebView2_12), (void**)&w12))) return;
        ComPtr<ICoreWebView2CookieManager> cm;
        if (FAILED(w12->get_CookieManager(&cm))) return;
        std::string plat = a.platform;
        cm->GetCookies(u8to16(home).c_str(),
            Make<CookieHandler>([plat](ICoreWebView2CookieList* list) {
                bool logged = false;
                if (list) {
                    UINT n = 0;
                    list->get_Count(&n);
                    for (UINT i = 0; i < n && !logged; i++) {
                        ComPtr<ICoreWebView2Cookie> ck;
                        list->GetValueAtIndex(i, &ck);
                        if (!ck) continue;
                        LPWSTR nm = nullptr;
                        ck->get_Name(&nm);
                        std::wstring name = nm ? nm : L"";
                        CoTaskMemFree(nm);
                        if (IsLoginCookie(plat, name)) logged = true;
                    }
                }
                auto& C2 = AppCore::inst();
                std::string want = logged ? "已登录" : "未登录";
                for (auto& x : C2.listAccounts()) {
                    if (x.platform == plat && x.status != want) {
                        C2.setAccountStatusByPlatform(plat, want);
                        PushState();
                    }
                    break;
                }
            }).Get());
    }
}

'''
s = s[:A0] + newblk + s[B0:]
print('ok: DetectLogin replace + SyncAccountStates')

rep('''    } else if (cmd == "del_account") {
        C.delAccount(PN("id"));
        PushState();
    } else if (cmd == "sync_chrome") {''',
    '''    } else if (cmd == "del_account") {
        C.delAccount(PN("id"));
        PushState();
    } else if (cmd == "acc_state") {
        SyncAccountStates();  // 进入账号中心/手动刷新：按登录 Cookie 实时更新各账号状态
    } else if (cmd == "sync_chrome") {''',
    'acc_state cmd')

rep('''    if (cmd == "init") {
        SendPanel("init", BuildState());
    } else if (cmd == "refresh") {''',
    '''    if (cmd == "init") {
        SendPanel("init", BuildState());
        // 启动提示：浏览器伪装开启时提醒登录态按身份隔离
        if (g_uaProfile != 0)
            ToastMsg("浏览器伪装已开启（" + std::string(NameOfProfile(g_uaProfile)) +
                     "）：平台登录态按身份隔离，若提示未登录请用当前身份重新登录一次");
    } else if (cmd == "refresh") {''',
    'init spoof toast')

rep('''    ToastMsg(on ? (std::string("浏览器伪装：") + NameOfProfile(p) + "（UA+指纹，已开标签即时刷新）")
                : "浏览器伪装：已还原为真实浏览器指纹");''',
    '''    ToastMsg(on ? (std::string("浏览器伪装：") + NameOfProfile(p) +
                    "（UA+指纹，已开标签即时刷新；平台登录态按身份隔离，若提示未登录请重新登录一次）")
                : "浏览器伪装：已还原为真实浏览器指纹");
    if (on) SetTimer(g_hwnd, ID_ACC_TIMER, 3500, nullptr);  // 切换后延迟全量刷新账号登录态''',
    'spoof toast+refresh timer')

rep('''        if (wp == ID_BROWSE_TIMER) BrowseTick();''',
    '''        if (wp == ID_ACC_TIMER) { KillTimer(hwnd, ID_ACC_TIMER); SyncAccountStates(); return 0; }
        if (wp == ID_BROWSE_TIMER) BrowseTick();''',
    'WM_TIMER acc')

open(m, 'w', encoding='utf-8', newline='').write(s)
print('p16b ALL OK')
