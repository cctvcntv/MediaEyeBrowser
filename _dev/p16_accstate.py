# -*- coding: utf-8 -*-
# p16: 账号登录态实时同步 + 伪装提示（core.h/core.cpp/main.cpp）
def patch_file(path, edits):
    s = open(path, encoding='utf-8').read()
    for old, new, tag in edits:
        assert s.count(old) == 1, '%s anchor x%d: %s' % (path, s.count(old), tag)
        s = s.replace(old, new)
        print('ok:', tag)
    open(path, 'w', encoding='utf-8', newline='').write(s)

# ---- core.h ----
patch_file(r'D:\AIbrower\MediaEyeBrowser\core.h', [
    ('    std::vector<Account> listAccounts();',
     '    std::vector<Account> listAccounts();\n    bool setAccountStatusByPlatform(const std::string& platform, const std::string& status);',
     'core.h decl'),
])

# ---- core.cpp ----
patch_file(r'D:\AIbrower\MediaEyeBrowser\core.cpp', [
    ('''bool AppCore::delAccount(int id) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "DELETE FROM accounts WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}''',
     '''bool AppCore::delAccount(int id) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "DELETE FROM accounts WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

bool AppCore::setAccountStatusByPlatform(const std::string& platform, const std::string& status) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "UPDATE accounts SET status=?1 WHERE platform=?2", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_text(st, 1, status.c_str(), -1, nullptr);
    sqlite3_bind_text(st, 2, platform.c_str(), -1, nullptr);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}''',
     'core.cpp impl'),
])

# ---- main.cpp ----
m = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
patch_file(m, [
    ('#define ID_TIP_TIMER 3008',
     '#define ID_TIP_TIMER 3008\n#define ID_ACC_TIMER 3012   // 伪装切换后延迟刷新账号登录态',
     'timer id'),
])
# DetectLogin 整段替换 + SyncAccountStates（起于函数定义，止于「广告链接」注释前）
s = open(m, encoding='utf-8').read()
A = s.find('static void DetectLogin(ICoreWebView2* wv, const std::string& platform, const std::string& url) {')
B = s.find('// 广告链接/广告文本特征判定（过滤词或广告链接 → 不入信息流）')
assert A != -1 and B > A, 'DetectLogin slice'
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
s = s[:A] + newblk + s[B:]
open(m, 'w', encoding='utf-8', newline='').write(s)
print('ok: DetectLogin replace + SyncAccountStates')

patch_file(m, [
    ('''    } else if (cmd == "del_account") {
        C.delAccount(PN("id"));
        PushState();
    } else if (cmd == "sync_chrome") {''',
     '''    } else if (cmd == "del_account") {
        C.delAccount(PN("id"));
        PushState();
    } else if (cmd == "acc_state") {
        SyncAccountStates();  // 进入账号中心/手动刷新：按登录 Cookie 实时更新各账号状态
    } else if (cmd == "sync_chrome") {''',
     'acc_state cmd'),
    ('''    if (cmd == "init") {
        SendPanel("init", BuildState());
    } else if (cmd == "refresh") {''',
     '''    if (cmd == "init") {
        SendPanel("init", BuildState());
        // 启动提示：浏览器伪装开启时提醒登录态按身份隔离
        if (g_uaProfile != 0)
            ToastMsg("浏览器伪装已开启（" + std::string(NameOfProfile(g_uaProfile)) +
                     "）：平台登录态按身份隔离，若提示未登录请用当前身份重新登录一次");
    } else if (cmd == "refresh") {''',
     'init spoof toast'),
    ('''    ToastMsg(on ? (std::string("浏览器伪装：") + NameOfProfile(p) + "（UA+指纹，已开标签即时刷新）")
                : "浏览器伪装：已还原为真实浏览器指纹");''',
     '''    ToastMsg(on ? (std::string("浏览器伪装：") + NameOfProfile(p) +
                    "（UA+指纹，已开标签即时刷新；平台登录态按身份隔离，若提示未登录请重新登录一次）")
                : "浏览器伪装：已还原为真实浏览器指纹");
    if (on) SetTimer(g_hwnd, ID_ACC_TIMER, 3500, nullptr);  // 切换后延迟全量刷新账号登录态''',
     'spoof toast+refresh timer'),
    ('''        if (wp == ID_BROWSE_TIMER) BrowseTick();''',
     '''        if (wp == ID_ACC_TIMER) { KillTimer(hwnd, ID_ACC_TIMER); SyncAccountStates(); return 0; }
        if (wp == ID_BROWSE_TIMER) BrowseTick();''',
     'WM_TIMER acc'),
])
print('p16 ALL OK')
