# -*- coding: utf-8 -*-
"""需求实现（应用侧）：
   ① 右栏「开始自动浏览 / 模式 / 清空列表」按钮浅色底 → 与 AI过滤 勾选框一致的圆角背景
   ② 点右栏「实时信息」标签（6091）→ 工作台切到「实时信息」栏目
   ③ 工作台实时信息页所需命令：post_page（分页）/ post_del（单条删除）/ post_clear（一键清空）/ post_to_alert（AI研判加入预警）
   ④ 数据层：AppCore::listPostsPaged / delPost / clearPosts
"""
h = r'D:\AIbrower\MediaEyeBrowser\core.h'
c = r'D:\AIbrower\MediaEyeBrowser\core.cpp'
m = r'D:\AIbrower\MediaEyeBrowser\main.cpp'


def rep(path, old, new, tag, cnt=1):
    s = open(path, encoding='utf-8').read()
    n = s.count(old)
    assert n == cnt, '%s: %d' % (tag, n)
    open(path, 'w', encoding='utf-8', newline='').write(s.replace(old, new))
    print('ok:', tag)


# ---------- ① 右栏按钮圆角底（与勾选框完全一致：内缩 D(2)/D(3)、圆角 D(6)、底色 g_chromeBar）----------
rep(m, '''        {  // 总是填充：透明态=父背景色，hover 渐变，按下主色
            COLORREF base = rightSide ? g_chromeBar : g_chromeActive;
            COLORREF bg = pressed ? BlendCol(base, g_chromeAcc, 16)
                                  : BlendCol(base, g_chromeTextOn, 7 * hoverProg / 100);
            HBRUSH bb = CreateSolidBrush(bg);
            FillRect(dc, &r, bb);
            DeleteObject(bb);
            if (pressed) fg = g_chromeAcc;
        }''',
    '''        {  // 总是填充：透明态=父背景色，hover 渐变，按下主色
            COLORREF base = rightSide ? g_chromeBar : g_chromeActive;
            COLORREF bg = pressed ? BlendCol(base, g_chromeAcc, 16)
                                  : BlendCol(base, g_chromeTextOn, 7 * hoverProg / 100);
            if (rightSide) {
                // 右栏按钮（开始浏览/模式/清空列表等）用与勾选框一致的圆角底，
                // 不再是一整块方角浅色（用户要求统一视觉）
                HRGN hr = CreateRoundRectRgn(r.left + D(2), r.top + D(3), r.right - D(2), r.bottom - D(3), D(6), D(6));
                HBRUSH bb2 = CreateSolidBrush(bg);
                FillRgn(dc, hr, bb2);
                DeleteObject(bb2);
                DeleteObject(hr);
            } else {
                HBRUSH bb = CreateSolidBrush(bg);
                FillRect(dc, &r, bb);
                DeleteObject(bb);
            }
            if (pressed) fg = g_chromeAcc;
        }''', '右栏按钮圆角底')

# ---------- ② 实时信息标签 → 工作台实时信息栏目 ----------
rep(m, '''        if (id == ID_ALERT_LABEL) {
            // 点击右栏「预警信息」小节标签 → 工作台切到「预警信息」栏目
            g_workbenchTab = true;
            SetConsoleMode(true);
            if (g_panelWebview) g_panelWebview->ExecuteScript(L"switchPage('alerts')", nullptr);
            RefreshTabBar();
            ToastMsg("已打开工作台 · 预警信息");
            return 0;
        }''',
    '''        if (id == ID_ALERT_LABEL || id == ID_STREAM_LABEL) {
            // 点击右栏小节标签 → 工作台切到对应栏目（「预警信息」/「实时信息」）
            const wchar_t* page = (id == ID_ALERT_LABEL) ? L"alerts" : L"stream";
            g_workbenchTab = true;
            SetConsoleMode(true);
            if (g_panelWebview) {
                std::wstring js = L"switchPage('" + std::wstring(page) + L"')";
                g_panelWebview->ExecuteScript(js.c_str(), nullptr);
            }
            RefreshTabBar();
            ToastMsg(id == ID_ALERT_LABEL ? "已打开工作台 · 预警信息" : "已打开工作台 · 实时信息");
            return 0;
        }''', '实时信息标签跳转')

