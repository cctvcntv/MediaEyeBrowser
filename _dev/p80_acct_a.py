# -*- coding: utf-8 -*-
"""账号中心增强：① Cookie 剩余有效期展示 ② 进入账号中心后台隐形标签逐个巡检"""
import re

ROOT = r'D:\AIbrower\MediaEyeBrowser'
H, C, M, P = ROOT + r'\core.h', ROOT + r'\core.cpp', ROOT + r'\main.cpp', ROOT + r'\panel\panel.html'


def rep(path, old, new, tag, cnt=1):
    s = open(path, encoding='utf-8', errors='replace').read()
    n = s.count(old)
    assert n == cnt, '%s: 命中 %d' % (tag, n)
    open(path, 'w', encoding='utf-8', newline='').write(s.replace(old, new, cnt))
    print('ok:', tag)


# ---------------- A. 数据结构：Cookie 有效期 ----------------
rep(H, '''struct Account {
    int id = 0;
    std::string platform, phone, nickname, status;
};''',
'''struct Account {
    int id = 0;
    std::string platform, phone, nickname, status;
    std::string cookieExp;    // 登录 Cookie 到期日（YYYY-MM-DD，空=会话级/未知）
    int cookieDays = -1;      // 距到期天数（-1=未知，0=已过期）
};''', 'Account 增加有效期字段')

rep(H, '''    bool setAccountStatusByPlatform(const std::string& platform, const std::string& status);''',
'''    bool setAccountStatusByPlatform(const std::string& platform, const std::string& status);
    bool setAccountCookieInfo(const std::string& platform, const std::string& exp, int days);''', '声明 setAccountCookieInfo')

# ---------------- A. core.cpp：迁移 + 读列 + 写入 ----------------
rep(C, '''            if (!hasChecked) sqlite3_exec(db, "ALTER TABLE accounts ADD COLUMN checked_at TEXT", nullptr, nullptr, nullptr);
        }''',
'''            if (!hasChecked) sqlite3_exec(db, "ALTER TABLE accounts ADD COLUMN checked_at TEXT", nullptr, nullptr, nullptr);
            bool hasExp = false, hasDays = false;
            sqlite3_stmt* st2 = nullptr;
            if (sqlite3_prepare_v2(db, "PRAGMA table_info(accounts)", -1, &st2, nullptr) == SQLITE_OK) {
                while (sqlite3_step(st2) == SQLITE_ROW) {
                    const char* c = (const char*)sqlite3_column_text(st2, 1);
                    if (!c) continue;
                    if (std::string(c) == "cookie_exp") hasExp = true;
                    if (std::string(c) == "cookie_days") hasDays = true;
                }
                sqlite3_finalize(st2);
            }
            if (!hasExp) sqlite3_exec(db, "ALTER TABLE accounts ADD COLUMN cookie_exp TEXT", nullptr, nullptr, nullptr);
            if (!hasDays) sqlite3_exec(db, "ALTER TABLE accounts ADD COLUMN cookie_days INTEGER DEFAULT -1", nullptr, nullptr, nullptr);
        }''', 'accounts 有效期列迁移')

rep(C, '''    if (sqlite3_prepare_v2(m->db, "SELECT id,platform,phone,nickname,status FROM accounts ORDER BY id", -1, &st, nullptr) == SQLITE_OK) {''',
'''    if (sqlite3_prepare_v2(m->db, "SELECT id,platform,phone,nickname,status,cookie_exp,cookie_days FROM accounts ORDER BY id",
                           -1, &st, nullptr) == SQLITE_OK) {''', 'listAccounts 查询加列')

rep(C, '''bool AppCore::setAccountStatusByPlatform(const std::string& platform, const std::string& status) {''',
'''bool AppCore::setAccountCookieInfo(const std::string& platform, const std::string& exp, int days) {
    if (!m || platform.empty()) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "UPDATE accounts SET cookie_exp=?1, cookie_days=?2 WHERE platform=?3",
                           -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_text(st, 1, exp.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(st, 2, days);
    sqlite3_bind_text(st, 3, platform.c_str(), -1, SQLITE_TRANSIENT);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

bool AppCore::setAccountStatusByPlatform(const std::string& platform, const std::string& status) {''', '实现 setAccountCookieInfo')

print('A 结构完成')
