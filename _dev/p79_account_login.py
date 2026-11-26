# -*- coding: utf-8 -*-
"""账号中心：登录态由「有 Cookie」升级为「Cookie + 页面双判据」，新增"登录失效"态"""
import re

ROOT = r'D:\AIbrower\MediaEyeBrowser'
H = ROOT + r'\core.h'
C = ROOT + r'\core.cpp'
M = ROOT + r'\main.cpp'
P = ROOT + r'\panel\panel.html'


def rep(path, old, new, tag):
    s = open(path, encoding='utf-8', errors='replace').read()
    n = s.count(old)
    assert n == 1, '%s: 命中 %d' % (tag, n)
    open(path, 'w', encoding='utf-8', newline='').write(s.replace(old, new, 1))
    print('ok:', tag)


# ---------- core.cpp：accounts.checked_at + 状态写入时间 ----------
rep(C, '''            if (!hasPlan) sqlite3_exec(db, "ALTER TABLE bookmarks ADD COLUMN plan_id INTEGER DEFAULT 0", nullptr, nullptr, nullptr);
        }''',
'''            if (!hasPlan) sqlite3_exec(db, "ALTER TABLE bookmarks ADD COLUMN plan_id INTEGER DEFAULT 0", nullptr, nullptr, nullptr);
        }
        // 账号中心：记录最近一次登录态检测时间（用于 UI 显示"多久前检测"）
        {
            bool hasChecked = false;
            sqlite3_stmt* st = nullptr;
            if (sqlite3_prepare_v2(db, "PRAGMA table_info(accounts)", -1, &st, nullptr) == SQLITE_OK) {
                while (sqlite3_step(st) == SQLITE_ROW) {
                    const char* c = (const char*)sqlite3_column_text(st, 1);
                    if (c && std::string(c) == "checked_at") hasChecked = true;
                }
                sqlite3_finalize(st);
            }
            if (!hasChecked) sqlite3_exec(db, "ALTER TABLE accounts ADD COLUMN checked_at TEXT", nullptr, nullptr, nullptr);
        }''', 'accounts.checked_at 迁移')

rep(C, '''    if (sqlite3_prepare_v2(m->db, "UPDATE accounts SET status=?1 WHERE platform=?2", -1, &st, nullptr) != SQLITE_OK) return false;''',
'''    if (sqlite3_prepare_v2(m->db, "UPDATE accounts SET status=?1, checked_at=datetime('now','localtime') WHERE platform=?2",
                           -1, &st, nullptr) != SQLITE_OK) return false;''', '状态写入带检测时间')

# ---------- main.cpp：页面探针 ----------
PROBE = '''
// 页面级登录探针：返回 "1"=看起来已登录，"0"=存在登录入口/登录弹层，"−1"=无法判断。
// 仅凭 Cookie 会误报（服务端过期后 Cookie 仍在），故与页面现象交叉判定。
static const wchar_t* kLoginProbeJs =
    L" (function(){try{"
    L" var bad=0;"
    L" var els=document.querySelectorAll('button,a,span,div');"
    L" for(var i=0;i<els.length;i++){var e=els[i];var t=(e.innerText||'').trim();"
    L"  if(t.length>8)continue;"
    L"  if(/^(\\\\u767b\\\\u5f55|\\\\u7acb\\\\u5373\\\\u767b\\\\u5f55|\\\\u767b\\\\u5f55\\\\/\\\\u6ce8\\\\u518c|\\\\u53bb\\\\u767b\\\\u5f55|\\\\u626b\\\\u7801\\\\u767b\\\\u5f55)$/.test(t) && e.offsetParent!==null){bad=1;break;}}"
    L" if(!bad){var m=document.querySelector('[class*=login-modal],[class*=login-container],[class*=loginModal],.login-mask,.login-container');"
    L"  if(m && m.offsetParent!==null) bad=1;}"
    L" return bad?'0':'1';}catch(e){return '-1';}})();";
'''
rep(M, '''// 检测当前标签平台的登录态（读取 Cookie，命中登录键则加入账号中心）''',
    PROBE + '''
// 检测当前标签平台的登录态（Cookie 命中后再用页面现象复核，区分"已登录/登录失效"）''', '插入页面探针')