# ---------- ③ 命令：分页 / 删除 / 清空 / 加入预警 ----------
rep(m, '''    } else if (cmd == "kw_list") {''',
    '''    } else if (cmd == "post_page") {
        // 工作台「实时信息」页：分页取入库信息（含 id，供单条删除/加入预警）
        int page = (int)PN("page"), size = (int)PN("size");
        if (size <= 0) size = 20;
        if (size > 200) size = 200;                 // 入参兜底：避免一次拉爆
        int total = 0;
        std::string kw = P("kw");
        auto rows = C.listPostsPaged(page, size, total, kw);
        Json arr = Json::makeArr();
        for (auto& p : rows) {
            Json o = Json::makeObj();
            o.set("id", Json::makeNum(p.id));
            o.set("platform", Json::makeStr(p.platform));
            o.set("title", Json::makeStr(p.title));
            o.set("author", Json::makeStr(p.author));
            o.set("url", Json::makeStr(p.url));
            o.set("time", Json::makeStr(p.time));
            o.set("inAlerts", Json::makeBool(C.alertExists(p.url, p.title)));
            arr.push(o);
        }
        Json rp = Json::makeObj();
        rp.set("items", arr);
        rp.set("total", Json::makeNum(total));
        rp.set("page", Json::makeNum(page));
        rp.set("size", Json::makeNum(size));
        SendPanel("post_page", rp);
    } else if (cmd == "post_del") {
        int id = (int)PN("id");
        bool ok = (id > 0) && C.delPost(id);
        {   // 同步移出内存流缓冲，避免右栏列表仍显示已删条目
            auto& sb = C.streamBuf;
            sb.erase(std::remove_if(sb.begin(), sb.end(), [id](const Post& p) { return p.id == id; }), sb.end());
        }
        RefreshStreamList();
        SendPanel("post_done", Json::makeStr(ok ? "已删除该条实时信息" : "删除失败：条目不存在"));
        PushState();
    } else if (cmd == "post_clear") {
        int n = C.clearPosts();                     // 入库数据 + 内存流缓冲一并清空（面板侧已二次确认）
        RefreshStreamList();
        SendPanel("posts", Json::makeArr());
        SendPanel("post_done", Json::makeStr("已清空实时信息列表（" + std::to_string(n) + " 条）"));
        PushState();
    } else if (cmd == "post_to_alert") {
        int id = (int)PN("id");
        auto rows = C.findPostsByIds({ id });
        if (rows.empty()) {
            SendPanel("post_done", Json::makeStr("加入预警失败：条目不存在"));
        } else {
            auto& p = rows[0];
            // 复用采集链路同一门卫：AI研判勾选且大模型可用 → 先研判后入库；否则直接入库
            AiGatePush(p.platform, p.title, p.author, p.url, false, 3);
            SendPanel("post_done", Json::makeStr(g_aiJudge ? "已提交 AI 研判，通过后加入预警" : "已加入预警信息"));
            PostMessageW(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
            PushState();
        }
    } else if (cmd == "kw_list") {''', '命令实现')

# ---------- ④ 数据层 ----------
rep(h, '''    void loadRecentStream(int limit = 200);   // 启动时把最近入库信息载入实时流缓冲（否则重启后右栏实时信息为空）''',
    '''    void loadRecentStream(int limit = 200);   // 启动时把最近入库信息载入实时流缓冲（否则重启后右栏实时信息为空）
    std::vector<Post> listPostsPaged(int page, int size, int& total, const std::string& kw = "");  // 工作台实时信息分页
    std::vector<Post> findPostsByIds(const std::vector<int>& ids);   // 按 id 取条目（加入预警等）
    bool delPost(int id);                     // 删除单条实时信息
    int  clearPosts();                        // 一键清空实时信息（返回删除条数），同时清内存流缓冲
    bool alertExists(const std::string& url, const std::string& title);  // 是否已在预警列表（界面标记）''', 'core.h 声明')

