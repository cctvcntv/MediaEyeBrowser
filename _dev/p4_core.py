# -*- coding: utf-8 -*-
# p4: core.h + core.cpp — keywords rules (platform / sev / enabled) + schema migration
h_path = r'D:\AIbrower\MediaEyeBrowser\core.h'
h = open(h_path, encoding='utf-8').read()

old = '''struct Kw {
    int id = 0;
    std::string word, type;  // type: filter(过滤词) / sensitive(敏感词)
};'''
new = '''struct Kw {
    int id = 0;
    std::string word, type;  // type: filter(过滤词) / sensitive(敏感词)
    std::string platform;    // 生效平台（''=全部平台）；仅 sensitive 规则使用
    int sev = 3;             // 命中后预警等级 1-5（敏感词规则）
    bool enabled = true;     // 规则启用开关
};'''
assert h.count(old) == 1, 'core.h Kw struct'
h = h.replace(old, new)

old2 = '''    std::vector<Kw> listKeywords();
    bool addKeyword(const std::string& word, const std::string& type);
    bool delKeyword(int id);
    bool kwHit(const std::string& text, const std::string& type);  // 文本是否命中该类词'''
new2 = '''    std::vector<Kw> listKeywords();
    bool addKeyword(const std::string& word, const std::string& type,
                    const std::string& platform = "", int sev = 3);
    bool delKeyword(int id);
    bool kwSetPlatform(int id, const std::string& platform);  // 敏感词分平台（''=全部平台）
    bool kwSetSev(int id, int sev);                           // 命中预警等级 1-5
    bool kwSetEnabled(int id, bool on);                       // 规则启用/停用
    bool kwHit(const std::string& text, const std::string& type);  // 文本是否命中该类词'''
assert h.count(old2) == 1, 'core.h kw methods'
h = h.replace(old2, new2)
open(h_path, 'w', encoding='utf-8', newline='').write(h)
print('core.h ok')

c_path = r'D:\AIbrower\MediaEyeBrowser\core.cpp'
c = open(c_path, encoding='utf-8').read()

# migration: drop word UNIQUE + add cols
old3 = '''        // 首次建库：迁移现有平台为收藏种子'''
new3 = '''        // 旧库兼容：keywords 升级（去掉 word UNIQUE 单列约束 → 支持同词分平台多规则；补 platform/sev/enabled 列）
        {
            bool hasUniqueWord = false;
            sqlite3_stmt* st = nullptr;
            if (sqlite3_prepare_v2(db, "SELECT sql FROM sqlite_master WHERE type='table' AND name='keywords'", -1, &st, nullptr) == SQLITE_OK) {
                if (sqlite3_step(st) == SQLITE_ROW) {
                    const char* sql = (const char*)sqlite3_column_text(st, 0);
                    if (sql && strstr(sql, "word TEXT UNIQUE")) hasUniqueWord = true;
                }
                sqlite3_finalize(st);
            }
            if (hasUniqueWord) {
                sqlite3_exec(db,
                    "BEGIN;"
                    "CREATE TABLE keywords_new(id INTEGER PRIMARY KEY AUTOINCREMENT, word TEXT, type TEXT DEFAULT 'filter',"
                    " platform TEXT DEFAULT '', sev INTEGER DEFAULT 3, enabled INTEGER DEFAULT 1, ctime TEXT);"
                    "INSERT INTO keywords_new(id,word,type,platform,sev,enabled,ctime) SELECT id,word,type,'',3,1,ctime FROM keywords;"
                    "DROP TABLE keywords;"
                    "ALTER TABLE keywords_new RENAME TO keywords;"
                    "COMMIT;", nullptr, nullptr, nullptr);
            } else {
                auto hasKwCol = [&](const char* col) {
                    bool r = false;
                    sqlite3_stmt* st = nullptr;
                    if (sqlite3_prepare_v2(db, "PRAGMA table_info(keywords)", -1, &st, nullptr) == SQLITE_OK) {
                        while (sqlite3_step(st) == SQLITE_ROW) {
                            const char* cc = (const char*)sqlite3_column_text(st, 1);
                            if (cc && std::string(cc) == col) r = true;
                        }
                        sqlite3_finalize(st);
                    }
                    return r;
                };
                if (!hasKwCol("platform")) sqlite3_exec(db, "ALTER TABLE keywords ADD COLUMN platform TEXT DEFAULT ''", nullptr, nullptr, nullptr);
                if (!hasKwCol("sev")) sqlite3_exec(db, "ALTER TABLE keywords ADD COLUMN sev INTEGER DEFAULT 3", nullptr, nullptr, nullptr);
                if (!hasKwCol("enabled")) sqlite3_exec(db, "ALTER TABLE keywords ADD COLUMN enabled INTEGER DEFAULT 1", nullptr, nullptr, nullptr);
            }
        }
        // 首次建库：迁移现有平台为收藏种子'''
assert c.count(old3) == 1, 'core.cpp migration anchor'
c = c.replace(old3, new3)

