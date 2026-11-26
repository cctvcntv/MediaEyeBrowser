# -*- coding: utf-8 -*-
"""录制/回放 + 功能框：工具栏图标、录制引擎(注入JS)、可信回放(CDP)、增量内容采集"""
ROOT = r'D:\AIbrower\MediaEyeBrowser'
M = ROOT + r'\main.cpp'
C = ROOT + r'\core.cpp'
H = ROOT + r'\core.h'


def rep(path, old, new, tag, cnt=1):
    s = open(path, encoding='utf-8', errors='replace').read()
    n = s.count(old)
    assert n == cnt, '%s: 命中 %d' % (tag, n)
    open(path, 'w', encoding='utf-8', newline='').write(s.replace(old, new, cnt))
    print('ok:', tag)


# ---------------- 1. 存储：动作方案表 ----------------
rep(H, '''    bool assignPlan(int bookmarkId, int planId);        // 收藏项绑定方案（0=跟随默认）''',
'''    bool assignPlan(int bookmarkId, int planId);        // 收藏项绑定方案（0=跟随默认）
    // ---- 录制方案（鼠标键盘动作序列） ----
    struct ActionPlan { int id = 0; std::string name, site, steps, created; };
    std::vector<ActionPlan> listActionPlans();
    int saveActionPlan(const std::string& name, const std::string& site, const std::string& steps);
    bool delActionPlan(int id);''', 'core.h 动作方案 API')

rep(C, '''            if (!hasExp) sqlite3_exec(db, "ALTER TABLE accounts ADD COLUMN cookie_exp TEXT", nullptr, nullptr, nullptr);''',
'''            sqlite3_exec(db, "CREATE TABLE IF NOT EXISTS action_plans(id INTEGER PRIMARY KEY AUTOINCREMENT,"
                             "name TEXT, site TEXT, steps TEXT, created_at TEXT);", nullptr, nullptr, nullptr);
            if (!hasExp) sqlite3_exec(db, "ALTER TABLE accounts ADD COLUMN cookie_exp TEXT", nullptr, nullptr, nullptr);''', 'core.cpp 建 action_plans')

s = open(C, encoding='utf-8', errors='replace').read()
if 'AppCore::listActionPlans' not in s:
    s = s.rstrip() + r'''

// ================= 录制方案（鼠标键盘动作） =================
std::vector<AppCore::ActionPlan> AppCore::listActionPlans() {
    std::vector<ActionPlan> out;
    if (!m) return out;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT id,name,site,steps,created_at FROM action_plans ORDER BY id DESC",
                           -1, &st, nullptr) == SQLITE_OK) {
        while (sqlite3_step(st) == SQLITE_ROW) {
            ActionPlan a;
            a.id = sqlite3_column_int(st, 0);
            a.name = ColStr(st, 1);
            a.site = ColStr(st, 2);
            a.steps = ColStr(st, 3);
            a.created = ColStr(st, 4);
            out.push_back(a);
        }
        sqlite3_finalize(st);
    }
    return out;
}

int AppCore::saveActionPlan(const std::string& name, const std::string& site, const std::string& steps) {
    if (!m || name.empty()) return 0;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "INSERT INTO action_plans(name,site,steps,created_at) VALUES(?,?,?,datetime('now','localtime'))",
                           -1, &st, nullptr) != SQLITE_OK) return 0;
    sqlite3_bind_text(st, 1, name.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 2, site.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 3, steps.c_str(), -1, SQLITE_TRANSIENT);
    int rc = sqlite3_step(st);
    sqlite3_finalize(st);
    if (rc != SQLITE_DONE) return 0;
    return (int)sqlite3_last_insert_rowid(m->db);
}

bool AppCore::delActionPlan(int id) {
    if (!m || id <= 0) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "DELETE FROM action_plans WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}
'''
    open(C, 'w', encoding='utf-8', newline='').write(s)
    print('ok: core.cpp 动作方案实现')

# ---------------- 2. 工具栏图标（收藏与保存之间） ----------------
rep(M, '''#define ID_BTN_SAVEPAGE 5111  // 保存网页(MHTML)''',
    '''#define ID_BTN_SAVEPAGE 5111  // 保存网页(MHTML)
#define ID_BTN_REC 5114        // 录制/播放浏览动作（收藏与保存之间）
#define ID_RBOX_PLAY 7101
#define ID_RBOX_REC 7102
#define ID_RBOX_SAVE 7103''', '按钮 ID')

rep(M, '''    if (star) MW(star, rc.right - 164, 30, 34, 30, TRUE);''',
'''    if (star) MW(star, rc.right - 200, 30, 34, 30, TRUE);
    if (HWND rb = GetDlgItem(g_hwnd, ID_BTN_REC)) MW(rb, rc.right - 160, 30, 30, 30, TRUE);''', 'SetLayout 让位')

rep(M, '''            HWND st = CW(L"BUTTON", L"★", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                    rcR - 164, 42, 34, 30, hwnd, (HMENU)(INT_PTR)ID_BTN_ADDBM, nullptr, nullptr);
            SendMessageW(st, WM_SETFONT, (WPARAM)GetFontBar(), TRUE);
            EnableHover(st);''',
'''            HWND st = CW(L"BUTTON", L"★", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                    rcR - 200, 42, 34, 30, hwnd, (HMENU)(INT_PTR)ID_BTN_ADDBM, nullptr, nullptr);
            SendMessageW(st, WM_SETFONT, (WPARAM)GetFontBar(), TRUE);
            EnableHover(st);
            HWND rcb = CW(L"BUTTON", L"", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                    rcR - 160, 42, 30, 30, hwnd, (HMENU)(INT_PTR)ID_BTN_REC, nullptr, nullptr);
            SendMessageW(rcb, WM_SETFONT, (WPARAM)GetFontBar(), TRUE);
            EnableHover(rcb);''', '创建录制按钮')

rep(M, '''    else if (id == ID_BTN_SAVEPAGE) return L"保存网页";''',
    '''    else if (id == ID_BTN_SAVEPAGE) return L"保存网页";
    else if (id == ID_BTN_REC) return L"录制 / 播放浏览动作";''', '提示文案')

print('阶段一完成')
