# -*- coding: utf-8 -*-
# p1: normalize line endings to LF + core.h + core.cpp additions (judge_log)
import io, sys

def norm(path):
    b = open(path, 'rb').read()
    if b'\r\n' in b:
        open(path, 'wb').write(b.replace(b'\r\n', b'\n'))
        print('normalized LF:', path)
    else:
        print('already LF  :', path)

for p in [r'D:\AIbrower\MediaEyeBrowser\main.cpp',
          r'D:\AIbrower\MediaEyeBrowser\core.cpp',
          r'D:\AIbrower\MediaEyeBrowser\core.h',
          r'D:\AIbrower\MediaEyeBrowser\panel\panel.html']:
    norm(p)

# ---------- core.h ----------
h = open(r'D:\AIbrower\MediaEyeBrowser\core.h', encoding='utf-8').read()

A1_old = '''    int severity = 3;  // 五级严重度 1-5（AI 研判写入；默认 3 级）
};

struct Kw {'''
A1_new = '''    int severity = 3;  // 五级严重度 1-5（AI 研判写入；默认 3 级）
};

// AI 研判历史（judge_log：单条/批量/门卫研判留痕 + 每日摘要）
struct JudgeLog {
    int id = 0;
    int alertId = 0;      // 关联预警 id；0=非单条预警（如每日摘要）
    std::string platform, title, sentiment, note, model, time;
    int severity = 0;     // 五级 1-5（摘要类记录=0）
};

struct Kw {'''
assert h.count(A1_old) == 1, 'core.h A1 anchor'
h = h.replace(A1_old, A1_new)

A2_old = '''    void clearAlerts();  // 一键清空全部预警
'''
A2_new = '''    void clearAlerts();  // 一键清空全部预警

    // ---- AI 研判历史（judge_log） ----
    std::vector<JudgeLog> listJudgeLogs(int limit = 100);
    int addJudgeLog(int alertId, const std::string& platform, const std::string& title,
                    const std::string& sentiment, int severity, const std::string& note,
                    const std::string& model);
    bool delJudgeLog(int id);
    void clearJudgeLogs();
'''
assert h.count(A2_old) == 1, 'core.h A2 anchor'
h = h.replace(A2_old, A2_new)
open(r'D:\AIbrower\MediaEyeBrowser\core.h', 'w', encoding='utf-8', newline='').write(h)
print('core.h patched')

# ---------- core.cpp ----------
c = open(r'D:\AIbrower\MediaEyeBrowser\core.cpp', encoding='utf-8').read()

B1_old = '"CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT, title TEXT, platform TEXT, time TEXT);";'
B1_new = ('"CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT, title TEXT, platform TEXT, time TEXT);"\n'
          '            "CREATE TABLE IF NOT EXISTS judge_log(id INTEGER PRIMARY KEY AUTOINCREMENT, alert_id INTEGER DEFAULT 0, platform TEXT, title TEXT, sentiment TEXT, severity INTEGER DEFAULT 0, note TEXT, model TEXT, created_at TEXT);";')
assert c.count(B1_old) == 1, 'core.cpp B1 anchor'
c = c.replace(B1_old, B1_new)

B2_old = '''void AppCore::clearAlerts() {
    if (!m) return;
    sqlite3_exec(m->db, "DELETE FROM alerts", nullptr, nullptr, nullptr);
}
'''
B2_new = '''void AppCore::clearAlerts() {
    if (!m) return;
    sqlite3_exec(m->db, "DELETE FROM alerts", nullptr, nullptr, nullptr);
}

// ---- AI 研判历史（judge_log） ----
std::vector<JudgeLog> AppCore::listJudgeLogs(int limit) {
    std::vector<JudgeLog> out;
    if (!m) return out;
    if (limit <= 0) limit = 100;
    sqlite3_stmt* st = nullptr;
    std::string sql = "SELECT id,alert_id,platform,title,sentiment,severity,note,model,created_at FROM judge_log ORDER BY id DESC LIMIT " + std::to_string(limit);
    if (sqlite3_prepare_v2(m->db, sql.c_str(), -1, &st, nullptr) != SQLITE_OK) return out;
    while (sqlite3_step(st) == SQLITE_ROW) {
        JudgeLog j;
        j.id = sqlite3_column_int(st, 0);
        j.alertId = sqlite3_column_int(st, 1);
        auto cc = [&](int i) { const unsigned char* t = sqlite3_column_text(st, i); return t ? (const char*)t : ""; };
        j.platform = cc(2); j.title = cc(3); j.sentiment = cc(4);
        j.severity = sqlite3_column_int(st, 5);
        j.note = cc(6); j.model = cc(7); j.time = cc(8);
        out.push_back(j);
    }
    sqlite3_finalize(st);
    return out;
}

int AppCore::addJudgeLog(int alertId, const std::string& platform, const std::string& title,
                         const std::string& sentiment, int severity, const std::string& note,
                         const std::string& model) {
    if (!m) return 0;
    if (severity < 0 || severity > 5) severity = 0;
    sqlite3_stmt* st = nullptr;
    const char* sql = "INSERT INTO judge_log(alert_id,platform,title,sentiment,severity,note,model,created_at) VALUES(?,?,?,?,?,?,?,?)";
    if (sqlite3_prepare_v2(m->db, sql, -1, &st, nullptr) != SQLITE_OK) return 0;
    sqlite3_bind_int(st, 1, alertId);
    sqlite3_bind_text(st, 2, platform.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 3, title.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 4, sentiment.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(st, 5, severity);
    sqlite3_bind_text(st, 6, note.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 7, model.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 8, nowTimeStr().c_str(), -1, SQLITE_TRANSIENT);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok ? (int)sqlite3_last_insert_rowid(m->db) : 0;
}

bool AppCore::delJudgeLog(int id) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "DELETE FROM judge_log WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

void AppCore::clearJudgeLogs() {
    if (!m) return;
    sqlite3_exec(m->db, "DELETE FROM judge_log", nullptr, nullptr, nullptr);
}
'''
assert c.count(B2_old) == 1, 'core.cpp B2 anchor'
c = c.replace(B2_old, B2_new)
open(r'D:\AIbrower\MediaEyeBrowser\core.cpp', 'w', encoding='utf-8', newline='').write(c)
print('core.cpp patched')
print('ALL OK')