# listKeywords: full columns
old4 = '''    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT id,word,type FROM keywords ORDER BY id", -1, &st, nullptr) == SQLITE_OK) {
        while (sqlite3_step(st) == SQLITE_ROW) {
            Kw k;
            k.id = sqlite3_column_int(st, 0);
            k.word = (const char*)sqlite3_column_text(st, 1);
            k.type = (const char*)sqlite3_column_text(st, 2);
            out.push_back(k);
        }
        sqlite3_finalize(st);
    }
    return out;
}'''
new4 = '''    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT id,word,type,COALESCE(platform,''),sev,enabled FROM keywords ORDER BY id", -1, &st, nullptr) == SQLITE_OK) {
        while (sqlite3_step(st) == SQLITE_ROW) {
            Kw k;
            k.id = sqlite3_column_int(st, 0);
            k.word = (const char*)sqlite3_column_text(st, 1);
            k.type = (const char*)sqlite3_column_text(st, 2);
            k.platform = (const char*)sqlite3_column_text(st, 3);
            k.sev = sqlite3_column_int(st, 4);
            k.enabled = sqlite3_column_int(st, 5) != 0;
            if (k.sev < 1 || k.sev > 5) k.sev = 3;
            out.push_back(k);
        }
        sqlite3_finalize(st);
    }
    return out;
}'''
assert c.count(old4) == 1, 'core.cpp listKeywords'
c = c.replace(old4, new4)

# addKeyword: platform-aware dedupe + new insert
old5 = '''bool AppCore::addKeyword(const std::string& word, const std::string& type) {
    if (!m || word.empty()) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "INSERT OR IGNORE INTO keywords(word,type,ctime) VALUES(?,?,?)", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_text(st, 1, word.c_str(), -1, nullptr);
    sqlite3_bind_text(st, 2, type.c_str(), -1, nullptr);
    sqlite3_bind_text(st, 3, nowStr().c_str(), -1, nullptr);
    bool ok = sqlite3_step(st) == SQLITE_DONE && sqlite3_changes(m->db) > 0;
    sqlite3_finalize(st);
    return ok;
}'''
new5 = '''bool AppCore::addKeyword(const std::string& word, const std::string& type,
                        const std::string& platform, int sev) {
    if (!m || word.empty()) return false;
    if (sev < 1 || sev > 5) sev = 3;
    // 同词+同类型+同平台 判重（不同平台允许并存 → 敏感词分平台策略）
    {
        sqlite3_stmt* q = nullptr;
        if (sqlite3_prepare_v2(m->db, "SELECT 1 FROM keywords WHERE word=?1 AND type=?2 AND COALESCE(platform,'')=?3 LIMIT 1", -1, &q, nullptr) == SQLITE_OK) {
            sqlite3_bind_text(q, 1, word.c_str(), -1, SQLITE_TRANSIENT);
            sqlite3_bind_text(q, 2, type.c_str(), -1, SQLITE_TRANSIENT);
            sqlite3_bind_text(q, 3, platform.c_str(), -1, SQLITE_TRANSIENT);
            if (sqlite3_step(q) == SQLITE_ROW) { sqlite3_finalize(q); return false; }
            sqlite3_finalize(q);
        }
    }
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "INSERT INTO keywords(word,type,platform,sev,enabled,ctime) VALUES(?,?,?,?,1,?)", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_text(st, 1, word.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 2, type.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 3, platform.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(st, 4, sev);
    sqlite3_bind_text(st, 5, nowStr().c_str(), -1, SQLITE_TRANSIENT);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

bool AppCore::kwSetPlatform(int id, const std::string& platform) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "UPDATE keywords SET platform=? WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_text(st, 1, platform.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(st, 2, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

bool AppCore::kwSetSev(int id, int sev) {
    if (!m) return false;
    if (sev < 1 || sev > 5) sev = 3;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "UPDATE keywords SET sev=? WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, sev);
    sqlite3_bind_int(st, 2, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

bool AppCore::kwSetEnabled(int id, bool on) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "UPDATE keywords SET enabled=? WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, on ? 1 : 0);
    sqlite3_bind_int(st, 2, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}'''
assert c.count(old5) == 1, 'core.cpp addKeyword'
c = c.replace(old5, new5)

# kwHit: only enabled + all-platform rows (global semantics kept for legacy callers)
old6 = '''    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT word FROM keywords WHERE type=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_text(st, 1, type.c_str(), -1, nullptr);
    bool hit = false;
    while (!hit && sqlite3_step(st) == SQLITE_ROW) {
        const char* w = (const char*)sqlite3_column_text(st, 0);
        if (w && text.find(w) != std::string::npos) hit = true;
    }
    sqlite3_finalize(st);
    return hit;
}'''
new6 = '''    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT word FROM keywords WHERE type=? AND enabled=1 AND COALESCE(platform,'')=''", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_text(st, 1, type.c_str(), -1, nullptr);
    bool hit = false;
    while (!hit && sqlite3_step(st) == SQLITE_ROW) {
        const char* w = (const char*)sqlite3_column_text(st, 0);
        if (w && text.find(w) != std::string::npos) hit = true;
    }
    sqlite3_finalize(st);
    return hit;
}'''
assert c.count(old6) == 1, 'core.cpp kwHit'
c = c.replace(old6, new6)

open(c_path, 'w', encoding='utf-8', newline='').write(c)
print('core.cpp ok — ALL DONE')