rep(c, '''int AppCore::countAll() {''',
    '''// ---- 工作台「实时信息」页数据层 ----
std::vector<Post> AppCore::listPostsPaged(int page, int size, int& total, const std::string& kw) {
    std::vector<Post> out;
    total = 0;
    if (!m) return out;
    if (page < 1) page = 1;
    if (size <= 0) size = 20;
    if (size > 200) size = 200;                   // 防御：异常入参不至于一次拉爆
    std::string where = "1=1";
    if (!kw.empty()) where += " AND (title LIKE '%'||?1||'%' OR author LIKE '%'||?1||'%'"
                              " OR url LIKE '%'||?1||'%' OR platform LIKE '%'||?1||'%')";
    {
        sqlite3_stmt* st = nullptr;
        std::string sql = "SELECT COUNT(*) FROM posts WHERE " + where;
        if (sqlite3_prepare_v2(m->db, sql.c_str(), -1, &st, nullptr) == SQLITE_OK) {
            if (!kw.empty()) sqlite3_bind_text(st, 1, kw.c_str(), -1, SQLITE_TRANSIENT);
            if (sqlite3_step(st) == SQLITE_ROW) total = sqlite3_column_int(st, 0);
            sqlite3_finalize(st);
        }
    }
    sqlite3_stmt* st = nullptr;
    std::string sql = "SELECT id,platform,title,author,url,content,sentiment,category,time FROM posts WHERE "
                      + where + " ORDER BY id DESC LIMIT " + std::to_string(size)
                      + " OFFSET " + std::to_string((page - 1) * size);
    if (sqlite3_prepare_v2(m->db, sql.c_str(), -1, &st, nullptr) != SQLITE_OK) return out;
    if (!kw.empty()) sqlite3_bind_text(st, 1, kw.c_str(), -1, SQLITE_TRANSIENT);
    while (sqlite3_step(st) == SQLITE_ROW) {
        Post p;
        p.id = sqlite3_column_int(st, 0);
        p.platform = ColStr(st, 1);
        p.title = ColStr(st, 2);
        p.author = ColStr(st, 3);
        p.url = ColStr(st, 4);
        p.content = ColStr(st, 5);
        p.sentiment = ColStr(st, 6);
        p.category = ColStr(st, 7);
        p.time = ColStr(st, 8);
        out.push_back(p);
    }
    sqlite3_finalize(st);
    return out;
}

std::vector<Post> AppCore::findPostsByIds(const std::vector<int>& ids) {
    std::vector<Post> out;
    if (!m || ids.empty()) return out;
    std::string in;
    for (size_t i = 0; i < ids.size(); i++) in += (i ? "," : "") + std::to_string(ids[i]);
    sqlite3_stmt* st = nullptr;
    std::string sql = "SELECT id,platform,title,author,url,content,sentiment,category,time FROM posts WHERE id IN (" + in + ")";
    if (sqlite3_prepare_v2(m->db, sql.c_str(), -1, &st, nullptr) != SQLITE_OK) return out;
    while (sqlite3_step(st) == SQLITE_ROW) {
        Post p;
        p.id = sqlite3_column_int(st, 0);
        p.platform = ColStr(st, 1);
        p.title = ColStr(st, 2);
        p.author = ColStr(st, 3);
        p.url = ColStr(st, 4);
        p.content = ColStr(st, 5);
        p.sentiment = ColStr(st, 6);
        p.category = ColStr(st, 7);
        p.time = ColStr(st, 8);
        out.push_back(p);
    }
    sqlite3_finalize(st);
    return out;
}

bool AppCore::delPost(int id) {
    if (!m || id <= 0) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "DELETE FROM posts WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE && sqlite3_changes(m->db) > 0;
    sqlite3_finalize(st);
    return ok;
}

int AppCore::clearPosts() {
    if (!m) return 0;
    int n = sqlite3_changes(m->db);
    sqlite3_exec(m->db, "DELETE FROM posts", nullptr, nullptr, nullptr);
    n = sqlite3_changes(m->db);
    streamBuf.clear();
    return n < 0 ? 0 : n;
}

bool AppCore::alertExists(const std::string& url, const std::string& title) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    const char* sql = "SELECT COUNT(*) FROM alerts WHERE (url<>'' AND url=?) OR (title=?)";
    if (sqlite3_prepare_v2(m->db, sql, -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_text(st, 1, url.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 2, title.c_str(), -1, SQLITE_TRANSIENT);
    bool found = false;
    if (sqlite3_step(st) == SQLITE_ROW) found = sqlite3_column_int(st, 0) > 0;
    sqlite3_finalize(st);
    return found;
}

int AppCore::countAll() {''', 'core.cpp 数据层')

# ---------- ⑤ 面板缓存键 bump（改了 panel.html 必须同步）----------
rep(m, 'wv3->Navigate(L"https://panel/panel.html?v=20260911d");',
    'wv3->Navigate(L"https://panel/panel.html?v=20260911e");', '缓存键 bump')

# ---------- core.cpp 需要 <algorithm>（remove_if）----------
s = open(c, encoding='utf-8').read()
if '#include <algorithm>' not in s:
    s = s.replace('#include "core.h"', '#include <algorithm>   // remove_if（流缓冲同步删除）\n#include "core.h"', 1)
    if '#include <algorithm>' not in s:
        s = '#include <algorithm>\n' + s
    open(c, 'w', encoding='utf-8', newline='').write(s)
    print('ok: core.cpp 补 <algorithm>')
print('应用侧实现完成')