old_body = '''            auto& C2 = AppCore::inst();
            bool exists = false;
            for (auto& a : C2.listAccounts()) {
                if (a.platform == platform) {
                    exists = true;
                    std::string want = logged ? "已登录" : "未登录";
                    if (a.status != want) { C2.setAccountStatusByPlatform(platform, want); PushState(); }
                    break;
                }
            }'''
new_body = '''            auto& C2 = AppCore::inst();
            bool exists = false;
            for (auto& a : C2.listAccounts()) if (a.platform == platform) { exists = true; break; }
            if (!logged) {                       // 没有登录 Cookie：直接判未登录
                if (exists) {
                    for (auto& a : C2.listAccounts())
                        if (a.platform == platform && a.status != "未登录") { C2.setAccountStatusByPlatform(platform, "未登录"); PushState(); }
                }
                return;
            }
            // 有 Cookie：用页面现象复核（Cookie 可能是服务端已失效的残留）
            ComPtr<ICoreWebView2> keep = wv;
            wv->ExecuteScript(kLoginProbeJs,
                Make<ScriptHandler>([platform, exists, keep](HRESULT hr, const std::wstring& j) {
                    std::string probe = SUCCEEDED(hr) ? u16to8(j) : "-1";
                    if (probe.find('0') != std::string::npos && probe.find('1') == std::string::npos) probe = "0";
                    std::string want = (probe == "0") ? "登录失效" : "已登录";
                    auto& C2 = AppCore::inst();
                    bool have = false;
                    for (auto& a : C2.listAccounts()) if (a.platform == platform) { have = true; break; }
                    if (!have) {
                        C2.addAccount(platform, "", u16to8(PlatZh(platform)), "");
                        C2.setAccountStatusByPlatform(platform, want);
                        Json st = Json::makeObj();
                        st.set("msg", Json::makeStr("已检测到 " + u16to8(PlatZh(platform)) + " 登录态，已加入账号中心"));
                        SendPanel("browse", st);
                        PushState();
                        return;
                    }
                    for (auto& a : C2.listAccounts()) {
                        if (a.platform == platform && a.status != want) {
                            C2.setAccountStatusByPlatform(platform, want);
                            PushState();
                            MobileDebug(("account: " + platform + " -> " + want).c_str());
                            break;
                        }
                    }
                }).Get());
            return;'''
rep(M, old_body, new_body, 'DetectLogin 双判据')

# 旧的后半段（exists && logged 自动加入）已并入上面，清理重复块
s = open(M, encoding='utf-8', errors='replace').read()
i = s.find('''            if (!exists && logged) {
                if (C2.addAccount(platform, "", u16to8(PlatZh(platform)), "")) {''')
if i > 0:
    j = s.find('        }).Get());', i)
    assert j > i
    s = s[:i] + s[j:]
    open(M, 'w', encoding='utf-8', newline='').write(s)
    print('ok: 清理旧自动加入块')

# ---------- panel：登录失效 状态（徽标/文案由 accBadge/accLabel 统一映射） ----------
rep(P, """function accBadge(s) {
  if (s === '已登录') return 'ok';""",
"""function accBadge(s) {
  if (s === '已登录') return 'ok';
  if (s === '登录失效') return 'warn';""", 'accBadge 登录失效')
rep(P, """function accLabel(s) {
  if (s === '已登录') return '已登录';""",
"""function accLabel(s) {
  if (s === '已登录') return '已登录';
  if (s === '登录失效') return '登录失效';""", 'accLabel 登录失效')
print('done')
