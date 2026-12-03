// MediaEye C++ 原生核心实现
#include "core.h"


#include <windows.h>
#include <shlobj.h>
#include <sqlite3.h>
#include <dpapi.h>
#pragma comment(lib, "crypt32.lib")

// ==================== 凭据加密（Windows DPAPI，当前用户作用域）====================
// accounts.cookie 落库前加密为 "dpapi:<base64>"；历史明文透明兼容。
static std::string B64E(const std::string& in) {
    static const char* t = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    std::string out; int val = 0, bits = -6;
    for (unsigned char ch : in) {
        val = (val << 8) + ch; bits += 8;
        while (bits >= 0) { out += t[(val >> bits) & 63]; bits -= 6; }
    }
    if (bits > -6) out += t[((val << 8) >> (bits + 8)) & 63];
    while (out.size() % 4) out += '=';
    return out;
}
static std::string B64D(const std::string& in) {
    static int rev[256]; static bool init = false;
    if (!init) {
        for (int i = 0; i < 256; i++) rev[i] = -1;
        const char* t = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        for (int i = 0; t[i]; i++) rev[(unsigned char)t[i]] = i;
        init = true;
    }
    std::string out; int val = 0, bits = -8;
    for (unsigned char ch : in) {
        if (ch == '=' || rev[ch] < 0) continue;
        val = (val << 6) + rev[ch]; bits += 6;
        if (bits >= 0) { out += (char)((val >> bits) & 0xFF); bits -= 8; }
    }
    return out;
}

std::string DpapiSeal(const std::string& plain) {
    if (plain.empty() || plain.rfind("dpapi:", 0) == 0) return plain;
    DATA_BLOB in{}, out{};
    in.pbData = (BYTE*)plain.data(); in.cbData = (DWORD)plain.size();
    if (!CryptProtectData(&in, L"MediaEye-cookie", nullptr, nullptr, nullptr, CRYPTPROTECT_UI_FORBIDDEN, &out))
        return plain;
    std::string blob((char*)out.pbData, out.cbData);
    LocalFree(out.pbData);
    return "dpapi:" + B64E(blob);
}

std::string DpapiOpen(const std::string& stored) {
    if (stored.rfind("dpapi:", 0) != 0) return stored;
    std::string blob = B64D(stored.substr(6));
    if (blob.empty()) return "";
    DATA_BLOB in{}, out{};
    in.pbData = (BYTE*)blob.data(); in.cbData = (DWORD)blob.size();
    if (!CryptUnprotectData(&in, nullptr, nullptr, nullptr, nullptr, CRYPTPROTECT_UI_FORBIDDEN, &out)) return "";
    std::string plain((char*)out.pbData, out.cbData);
    LocalFree(out.pbData);
    return plain;
}

// 前向声明：init() 内的历史数据规范化（实现在文件后半段）
static int NormalizePlatformsDb(sqlite3* db);

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <fstream>
#include <functional>
#include <sstream>

// ================= UTF 转换 =================
std::wstring u8to16(const std::string& s) {
    if (s.empty()) return L"";
    int n = MultiByteToWideChar(CP_UTF8, 0, s.c_str(), (int)s.size(), nullptr, 0);
    std::wstring w(n, 0);
    MultiByteToWideChar(CP_UTF8, 0, s.c_str(), (int)s.size(), &w[0], n);
    return w;
}

std::string u16to8(const std::wstring& w) {
    if (w.empty()) return "";
    int n = WideCharToMultiByte(CP_UTF8, 0, w.c_str(), (int)w.size(), nullptr, 0, nullptr, nullptr);
    std::string s(n, 0);
    WideCharToMultiByte(CP_UTF8, 0, w.c_str(), (int)w.size(), &s[0], n, nullptr, nullptr);
    return s;
}

// ================= 极简 JSON =================
static void skipWs(const std::string& s, size_t& i) {
    while (i < s.size() && (s[i] == ' ' || s[i] == '\t' || s[i] == '\n' || s[i] == '\r')) i++;
}

static std::string parseStr(const std::string& s, size_t& i) {
    if (s[i] != '"') return "";
    i++;
    std::string out;
    while (i < s.size()) {
        char c = s[i++];
        if (c == '"') break;
        if (c == '\\' && i < s.size()) {
            char e = s[i++];
            switch (e) {
                case 'n': out += '\n'; break;
                case 't': out += '\t'; break;
                case 'r': out += '\r'; break;
                case '\\': out += '\\'; break;
                case '"': out += '"'; break;
                case '/': out += '/'; break;
                case 'u': {
                    if (i + 4 <= s.size()) {
                        unsigned cp = 0;
                        for (int k = 0; k < 4; k++) {
                            char h = s[i + k];
                            cp <<= 4;
                            if (h >= '0' && h <= '9') cp |= (h - '0');
                            else if (h >= 'a' && h <= 'f') cp |= (h - 'a' + 10);
                            else if (h >= 'A' && h <= 'F') cp |= (h - 'A' + 10);
                        }
                        i += 4;
                        // UTF-16 -> UTF-8
                        if (cp < 0x80) out += (char)cp;
                        else if (cp < 0x800) {
                            out += (char)(0xC0 | (cp >> 6));
                            out += (char)(0x80 | (cp & 0x3F));
                        } else {
                            out += (char)(0xE0 | (cp >> 12));
                            out += (char)(0x80 | ((cp >> 6) & 0x3F));
                            out += (char)(0x80 | (cp & 0x3F));
                        }
                    }
                    break;
                }
                default: out += e;
            }
        } else out += c;
    }
    return out;
}

Json Json::parse(const std::string& s) {
    size_t i = 0;
    skipWs(s, i);
    Json v;
    if (i >= s.size()) return v;
    char c = s[i];
    if (c == '{') {
        v.type = OBJ;
        i++;
        skipWs(s, i);
        if (i < s.size() && s[i] == '}') { i++; return v; }
        while (i < s.size()) {
            skipWs(s, i);
            std::string k = parseStr(s, i);
            skipWs(s, i);
            if (i < s.size() && s[i] == ':') i++;
            skipWs(s, i);
            v.obj.emplace_back(k, parse(s.substr(i)));
            // 跳过已解析部分
            size_t j = i; int depth = 0; bool inStr = false;
            for (; j < s.size(); j++) {
                char x = s[j];
                if (inStr) { if (x == '\\') j++; else if (x == '"') inStr = false; }
                else if (x == '"') inStr = true;
                else if (x == '{' || x == '[') depth++;
                else if (x == '}' || x == ']') { if (depth == 0) break; depth--; }
                else if (x == ',' && depth == 0) break;
            }
            i = j;
            skipWs(s, i);
            if (i < s.size() && s[i] == ',') { i++; continue; }
            if (i < s.size() && s[i] == '}') { i++; break; }
        }
    } else if (c == '[') {
        v.type = ARR;
        i++;
        skipWs(s, i);
        if (i < s.size() && s[i] == ']') { i++; return v; }
        while (i < s.size()) {
            Json item = parse(s.substr(i));
            v.arr.push_back(item);
            size_t j = i; int depth = 0; bool inStr = false;
            for (; j < s.size(); j++) {
                char x = s[j];
                if (inStr) { if (x == '\\') j++; else if (x == '"') inStr = false; }
                else if (x == '"') inStr = true;
                else if (x == '{' || x == '[') depth++;
                else if (x == '}' || x == ']') { if (depth == 0) break; depth--; }
                else if (x == ',' && depth == 0) break;
            }
            i = j;
            skipWs(s, i);
            if (i < s.size() && s[i] == ',') { i++; continue; }
            if (i < s.size() && s[i] == ']') { i++; break; }
        }
    } else if (c == '"') {
        v.type = STR;
        v.str = parseStr(s, i);
    } else if (c == 't') { v.type = BOOL; v.b = true; }
    else if (c == 'f') { v.type = BOOL; v.b = false; }
    else if (c == 'n') { v.type = NUL; }
    else {
        v.type = NUM;
        size_t j = i;
        while (j < s.size() && (isdigit((unsigned char)s[j]) || s[j] == '-' || s[j] == '.' || s[j] == 'e' || s[j] == 'E' || s[j] == '+')) j++;
        v.num = atof(s.substr(i, j - i).c_str());
    }
    return v;
}

std::string Json::dump() const {
    std::ostringstream o;
    switch (type) {
        case NUL: o << "null"; break;
        case BOOL: o << (b ? "true" : "false"); break;
        case NUM: o << num; break;
        case STR: {
            o << '"';
            for (char c : str) {
                if (c == '"') o << "\\\"";
                else if (c == '\\') o << "\\\\";
                else if (c == '\n') o << "\\n";
                else if (c == '\t') o << "\\t";
                else if (c == '\r') o << "\\r";
                else if ((unsigned char)c < 0x20) {
                    char buf[8];
                    _snprintf_s(buf, sizeof(buf), _TRUNCATE, "\\u%04x", (unsigned char)c);
                    o << buf;
                }
                else o << c;
            }
            o << '"';
            break;
        }
        case ARR: {
            o << '[';
            for (size_t i = 0; i < arr.size(); i++) { if (i) o << ','; o << arr[i].dump(); }
            o << ']';
            break;
        }
        case OBJ: {
            o << '{';
            for (size_t i = 0; i < obj.size(); i++) {
                if (i) o << ',';
                o << '"' << obj[i].first << "\":" << obj[i].second.dump();
            }
            o << '}';
            break;
        }
    }
    return o.str();
}

const Json* Json::get(const std::string& k) const {
    for (auto& p : obj) if (p.first == k) return &p.second;
    return nullptr;
}
Json Json::makeStr(const std::string& v) { Json j; j.type = STR; j.str = v; return j; }
Json Json::makeNum(double v) { Json j; j.type = NUM; j.num = v; return j; }
Json Json::makeBool(bool v) { Json j; j.type = BOOL; j.b = v; return j; }
Json Json::makeArr() { Json j; j.type = ARR; return j; }
Json Json::makeObj() { Json j; j.type = OBJ; return j; }
void Json::set(const std::string& k, Json v) { obj.emplace_back(k, std::move(v)); }
void Json::push(Json v) { arr.push_back(std::move(v)); }

// ================= 平台 URL =================
std::string platformHomeUrl(const std::string& p) {
    static const std::map<std::string, std::string> M = {
        {"douyin", "https://www.douyin.com"}, {"xiaohongshu", "https://www.xiaohongshu.com"},
        {"bilibili", "https://www.bilibili.com"}, {"weibo", "https://weibo.com"},
        {"kuaishou", "https://www.kuaishou.com"}, {"zhihu", "https://www.zhihu.com"},
        {"toutiao", "https://www.toutiao.com"}, {"baidu", "https://top.baidu.com/board?tab=realtime"},
        {"tieba", "https://tieba.baidu.com"}, {"netease", "https://www.163.com"},
        {"sina", "https://www.sina.com.cn"}, {"sohu", "https://www.sohu.com"},
        {"qq", "https://news.qq.com"}, {"csdn", "https://www.csdn.net"},
        {"xigua", "https://www.ixigua.com"}, {"tiktok", "https://www.tiktok.com"},
        {"douban", "https://www.douban.com"}, {"weixin", "https://mp.weixin.qq.com"},
        {"xinhua", "https://www.news.cn"}, {"people", "https://www.people.com.cn"},
        {"cctv", "https://www.cctv.com"}, {"chinanews", "https://www.chinanews.com.cn"},
        {"cnr", "https://www.cnr.cn"}, {"gmw", "https://www.gmw.cn"},
        {"ifeng", "https://www.ifeng.com"}, {"thepaper", "https://www.thepaper.cn"},
        {"jiemian", "https://www.jiemian.com"}, {"caixin", "https://www.caixin.com"},
        {"huanqiu", "https://world.huanqiu.com"}, {"guancha", "https://www.guancha.cn"},
        {"mil81", "https://www.81.cn"}, {"kr36", "https://36kr.com"},
        {"huxiu", "https://www.huxiu.com"}, {"eastmoney", "https://www.eastmoney.com"},
        {"xueqiu", "https://xueqiu.com"}, {"dongchedi", "https://www.dongchedi.com"},
        {"hupu", "https://bbs.hupu.com"}, {"juejin", "https://juejin.cn"},
        {"generic", "https://www.baidu.com"},
    };
    auto it = M.find(p);
    return it != M.end() ? it->second : "https://www.baidu.com";
}

// ================= SQLite 封装 =================
struct AppCore::Impl {
    sqlite3* db = nullptr;

    ~Impl() { if (db) sqlite3_close(db); }

    bool init(const std::string& path) {
        if (sqlite3_open(path.c_str(), &db) != SQLITE_OK) return false;
        // 并发安全：WAL 允许"多读 + 单写"并行；busy_timeout 避免瞬时锁竞争直接失败
        // （实测：不加这两项时 UPDATE 会偶发失败 → 入库被判 rejected，属于隐性漏采）
        sqlite3_exec(db, "PRAGMA journal_mode=WAL", nullptr, nullptr, nullptr);
        sqlite3_exec(db, "PRAGMA synchronous=NORMAL", nullptr, nullptr, nullptr);
        sqlite3_busy_timeout(db, 5000);
        const char* sql =
            "CREATE TABLE IF NOT EXISTS posts("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, platform TEXT, title TEXT, author TEXT,"
            "url TEXT, content TEXT, sentiment TEXT, category TEXT, time TEXT, hash TEXT UNIQUE);"
            "CREATE TABLE IF NOT EXISTS accounts("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, platform TEXT, phone TEXT, nickname TEXT,"
            "cookie TEXT, status TEXT DEFAULT '正常');"
            "CREATE TABLE IF NOT EXISTS tasks("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, platform TEXT, mode TEXT, keyword TEXT,"
            "interval_s INTEGER DEFAULT 900, enabled INTEGER DEFAULT 1, count INTEGER DEFAULT 0, last_run INTEGER DEFAULT 0);"
            "CREATE TABLE IF NOT EXISTS metrics(id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, ok INTEGER, items INTEGER);"
            "CREATE TABLE IF NOT EXISTS ingest_stats(day TEXT, platform TEXT, source TEXT,"
            " dupe INTEGER DEFAULT 0," " seen INTEGER DEFAULT 0, stored INTEGER DEFAULT 0, rejected INTEGER DEFAULT 0," " PRIMARY KEY(day, platform, source));"
            "CREATE TABLE IF NOT EXISTS bookmarks(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, url TEXT, platform TEXT, sort INTEGER DEFAULT 0, parent_id INTEGER DEFAULT 0, is_folder INTEGER DEFAULT 0);"
            "CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY AUTOINCREMENT, platform TEXT, title TEXT, author TEXT,"
            "sentiment TEXT, note TEXT, time TEXT, url TEXT, severity INTEGER DEFAULT 3);"
            "CREATE TABLE IF NOT EXISTS keywords(id INTEGER PRIMARY KEY AUTOINCREMENT, word TEXT UNIQUE, type TEXT DEFAULT 'filter', ctime TEXT);"
            "CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT, title TEXT, platform TEXT, time TEXT);"
            "CREATE TABLE IF NOT EXISTS judge_log(id INTEGER PRIMARY KEY AUTOINCREMENT, alert_id INTEGER DEFAULT 0, platform TEXT, title TEXT, sentiment TEXT, severity INTEGER DEFAULT 0, note TEXT, model TEXT, created_at TEXT);"
            "CREATE TABLE IF NOT EXISTS llm_channels(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, base TEXT,"
            " key_enc TEXT, model TEXT, models TEXT, is_default INTEGER DEFAULT 0, sort INTEGER DEFAULT 0);";
        if (sqlite3_exec(db, sql, nullptr, nullptr, nullptr) != SQLITE_OK) return false;
        // 旧库兼容：alerts 缺 content 列则补
        // 平台规范化（幂等）：把历史遗留的空平台 / 裸域名纠正为正式平台 id
    { int nFix = NormalizePlatformsDb(db);
      if (nFix) { std::string msg = "platform-normalized: " + std::to_string(nFix) + "\n";
                  OutputDebugStringA(msg.c_str());
                  if (FILE* f = fopen("mobile_debug.log", "a")) { fputs(msg.c_str(), f); fclose(f); } } }
sqlite3_exec(db, "ALTER TABLE alerts ADD COLUMN content TEXT", nullptr, nullptr, nullptr);
    // 旧库兼容：ingest_stats 缺 dupe 列则补（采集去重口径，重复与失败分开统计）
    sqlite3_exec(db, "ALTER TABLE ingest_stats ADD COLUMN dupe INTEGER DEFAULT 0", nullptr, nullptr, nullptr);
    // 旧库兼容：alerts 表缺 url 列则补（ALTER）
        {
            bool hasUrl = false;
            sqlite3_stmt* st = nullptr;
            if (sqlite3_prepare_v2(db, "PRAGMA table_info(alerts)", -1, &st, nullptr) == SQLITE_OK) {
                while (sqlite3_step(st) == SQLITE_ROW) {
                    const char* col = (const char*)sqlite3_column_text(st, 1);
                    if (col && std::string(col) == "url") hasUrl = true;
                }
                sqlite3_finalize(st);
            }
            if (!hasUrl) sqlite3_exec(db, "ALTER TABLE alerts ADD COLUMN url TEXT", nullptr, nullptr, nullptr);
        }
        // 旧库兼容：alerts 表缺 severity（五级）列则补（ALTER）
        {
            bool hasSev = false;
            sqlite3_stmt* st = nullptr;
            if (sqlite3_prepare_v2(db, "PRAGMA table_info(alerts)", -1, &st, nullptr) == SQLITE_OK) {
                while (sqlite3_step(st) == SQLITE_ROW) {
                    const char* col = (const char*)sqlite3_column_text(st, 1);
                    if (col && std::string(col) == "severity") hasSev = true;
                }
                sqlite3_finalize(st);
            }
            if (!hasSev) sqlite3_exec(db, "ALTER TABLE alerts ADD COLUMN severity INTEGER DEFAULT 3", nullptr, nullptr, nullptr);
        }
        // 旧库兼容：bookmarks 表缺 parent_id/is_folder 列则补（ALTER）
        {
            auto hasCol = [&](const char* col) {
                bool r = false;
                sqlite3_stmt* st = nullptr;
                if (sqlite3_prepare_v2(db, "PRAGMA table_info(bookmarks)", -1, &st, nullptr) == SQLITE_OK) {
                    while (sqlite3_step(st) == SQLITE_ROW) {
                        const char* c = (const char*)sqlite3_column_text(st, 1);
                        if (c && std::string(c) == col) r = true;
                    }
                    sqlite3_finalize(st);
                }
                return r;
            };
            if (!hasCol("parent_id")) sqlite3_exec(db, "ALTER TABLE bookmarks ADD COLUMN parent_id INTEGER DEFAULT 0", nullptr, nullptr, nullptr);
            if (!hasCol("is_folder")) sqlite3_exec(db, "ALTER TABLE bookmarks ADD COLUMN is_folder INTEGER DEFAULT 0", nullptr, nullptr, nullptr);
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
        }
        // 2026-11 清场：自动浏览/录制回放下线 → 删除遗留表（数据已无 UI 入口，避免僵尸 schema）
        sqlite3_exec(db, "DROP TABLE IF EXISTS browse_plans", nullptr, nullptr, nullptr);
        sqlite3_exec(db, "DROP TABLE IF EXISTS action_plans", nullptr, nullptr, nullptr);
        // 旧库兼容：keywords 升级（去掉 word UNIQUE 单列约束 → 支持同词分平台多规则；补 platform/sev/enabled 列）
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
        // 首次建库：迁移现有平台为收藏种子
        int cnt = 0;
        {
            sqlite3_stmt* st = nullptr;
            if (sqlite3_prepare_v2(db, "SELECT COUNT(*) FROM bookmarks", -1, &st, nullptr) == SQLITE_OK) {
                if (sqlite3_step(st) == SQLITE_ROW) cnt = sqlite3_column_int(st, 0);
                sqlite3_finalize(st);
            }
        }
        if (cnt == 0) {
            const char* seed =
                "INSERT INTO bookmarks(name,url,platform,sort) VALUES"
                "('抖音','https://www.douyin.com','douyin',0),"
                "('小红书','https://www.xiaohongshu.com','xiaohongshu',1),"
                "('B站','https://www.bilibili.com','bilibili',2),"
                "('微博','https://weibo.com','weibo',3),"
                "('快手','https://www.kuaishou.com','kuaishou',4),"
                "('知乎','https://www.zhihu.com','zhihu',5),"
                "('头条','https://www.toutiao.com','toutiao',6),"
                "('百度热搜','https://top.baidu.com/board','baidu',7),"
                "('贴吧','https://tieba.baidu.com','tieba',8),"
                "('网易','https://www.163.com','netease',9);";
            sqlite3_exec(db, seed, nullptr, nullptr, nullptr);
        }
        return true;
    }

    int exec(const char* sql, std::function<void(sqlite3_stmt*)> bind = nullptr) {
        sqlite3_stmt* st = nullptr;
        if (sqlite3_prepare_v2(db, sql, -1, &st, nullptr) != SQLITE_OK) return -1;
        if (bind) bind(st);
        int rc = sqlite3_step(st);
        sqlite3_finalize(st);
        return rc;
    }
};

// ================= AppCore =================
// 安全读取 TEXT/列文本：sqlite3_column_text 对 NULL 返回 nullptr，
// 直接用 nullptr 构造 std::string 是未定义行为（实测会导致启动崩溃 0xC000041D）
static inline std::string ColStr(sqlite3_stmt* st, int i) {
    if (!st) return std::string();
    const unsigned char* t = sqlite3_column_text(st, i);
    return t ? std::string((const char*)t) : std::string();
}

AppCore& AppCore::inst() {
    static AppCore core;
    return core;
}

bool AppCore::init(const std::string& dbPath) {
    m = new Impl();
    return m->init(dbPath);
}

void AppCore::close() { delete m; m = nullptr; }

// ---- 存储 ----
static std::string nowStr() {
    SYSTEMTIME st;
    GetLocalTime(&st);
    char buf[32];
    _snprintf_s(buf, sizeof(buf), _TRUNCATE, "%04d-%02d-%02d %02d:%02d",
                st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute);
    return buf;
}

// 最近一次入库拒收原因（appendContent/addPost 的每个 false 出口都要设置）
static std::string g_lastIngestReason;

static std::string hashOf(const std::string& platform, const std::string& title, const std::string& url) {
    unsigned h = 2166136261u;
    std::string s = platform + "|" + title + "|" + url;
    for (char c : s) { h ^= (unsigned char)c; h *= 16777619u; }
    char buf[16];
    _snprintf_s(buf, sizeof(buf), _TRUNCATE, "%08x", h);
    return buf;
}

bool AppCore::addPost(const std::string& platform, const std::string& title, const std::string& author,
                      const std::string& url, const std::string& content, const std::string& timeStr) {
    if (!m || title.empty()) {
        g_lastIngestReason = "empty-title";
        MobileDebug("ingest-skip: empty-title");
        return false;
    }
    std::string sent = analyzeSentiment(title + " " + content);
    std::string cat = classify(title + " " + content);
    std::string tm = timeStr.empty() ? nowStr() : timeStr;
    if (!storePosts) {
        // 仅内存实时流（不入库）：同标题且同链接判重（正文段落 url 空时退化为标题判重）
        bool dup = false;
        for (auto& ex : streamBuf)
            if (ex.title == title && ex.url == url) { dup = true; break; }
        if (dup) { g_lastIngestReason = "mem-dupe"; return false; }
        Post p{0, platform, title, author, url, content, sent, cat, tm};
        streamBuf.insert(streamBuf.begin(), p);
        if ((int)streamBuf.size() > streamMax) streamBuf.pop_back();
        return true;
    }
    // DB 分支：先按 标题+链接 判重（与用户排重语义一致）
    {
        sqlite3_stmt* q = nullptr;
        const char* sql = url.empty()
            ? "SELECT 1 FROM posts WHERE title=?1 AND (url IS NULL OR url='') LIMIT 1"
            : "SELECT 1 FROM posts WHERE title=?1 AND url=?2 LIMIT 1";
        if (sqlite3_prepare_v2(m->db, sql, -1, &q, nullptr) == SQLITE_OK) {
            sqlite3_bind_text(q, 1, title.c_str(), -1, nullptr);
            if (!url.empty()) sqlite3_bind_text(q, 2, url.c_str(), -1, nullptr);
            if (sqlite3_step(q) == SQLITE_ROW) {
                sqlite3_finalize(q);
                g_lastIngestReason = "db-dupe";
                MobileDebug(("ingest-skip: db-dupe plat=" + platform + " t=" + title.substr(0, 40)).c_str());
                return false;
            }
            sqlite3_finalize(q);
        }
    }
    std::string h = hashOf(platform, title, url);
    sqlite3_stmt* st = nullptr;
    bool inserted = false;
    const char* sql = "INSERT OR IGNORE INTO posts(platform,title,author,url,content,sentiment,category,time,hash) VALUES(?,?,?,?,?,?,?,?,?)";
    if (sqlite3_prepare_v2(m->db, sql, -1, &st, nullptr) == SQLITE_OK) {
        sqlite3_bind_text(st, 1, platform.c_str(), -1, nullptr);
        sqlite3_bind_text(st, 2, title.c_str(), -1, nullptr);
        sqlite3_bind_text(st, 3, author.c_str(), -1, nullptr);
        sqlite3_bind_text(st, 4, url.c_str(), -1, nullptr);
        sqlite3_bind_text(st, 5, content.c_str(), -1, nullptr);
        sqlite3_bind_text(st, 6, sent.c_str(), -1, nullptr);
        sqlite3_bind_text(st, 7, cat.c_str(), -1, nullptr);
        sqlite3_bind_text(st, 8, tm.c_str(), -1, nullptr);
        sqlite3_bind_text(st, 9, h.c_str(), -1, nullptr);
        if (sqlite3_step(st) == SQLITE_DONE) {
            inserted = sqlite3_changes(m->db) > 0;
            if (inserted) {
                // 推送实时流
                Post p{0, platform, title, author, url, content, sent, cat, tm};
                streamBuf.insert(streamBuf.begin(), p);
                if ((int)streamBuf.size() > streamMax) streamBuf.pop_back();
            }
        }
        sqlite3_finalize(st);
    }
    if (!inserted)   // INSERT OR IGNORE 未生效（hash 唯一键已存在）→ 也必须留痕
        g_lastIngestReason = "hash-ignored";
        MobileDebug(("ingest-skip: hash-ignored plat=" + platform + " t=" + title.substr(0, 40)).c_str());
    return inserted;
}

std::vector<Post> AppCore::search(const std::string& kw, const std::string& platform, const std::string& sent, int limit) {
    std::vector<Post> out;
    if (!m) return out;
    std::string sql = "SELECT platform,title,author,url,content,sentiment,category,time FROM posts WHERE 1=1";
    if (!kw.empty()) sql += " AND (title LIKE '%'||?1||'%' OR content LIKE '%'||?1||'%' OR author LIKE '%'||?1||'%')";
    if (!platform.empty()) sql += " AND platform='" + platform + "'";
    if (!sent.empty()) sql += " AND sentiment='" + sent + "'";
    sql += " ORDER BY id DESC LIMIT " + std::to_string(limit);
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, sql.c_str(), -1, &st, nullptr) != SQLITE_OK) return out;
    if (!kw.empty()) sqlite3_bind_text(st, 1, kw.c_str(), -1, nullptr);
    while (sqlite3_step(st) == SQLITE_ROW) {
        auto c = [&](int i) { const unsigned char* t = sqlite3_column_text(st, i); return t ? (const char*)t : ""; };
        out.push_back({0, c(0), c(1), c(2), c(3), c(4), c(5), c(6), c(7)});
    }
    sqlite3_finalize(st);
    return out;
}

// 启动时载入最近入库信息到实时流缓冲：页面内容已入库时（去重后不算"新增"），
// 若不载入则 streamBuf 为空 → 右栏「实时信息」与面板信息流长期空白（实测重启后必现）
void AppCore::loadRecentStream(int limit) {
    if (!m) return;
    if (!streamBuf.empty()) return;            // 已有数据不覆盖（避免打断正在累积的流）
    if (limit <= 0) limit = 200;
    streamBuf = search("", "", "", limit);     // 已按 id DESC 排序，与实时流"最新在前"一致
}

// ---- 工作台「实时信息」页数据层 ----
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

int AppCore::countAll() {
    if (!m) return 0;
    sqlite3_stmt* st = nullptr;
    int n = 0;
    if (sqlite3_prepare_v2(m->db, "SELECT COUNT(*) FROM posts", -1, &st, nullptr) == SQLITE_OK) {
        if (sqlite3_step(st) == SQLITE_ROW) n = sqlite3_column_int(st, 0);
        sqlite3_finalize(st);
    }
    return n;
}

int AppCore::countToday() {
    if (!m) return 0;
    std::string today = nowStr().substr(0, 10);
    sqlite3_stmt* st = nullptr;
    int n = 0;
    std::string sql = "SELECT COUNT(*) FROM posts WHERE time LIKE '" + today + "%'";
    if (sqlite3_prepare_v2(m->db, sql.c_str(), -1, &st, nullptr) == SQLITE_OK) {
        if (sqlite3_step(st) == SQLITE_ROW) n = sqlite3_column_int(st, 0);
        sqlite3_finalize(st);
    }
    return n;
}

// ==================== 平台识别（域名 → 平台 id / 中文名） ====================
// 一张表管到底：新增站点只在这里加一行；匹配按「最长域名后缀」，未知站点一律 generic。
struct PlatformDef {
    const char* domain;   // 域名后缀（不含前导点）
    const char* id;       // 平台 id（落库/传参用）
    const wchar_t* zh;    // 中文名（列表显示用）
};
static const PlatformDef kPlatformDefs[] = {
    // ---- 短视频 / 社交 ----
    { "douyin.com",       "douyin",      L"抖音" },
    { "iesdouyin.com",    "douyin",      L"抖音" },
    { "ixigua.com",       "xigua",       L"西瓜视频" },
    { "tiktok.com",       "tiktok",      L"TikTok" },
    { "kuaishou.com",     "kuaishou",    L"快手" },
    { "gifshow.com",      "kuaishou",    L"快手" },
    { "xiaohongshu.com",  "xiaohongshu", L"小红书" },
    { "xhslink.com",      "xiaohongshu", L"小红书" },
    { "bilibili.com",     "bilibili",    L"B站" },
    { "b23.tv",           "bilibili",    L"B站" },
    { "weibo.com",        "weibo",       L"微博" },
    { "weibo.cn",         "weibo",       L"微博" },
    { "zhihu.com",        "zhihu",       L"知乎" },
    { "douban.com",       "douban",      L"豆瓣" },
    { "tieba.baidu.com",  "tieba",       L"贴吧" },
    { "mp.weixin.qq.com", "weixin",      L"微信公众号" },
    { "jianshu.com",      "jianshu",     L"简书" },
    { "maimai.cn",        "maimai",      L"脉脉" },
    { "zhipin.com",       "boss",        L"BOSS直聘" },
    { "t.me",             "telegram",    L"Telegram" },
    { "telegram.org",     "telegram",    L"Telegram" },
    { "twitter.com",      "x",           L"X（推特）" },
    { "x.com",            "x",           L"X（推特）" },
    { "facebook.com",     "facebook",    L"Facebook" },
    { "instagram.com",    "instagram",   L"Instagram" },
    { "reddit.com",       "reddit",      L"Reddit" },
    { "youtube.com",      "youtube",     L"YouTube" },
    { "youtu.be",         "youtube",     L"YouTube" },
    // ---- 新闻 / 资讯 ----
    { "toutiao.com",      "toutiao",     L"头条" },
    { "baidu.com",        "baidu",       L"百度" },
    { "news.cn",          "xinhua",      L"新华网" },
    { "xinhuanet.com",    "xinhua",      L"新华网" },
    { "people.com.cn",    "people",      L"人民网" },
    { "cctv.com",         "cctv",        L"央视网" },
    { "cctv.cn",          "cctv",        L"央视网" },
    { "chinanews.com",    "chinanews",   L"中国新闻网" },
    { "cnr.cn",           "cnr",         L"央广网" },
    { "gmw.cn",           "gmw",         L"光明网" },
    { "cyol.com",         "cyol",        L"中青网" },
    { "ifeng.com",        "ifeng",       L"凤凰网" },
    { "thepaper.cn",      "thepaper",    L"澎湃新闻" },
    { "jiemian.com",      "jiemian",     L"界面新闻" },
    { "caixin.com",       "caixin",      L"财新网" },
    { "huanqiu.com",      "huanqiu",     L"环球网" },
    { "guancha.cn",       "guancha",     L"观察者网" },
    { "81.cn",            "mil81",       L"中国军网" },
    { "mil.cn",           "mil81",       L"中国军网" },
    { "163.com",          "netease",     L"网易" },
    { "sina.com.cn",      "sina",        L"新浪" },
    { "sina.cn",          "sina",        L"新浪" },
    { "sohu.com",         "sohu",        L"搜狐" },
    { "qq.com",           "qq",          L"腾讯网" },
    { "36kr.com",         "kr36",        L"36氪" },
    { "huxiu.com",        "huxiu",       L"虎嗅" },
    { "tmtpost.com",      "tmtpost",     L"钛媒体" },
    // ---- 财经 / 汽车 / 数码 / 社区 ----
    { "eastmoney.com",    "eastmoney",   L"东方财富" },
    { "xueqiu.com",       "xueqiu",      L"雪球" },
    { "dongchedi.com",    "dongchedi",   L"懂车帝" },
    { "autohome.com.cn",  "autohome",    L"汽车之家" },
    { "hupu.com",         "hupu",        L"虎扑" },
    { "smzdm.com",        "smzdm",       L"什么值得买" },
    { "douyu.com",        "douyu",       L"斗鱼" },
    { "huya.com",         "huya",        L"虎牙" },
    { "taobao.com",       "taobao",      L"淘宝" },
    { "tmall.com",        "tmall",       L"天猫" },
    { "jd.com",           "jd",          L"京东" },
    { "pinduoduo.com",    "pdd",         L"拼多多" },
    { "goofish.com",      "xianyu",      L"闲鱼" },
    { "dewu.com",         "dewu",        L"得物" },
    { "csdn.net",         "csdn",        L"CSDN" },
    { "cnblogs.com",      "cnblogs",     L"博客园" },
    { "juejin.cn",        "juejin",      L"掘金" },
    { "github.com",       "github",      L"GitHub" },
};

// 平台 id → 中文名（未登记的自定义站点原样显示域名）


// URL → 平台 id：按「最长域名后缀」匹配；未知站点一律 generic
// 平台 id → 中文名（表驱动：新增站点只改上面的表；未知/空一律「通用」）
std::wstring PlatZh(const std::string& p) {
    if (p.empty() || p == "generic") return L"通用";
    for (auto& d : kPlatformDefs) {
        if (p == d.id) return d.zh;
    }
    return u8to16(p);   // 未登记的自定义站点：原样显示域名
}

std::string PlatformFromUrl(const std::string& url) {
    std::string host = url;
    size_t q = host.find("://");
    if (q != std::string::npos) host = host.substr(q + 3);
    q = host.find_first_of("/?#");
    if (q != std::string::npos) host = host.substr(0, q);
    q = host.find('@');                        // 去掉 user:pass@
    if (q != std::string::npos) host = host.substr(q + 1);
    q = host.find(':');                        // 去掉端口
    if (q != std::string::npos) host = host.substr(0, q);
    for (auto& c : host) c = (char)tolower((unsigned char)c);
    if (host.rfind("www.", 0) == 0) host = host.substr(4);   // 归一化，便于后缀比对
    if (host.empty()) return "generic";

    const char* bestId = nullptr;
    size_t bestLen = 0;
    for (auto& d : kPlatformDefs) {
        std::string dom = d.domain;
        bool hit = (host == dom) ||
                   (host.size() > dom.size() &&
                    host.compare(host.size() - dom.size() - 1, dom.size() + 1, "." + dom) == 0);
        if (hit && dom.size() > bestLen) { bestLen = dom.size(); bestId = d.id; }
    }
    return bestId ? std::string(bestId) : "generic";
}

// 收藏导入用：URL → 平台 id（未知返回空串，保持"无归属"语义）
std::string PlatGuess(const std::string& url) {
    std::string p = PlatformFromUrl(url);
    return (p == "generic") ? std::string() : p;
}

// 历史数据规范化：platform 为空 / 存的是裸域名 → 按 url 重算（custom* 保留）
int AppCore::normalizePlatforms() { return m ? NormalizePlatformsDb(m->db) : 0; }
static int NormalizePlatformsDb(sqlite3* db) {
    if (!db) return 0;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(db, "SELECT id,COALESCE(platform,''),COALESCE(url,'') FROM posts",
                           -1, &st, nullptr) != SQLITE_OK)
        return 0;
    std::vector<std::pair<long long, std::string>> fix;
    while (sqlite3_step(st) == SQLITE_ROW) {
        long long id = sqlite3_column_int64(st, 0);
        const unsigned char* pt = sqlite3_column_text(st, 1);
        const unsigned char* ut = sqlite3_column_text(st, 2);
        std::string plat = pt ? (const char*)pt : "";
        std::string url  = ut ? (const char*)ut : "";
        if (plat.rfind("custom", 0) == 0) continue;          // 自定义站点保留
        // 无 url 的历史记录：平台值是裸域名时也收敛为「通用」
        if (url.empty()) {
            if (plat.find('.') != std::string::npos || plat.find(':') != std::string::npos)
                fix.emplace_back(id, std::string("generic"));
            continue;
        }
        std::string want = PlatformFromUrl(url);
        if (want == "generic") {
            // 平台值本身就是裸域名（历史逻辑把 host 当地平台名）→ 统一收敛为「通用」；
            // 正式平台 id 一律不含 '.' 或 ':'，所以这个判据不会误伤。
            bool looksLikeHost = plat.find('.') != std::string::npos || plat.find(':') != std::string::npos;
            if (!plat.empty() && !looksLikeHost) continue;    // 已有正式平台名就留着
        }
        if (want != plat) fix.emplace_back(id, want);
    }
    sqlite3_finalize(st);
    if (fix.empty()) return 0;
    sqlite3_exec(db, "BEGIN", nullptr, nullptr, nullptr);
    sqlite3_stmt* up = nullptr;
    if (sqlite3_prepare_v2(db, "UPDATE posts SET platform=?1 WHERE id=?2", -1, &up, nullptr) == SQLITE_OK) {
        for (auto& kv : fix) {
            sqlite3_bind_text(up, 1, kv.second.c_str(), -1, SQLITE_TRANSIENT);
            sqlite3_bind_int64(up, 2, kv.first);
            sqlite3_step(up);
            sqlite3_reset(up);
        }
        sqlite3_finalize(up);
    }
    sqlite3_exec(db, "COMMIT", nullptr, nullptr, nullptr);
    return (int)fix.size();
}

std::vector<std::pair<std::string, int>> AppCore::platformDist() {
    std::vector<std::pair<std::string, int>> out;
    if (!m) return out;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT platform, COUNT(*) FROM posts GROUP BY platform ORDER BY 2 DESC", -1, &st, nullptr) == SQLITE_OK) {
        while (sqlite3_step(st) == SQLITE_ROW) {
            out.emplace_back((const char*)sqlite3_column_text(st, 0), sqlite3_column_int(st, 1));
        }
        sqlite3_finalize(st);
    }
    return out;
}

int AppCore::countSentiment(const std::string& s) {
    if (!m) return 0;
    sqlite3_stmt* st = nullptr;
    int n = 0;
    std::string sql = "SELECT COUNT(*) FROM posts WHERE sentiment='" + s + "'";
    if (sqlite3_prepare_v2(m->db, sql.c_str(), -1, &st, nullptr) == SQLITE_OK) {
        if (sqlite3_step(st) == SQLITE_ROW) n = sqlite3_column_int(st, 0);
        sqlite3_finalize(st);
    }
    return n;
}

// ---- 账号 ----
std::vector<Account> AppCore::listAccounts() {
    std::vector<Account> out;
    if (!m) return out;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT id,platform,phone,nickname,status,cookie_exp,cookie_days FROM accounts ORDER BY id",
                           -1, &st, nullptr) == SQLITE_OK) {
        while (sqlite3_step(st) == SQLITE_ROW) {
            auto c = [&](int i) { const unsigned char* t = sqlite3_column_text(st, i); return t ? (const char*)t : ""; };
            Account a{sqlite3_column_int(st, 0), c(1), c(2), c(3), c(4), c(5), sqlite3_column_int(st, 6)};
            out.push_back(a);
        }
        sqlite3_finalize(st);
    }
    return out;
}

std::string AppCore::lastIngestReason() { return g_lastIngestReason; }

// ==================== 采集成功率（可度量口径）====================
// 成功率的真实分母 = 平台接口/页面给出的条数（seen），不是抽样。
void AppCore::bumpIngest(const std::string& platform, const std::string& source, const char* kind) {
    if (!m || !kind) return;
    std::string k = kind;
    std::string col = (k == "seen") ? "seen" : (k == "stored") ? "stored"
                    : (k == "dupe") ? "dupe" : "rejected";
    std::string plat = platform.empty() ? "generic" : platform;
    std::string src  = source.empty() ? "unknown" : source;
    time_t t = time(nullptr);
    tm lt{};
    localtime_s(&lt, &t);
    char day[16] = {};
    strftime(day, sizeof(day), "%Y-%m-%d", &lt);
    sqlite3_stmt* st = nullptr;
    const char* ins = "INSERT OR IGNORE INTO ingest_stats(day,platform,source,seen,stored,rejected)"
                      " VALUES(?1,?2,?3,0,0,0)";
    if (sqlite3_prepare_v2(m->db, ins, -1, &st, nullptr) != SQLITE_OK) return;
    sqlite3_bind_text(st, 1, day, -1, nullptr);
    sqlite3_bind_text(st, 2, plat.c_str(), -1, nullptr);
    sqlite3_bind_text(st, 3, src.c_str(), -1, nullptr);
    sqlite3_step(st);
    sqlite3_finalize(st);
    std::string upd = "UPDATE ingest_stats SET " + col + "=" + col + "+1"
                      " WHERE day=?1 AND platform=?2 AND source=?3";
    if (sqlite3_prepare_v2(m->db, upd.c_str(), -1, &st, nullptr) != SQLITE_OK) return;
    sqlite3_bind_text(st, 1, day, -1, nullptr);
    sqlite3_bind_text(st, 2, plat.c_str(), -1, nullptr);
    sqlite3_bind_text(st, 3, src.c_str(), -1, nullptr);
    sqlite3_step(st);
    sqlite3_finalize(st);
}

std::vector<IngestRate> AppCore::listIngestRates(bool todayOnly) {
    std::vector<IngestRate> out;
    if (!m) return out;
    time_t t = time(nullptr);
    tm lt{};
    localtime_s(&lt, &t);
    char day[16] = {};
    strftime(day, sizeof(day), "%Y-%m-%d", &lt);
    const char* sql = todayOnly
        ? "SELECT platform,source,SUM(seen),SUM(stored),SUM(rejected),SUM(dupe) FROM ingest_stats"
          " WHERE day=?1 GROUP BY platform,source ORDER BY 3 DESC"
        : "SELECT platform,source,SUM(seen),SUM(stored),SUM(rejected),SUM(dupe) FROM ingest_stats"
          " GROUP BY platform,source ORDER BY 3 DESC";
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, sql, -1, &st, nullptr) != SQLITE_OK) return out;
    if (todayOnly) sqlite3_bind_text(st, 1, day, -1, nullptr);
    while (sqlite3_step(st) == SQLITE_ROW) {
        IngestRate r;
        r.platform = ColStr(st, 0);
        r.source   = ColStr(st, 1);
        r.seen     = sqlite3_column_int(st, 2);
        r.stored   = sqlite3_column_int(st, 3);
        r.rejected = sqlite3_column_int(st, 4);
        r.dupe     = sqlite3_column_int(st, 5);
        out.push_back(r);
    }
    sqlite3_finalize(st);
    return out;
}

bool AppCore::addAccount(const std::string& platform, const std::string& phone, const std::string& nickname, const std::string& cookie) {
    if (!m) return false;
    // 查重：同平台已存在账号（无论手动/自动）→ 不再重复添加
    {
        sqlite3_stmt* q = nullptr;
        if (sqlite3_prepare_v2(m->db, "SELECT 1 FROM accounts WHERE platform=?1 LIMIT 1", -1, &q, nullptr) == SQLITE_OK) {
            sqlite3_bind_text(q, 1, platform.c_str(), -1, nullptr);
            if (sqlite3_step(q) == SQLITE_ROW) { sqlite3_finalize(q); return false; }
            sqlite3_finalize(q);
        }
    }
    sqlite3_stmt* st = nullptr;
    const char* sql = "INSERT INTO accounts(platform,phone,nickname,cookie) VALUES(?,?,?,?)";
    if (sqlite3_prepare_v2(m->db, sql, -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_text(st, 1, platform.c_str(), -1, nullptr);
    sqlite3_bind_text(st, 2, phone.c_str(), -1, nullptr);
    sqlite3_bind_text(st, 3, nickname.c_str(), -1, nullptr);
    std::string sealedCookie = DpapiSeal(cookie);       // 凭据加密落库（DPAPI）
    sqlite3_bind_text(st, 4, sealedCookie.c_str(), -1, nullptr);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

bool AppCore::delAccount(int id) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "DELETE FROM accounts WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

bool AppCore::setAccountCookieInfo(const std::string& platform, const std::string& exp, int days) {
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

bool AppCore::setAccountStatusByPlatform(const std::string& platform, const std::string& status) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "UPDATE accounts SET status=?1, checked_at=datetime('now','localtime') WHERE platform=?2",
                           -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_text(st, 1, status.c_str(), -1, nullptr);
    sqlite3_bind_text(st, 2, platform.c_str(), -1, nullptr);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

std::string AppCore::syncChromeCookies() {
    // 复制本机 Chrome 登录态（Local State + Cookies + Login Data）到应用目录 chrome_profile/
    wchar_t exe[MAX_PATH] = {};
    GetModuleFileNameW(nullptr, exe, MAX_PATH);
    std::wstring dir(exe);
    size_t sl = dir.find_last_of(L"\\/");
    dir = (sl != std::wstring::npos) ? dir.substr(0, sl + 1) : L"";
    std::wstring src = L"";
    wchar_t la[MAX_PATH] = {};
    if (SHGetFolderPathW(nullptr, CSIDL_LOCAL_APPDATA, nullptr, 0, la) == S_OK) {
        src = std::wstring(la) + L"\\Google\\Chrome\\User Data";
    }
    std::wstring srcDef = src + L"\\Default";
    if (GetFileAttributesW((srcDef + L"\\Network\\Cookies").c_str()) == INVALID_FILE_ATTRIBUTES &&
        GetFileAttributesW((src + L"\\Local State").c_str()) == INVALID_FILE_ATTRIBUTES) {
        return "未找到 Chrome 配置（LocalAppData\\Google\\Chrome\\User Data），请确认已安装 Chrome 并至少登录过一次";
    }
    std::wstring dst = dir + L"chrome_profile";
    CreateDirectoryW(dst.c_str(), nullptr);
    CreateDirectoryW((dst + L"\\Default").c_str(), nullptr);
    CreateDirectoryW((dst + L"\\Default\\Network").c_str(), nullptr);
    auto copyIf = [](const std::wstring& s, const std::wstring& d) {
        if (GetFileAttributesW(s.c_str()) == INVALID_FILE_ATTRIBUTES) return -1;   // 源不存在
        return CopyFileW(s.c_str(), d.c_str(), FALSE) ? 1 : 0;                     // 0=被占用/失败（Chrome 未关）
    };
    int ok = 0, miss = 0, fail = 0;
    auto one = [&](const std::wstring& s, const std::wstring& d) {
        int r = copyIf(s, d);
        if (r == 1) ok++;
        else if (r == -1) miss++;
        else fail++;
    };
    one(src + L"\\Local State", dst + L"\\Local State");
    one(srcDef + L"\\Network\\Cookies", dst + L"\\Default\\Network\\Cookies");
    one(srcDef + L"\\Login Data", dst + L"\\Default\\Login Data");
    std::string msg = "Chrome 登录态同步完成：已复制 " + std::to_string(ok) + " 个文件";
    if (fail) msg += "，" + std::to_string(fail) + " 个被占用（请关闭 Chrome 后重试）";
    if (miss) msg += "，" + std::to_string(miss) + " 个不存在";
    msg += " → chrome_profile\\。说明：受浏览器安全限制，Chrome 的登录态无法直接在本应用生效，各平台请在本浏览器内登录一次（会自动检测记录到账号中心）";
    return msg;
}

// ---- 任务 ----
std::vector<Task> AppCore::listTasks() {
    std::vector<Task> out;
    if (!m) return out;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT id,name,platform,mode,keyword,interval_s,enabled,count FROM tasks ORDER BY id", -1, &st, nullptr) == SQLITE_OK) {
        while (sqlite3_step(st) == SQLITE_ROW) {
            auto c = [&](int i) { const unsigned char* t = sqlite3_column_text(st, i); return t ? (const char*)t : ""; };
            out.push_back({sqlite3_column_int(st, 0), c(1), c(2), c(3), c(4), sqlite3_column_int(st, 5), sqlite3_column_int(st, 6) == 1, sqlite3_column_int(st, 7)});
        }
        sqlite3_finalize(st);
    }
    return out;
}

int AppCore::createTask(const std::string& name, const std::string& platform, const std::string& mode,
                        const std::string& keyword, int interval) {
    if (!m) return 0;
    sqlite3_stmt* st = nullptr;
    const char* sql = "INSERT INTO tasks(name,platform,mode,keyword,interval_s) VALUES(?,?,?,?,?)";
    if (sqlite3_prepare_v2(m->db, sql, -1, &st, nullptr) != SQLITE_OK) return 0;
    sqlite3_bind_text(st, 1, name.c_str(), -1, nullptr);
    sqlite3_bind_text(st, 2, platform.c_str(), -1, nullptr);
    sqlite3_bind_text(st, 3, mode.c_str(), -1, nullptr);
    sqlite3_bind_text(st, 4, keyword.c_str(), -1, nullptr);
    sqlite3_bind_int(st, 5, interval);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok ? (int)sqlite3_last_insert_rowid(m->db) : 0;
}

bool AppCore::delTask(int id) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "DELETE FROM tasks WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

bool AppCore::toggleTask(int id) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "UPDATE tasks SET enabled = 1 - enabled WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

// ================= 收藏夹 =================
std::vector<Bookmark> AppCore::listBookmarks() {
    std::vector<Bookmark> out;
    if (!m) return out;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT id,name,url,platform,sort,parent_id,is_folder FROM bookmarks ORDER BY sort,id", -1, &st, nullptr) != SQLITE_OK) return out;
    while (sqlite3_step(st) == SQLITE_ROW) {
        Bookmark b;
        b.id = sqlite3_column_int(st, 0);
        b.name = ColStr(st, 1);
        b.url = ColStr(st, 2);
        b.platform = ColStr(st, 3);
        b.sort = sqlite3_column_int(st, 4);
        b.parentId = sqlite3_column_int(st, 5);
        b.isFolder = sqlite3_column_int(st, 6) != 0;
        out.push_back(b);
    }
    sqlite3_finalize(st);
    return out;
}

int AppCore::addBookmark(const std::string& name, const std::string& url, const std::string& platform, int parentId) {
    if (!m) return 0;
    // 幂等：同网址已收藏（非文件夹）→ 更新名称与所属文件夹，不再插入重复项（同 Chrome 行为）
    if (!url.empty()) {
        sqlite3_stmt* q = nullptr;
        if (sqlite3_prepare_v2(m->db, "SELECT id FROM bookmarks WHERE is_folder=0 AND url=? LIMIT 1",
                               -1, &q, nullptr) == SQLITE_OK) {
            sqlite3_bind_text(q, 1, url.c_str(), -1, SQLITE_TRANSIENT);
            int existId = (sqlite3_step(q) == SQLITE_ROW) ? sqlite3_column_int(q, 0) : 0;
            sqlite3_finalize(q);
            if (existId > 0) {
                sqlite3_stmt* u = nullptr;
                if (sqlite3_prepare_v2(m->db, "UPDATE bookmarks SET name=?, parent_id=? WHERE id=?",
                                       -1, &u, nullptr) == SQLITE_OK) {
                    sqlite3_bind_text(u, 1, name.c_str(), -1, SQLITE_TRANSIENT);
                    sqlite3_bind_int(u, 2, parentId);
                    sqlite3_bind_int(u, 3, existId);
                    sqlite3_step(u);
                    sqlite3_finalize(u);
                }
                return existId;   // 返回既有 id：调用方仍可刷新图标/收藏栏
            }
        }
    }
    // 同父级下排序 = 末尾
    int maxSort = 0;
    {
        sqlite3_stmt* q = nullptr;
        if (sqlite3_prepare_v2(m->db, "SELECT COALESCE(MAX(sort),-1)+1 FROM bookmarks WHERE parent_id=? AND is_folder=0", -1, &q, nullptr) == SQLITE_OK) {
            sqlite3_bind_int(q, 1, parentId);
            if (sqlite3_step(q) == SQLITE_ROW) maxSort = sqlite3_column_int(q, 0);
            sqlite3_finalize(q);
        }
    }
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "INSERT INTO bookmarks(name,url,platform,sort,parent_id,is_folder) VALUES(?,?,?,?,?,0)", -1, &st, nullptr) != SQLITE_OK) return 0;
    sqlite3_bind_text(st, 1, name.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 2, url.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 3, platform.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(st, 4, maxSort);
    sqlite3_bind_int(st, 5, parentId);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok ? (int)sqlite3_last_insert_rowid(m->db) : 0;
}

int AppCore::addFolder(const std::string& name, int parentId) {
    if (!m) return 0;
    // 新文件夹排最前（MIN(sort)-1），确保收藏栏立即可见
    int newSort = 0;
    {
        sqlite3_stmt* q = nullptr;
        if (sqlite3_prepare_v2(m->db, "SELECT COALESCE(MIN(sort),0)-1 FROM bookmarks WHERE parent_id=?", -1, &q, nullptr) == SQLITE_OK) {
            sqlite3_bind_int(q, 1, parentId);
            if (sqlite3_step(q) == SQLITE_ROW) newSort = sqlite3_column_int(q, 0);
            sqlite3_finalize(q);
        }
    }
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "INSERT INTO bookmarks(name,url,platform,sort,parent_id,is_folder) VALUES(?,?,?,?,?,1)", -1, &st, nullptr) != SQLITE_OK) return 0;
    sqlite3_bind_text(st, 1, name.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 2, "", -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 3, "", -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(st, 4, newSort);
    sqlite3_bind_int(st, 5, parentId);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok ? (int)sqlite3_last_insert_rowid(m->db) : 0;
}

bool AppCore::renameBookmark(int id, const std::string& name) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "UPDATE bookmarks SET name=? WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_text(st, 1, name.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(st, 2, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

bool AppCore::moveBookmark(int id, int newSort, int newParentId) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (newParentId >= 0) {
        if (sqlite3_prepare_v2(m->db, "UPDATE bookmarks SET sort=?, parent_id=? WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
        sqlite3_bind_int(st, 1, newSort);
        sqlite3_bind_int(st, 2, newParentId);
        sqlite3_bind_int(st, 3, id);
    } else {
        if (sqlite3_prepare_v2(m->db, "UPDATE bookmarks SET sort=? WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
        sqlite3_bind_int(st, 1, newSort);
        sqlite3_bind_int(st, 2, id);
    }
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

bool AppCore::updateBookmark(int id, const std::string& name, const std::string& url, const std::string& platform) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "UPDATE bookmarks SET name=?,url=?,platform=? WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_text(st, 1, name.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 2, url.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 3, platform.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(st, 4, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

bool AppCore::delBookmark(int id) {
    if (!m) return false;
    // 递归删除：若为文件夹则级联删子项
    std::function<void(int)> rec = [&](int pid) {
        std::vector<int> kids;
        sqlite3_stmt* q = nullptr;
        if (sqlite3_prepare_v2(m->db, "SELECT id FROM bookmarks WHERE parent_id=?", -1, &q, nullptr) == SQLITE_OK) {
            sqlite3_bind_int(q, 1, pid);
            while (sqlite3_step(q) == SQLITE_ROW) kids.push_back(sqlite3_column_int(q, 0));
            sqlite3_finalize(q);
        }
        for (int k : kids) rec(k);
        sqlite3_stmt* d = nullptr;
        if (sqlite3_prepare_v2(m->db, "DELETE FROM bookmarks WHERE id=?", -1, &d, nullptr) == SQLITE_OK) {
            sqlite3_bind_int(d, 1, pid);
            sqlite3_step(d);
            sqlite3_finalize(d);
        }
    };
    rec(id);
    return true;
}

int AppCore::copyBookmark(int id) {
    if (!m) return 0;
    std::vector<Bookmark> all = listBookmarks();
    for (auto& b : all) {
        if (b.id == id) {
            return addBookmark(b.name + " 副本", b.url, b.platform);
        }
    }
    return 0;
}

// ================= 预警信息 =================
static std::string nowTimeStr() {
    char buf[32] = {};
    time_t t = time(nullptr);
    tm lt;
    localtime_s(&lt, &t);
    strftime(buf, sizeof(buf), "%Y-%m-%d %H:%M", &lt);
    return buf;
}

// ---------------- 大模型渠道 ----------------
std::vector<AppCore::LlmChannel> AppCore::listLlmChannels() {
    std::vector<LlmChannel> out;
    if (!m) return out;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db,
            "SELECT id,name,base,key_enc,model,COALESCE(models,''),is_default FROM llm_channels "
            "ORDER BY is_default DESC, sort ASC, id ASC", -1, &st, nullptr) != SQLITE_OK) return out;
    while (sqlite3_step(st) == SQLITE_ROW) {
        LlmChannel c;
        c.id = sqlite3_column_int(st, 0);
        c.name = ColStr(st, 1);
        c.base = ColStr(st, 2);
        c.key = DpapiOpen(ColStr(st, 3));      // 解密失败返回空串
        c.model = ColStr(st, 4);
        c.models = ColStr(st, 5);
        c.isDefault = sqlite3_column_int(st, 6) != 0;
        out.push_back(c);
    }
    sqlite3_finalize(st);
    return out;
}

int AppCore::saveLlmChannel(int id, const std::string& name, const std::string& base,
                            const std::string& key, const std::string& model,
                            const std::string& models) {
    if (!m || base.empty()) return 0;
    sqlite3_stmt* st = nullptr;
    if (id > 0) {
        if (key.empty()) {
            if (sqlite3_prepare_v2(m->db,
                    "UPDATE llm_channels SET name=?,base=?,model=?,models=? WHERE id=?",
                    -1, &st, nullptr) != SQLITE_OK) return 0;
            sqlite3_bind_text(st, 1, name.c_str(), -1, SQLITE_TRANSIENT);
            sqlite3_bind_text(st, 2, base.c_str(), -1, SQLITE_TRANSIENT);
            sqlite3_bind_text(st, 3, model.c_str(), -1, SQLITE_TRANSIENT);
            sqlite3_bind_text(st, 4, models.c_str(), -1, SQLITE_TRANSIENT);
            sqlite3_bind_int(st, 5, id);
        } else {
            std::string enc = DpapiSeal(key);
            if (sqlite3_prepare_v2(m->db,
                    "UPDATE llm_channels SET name=?,base=?,key_enc=?,model=?,models=? WHERE id=?",
                    -1, &st, nullptr) != SQLITE_OK) return 0;
            sqlite3_bind_text(st, 1, name.c_str(), -1, SQLITE_TRANSIENT);
            sqlite3_bind_text(st, 2, base.c_str(), -1, SQLITE_TRANSIENT);
            sqlite3_bind_text(st, 3, enc.c_str(), -1, SQLITE_TRANSIENT);
            sqlite3_bind_text(st, 4, model.c_str(), -1, SQLITE_TRANSIENT);
            sqlite3_bind_text(st, 5, models.c_str(), -1, SQLITE_TRANSIENT);
            sqlite3_bind_int(st, 6, id);
        }
        bool ok = sqlite3_step(st) == SQLITE_DONE;
        sqlite3_finalize(st);
        return ok ? id : 0;
    }
    std::string enc = DpapiSeal(key);
    if (sqlite3_prepare_v2(m->db,
            "INSERT INTO llm_channels(name,base,key_enc,model,models,is_default,sort) "
            "VALUES(?,?,?,?,?,0,(SELECT COALESCE(MAX(sort),0)+1 FROM llm_channels))",
            -1, &st, nullptr) != SQLITE_OK) return 0;
    sqlite3_bind_text(st, 1, name.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 2, base.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 3, enc.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 4, model.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 5, models.c_str(), -1, SQLITE_TRANSIENT);
    int nid = 0;
    if (sqlite3_step(st) == SQLITE_DONE) nid = (int)sqlite3_last_insert_rowid(m->db);
    sqlite3_finalize(st);
    if (nid > 0) {
        // 第一个渠道自动成为默认
        sqlite3_stmt* c2 = nullptr;
        if (sqlite3_prepare_v2(m->db, "SELECT COUNT(*) FROM llm_channels WHERE is_default=1", -1, &c2, nullptr) == SQLITE_OK) {
            if (sqlite3_step(c2) == SQLITE_ROW && sqlite3_column_int(c2, 0) == 0) setDefaultLlmChannel(nid);
            sqlite3_finalize(c2);
        }
    }
    return nid;
}

bool AppCore::delLlmChannel(int id) {
    if (!m || id <= 0) return false;
    int wasDefault = 0;
    sqlite3_stmt* q = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT is_default FROM llm_channels WHERE id=?", -1, &q, nullptr) == SQLITE_OK) {
        sqlite3_bind_int(q, 1, id);
        if (sqlite3_step(q) == SQLITE_ROW) wasDefault = sqlite3_column_int(q, 0);
        sqlite3_finalize(q);
    }
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "DELETE FROM llm_channels WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    if (ok && wasDefault) {   // 删掉默认渠道后，把剩下的第一个设为默认
        auto rest = listLlmChannels();
        if (!rest.empty()) setDefaultLlmChannel(rest.front().id);
    }
    return ok;
}

bool AppCore::setDefaultLlmChannel(int id) {
    if (!m || id <= 0) return false;
    sqlite3_exec(m->db, "UPDATE llm_channels SET is_default=0", nullptr, nullptr, nullptr);
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "UPDATE llm_channels SET is_default=1 WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

AppCore::LlmChannel AppCore::defaultLlmChannel() {
    LlmChannel c;
    for (auto& x : listLlmChannels()) if (x.isDefault) { c = x; break; }
    return c;
}

std::vector<Alert> AppCore::listAlerts() {
    std::vector<Alert> out;
    if (!m) return out;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT id,platform,title,author,sentiment,note,time,url,severity,COALESCE(content,'') FROM alerts ORDER BY id DESC", -1, &st, nullptr) != SQLITE_OK) return out;
    while (sqlite3_step(st) == SQLITE_ROW) {
        Alert a;
        a.id = sqlite3_column_int(st, 0);
        a.platform = ColStr(st, 1);
        a.title = ColStr(st, 2);
        a.author = ColStr(st, 3);
        a.sentiment = ColStr(st, 4);
        a.note = ColStr(st, 5);
        a.time = ColStr(st, 6);
        const char* u = (const char*)sqlite3_column_text(st, 7);
        if (u) a.url = u;
        a.severity = sqlite3_column_int(st, 8);
        if (a.severity < 1 || a.severity > 5) a.severity = 3;
        out.push_back(a);
    }
    sqlite3_finalize(st);
    return out;
}

int AppCore::addAlert(const std::string& platform, const std::string& title, const std::string& author,
                      const std::string& sentiment, const std::string& note, const std::string& url, int severity) {
    if (!m) return 0;
    if (severity < 1 || severity > 5) severity = 3;
    // 排重：同标题且同链接（或同标题无链接）不再重复入库
    {
        sqlite3_stmt* q = nullptr;
        const char* sql = url.empty()
            ? "SELECT 1 FROM alerts WHERE title=?1 AND (url IS NULL OR url='') LIMIT 1"
            : "SELECT 1 FROM alerts WHERE title=?1 AND url=?2 LIMIT 1";
        if (sqlite3_prepare_v2(m->db, sql, -1, &q, nullptr) == SQLITE_OK) {
            sqlite3_bind_text(q, 1, title.c_str(), -1, SQLITE_TRANSIENT);
            if (!url.empty()) sqlite3_bind_text(q, 2, url.c_str(), -1, SQLITE_TRANSIENT);
            if (sqlite3_step(q) == SQLITE_ROW) { sqlite3_finalize(q); return 0; }  // 已存在
            sqlite3_finalize(q);
        }
    }
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "INSERT INTO alerts(platform,title,author,sentiment,note,time,url,severity) VALUES(?,?,?,?,?,?,?,?)", -1, &st, nullptr) != SQLITE_OK) return 0;
    sqlite3_bind_text(st, 1, platform.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 2, title.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 3, author.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 4, sentiment.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 5, note.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 6, nowTimeStr().c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 7, url.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(st, 8, severity);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok ? (int)sqlite3_last_insert_rowid(m->db) : 0;
}

bool AppCore::updateAlertJudge(int id, const std::string& sentiment, const std::string& note, int severity) {
    if (!m) return false;
    if (severity < 1 || severity > 5) severity = 3;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "UPDATE alerts SET sentiment=?,note=?,severity=? WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_text(st, 1, sentiment.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 2, note.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(st, 3, severity);
    sqlite3_bind_int(st, 4, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

bool AppCore::updateAlert(int id, const std::string& title, const std::string& note) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "UPDATE alerts SET title=?,note=? WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_text(st, 1, title.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 2, note.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(st, 3, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

bool AppCore::updateAlertUrl(int id, const std::string& url) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "UPDATE alerts SET url=? WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_text(st, 1, url.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(st, 2, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

bool AppCore::delAlert(int id) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "DELETE FROM alerts WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

void AppCore::clearAlerts() {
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

// ---- 浏览历史 ----
std::vector<HistoryItem> AppCore::listHistory(int limit) {
    std::vector<HistoryItem> out;
    if (!m) return out;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT id,url,title,platform,time FROM history ORDER BY id DESC LIMIT ?", -1, &st, nullptr) != SQLITE_OK) return out;
    sqlite3_bind_int(st, 1, limit);
    while (sqlite3_step(st) == SQLITE_ROW) {
        HistoryItem h;
        h.id = sqlite3_column_int(st, 0);
        h.url = ColStr(st, 1);
        h.title = ColStr(st, 2);
        h.platform = ColStr(st, 3);
        h.time = ColStr(st, 4);
        out.push_back(h);
    }
    sqlite3_finalize(st);
    return out;
}

int AppCore::addHistory(const std::string& url, const std::string& title, const std::string& platform) {
    if (!m) return 0;
    if (url.empty()) return 0;
    time_t t = time(nullptr);
    struct tm tmv;
    localtime_s(&tmv, &t);
    char buf[32];
    strftime(buf, sizeof(buf), "%Y-%m-%d %H:%M:%S", &tmv);
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "INSERT INTO history(url,title,platform,time) VALUES(?,?,?,?)", -1, &st, nullptr) != SQLITE_OK) return 0;
    sqlite3_bind_text(st, 1, url.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 2, title.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 3, platform.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(st, 4, buf, -1, SQLITE_TRANSIENT);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok ? (int)sqlite3_last_insert_rowid(m->db) : 0;
}

bool AppCore::delHistory(int id) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "DELETE FROM history WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

void AppCore::clearHistory() {
    if (!m) return;
    sqlite3_exec(m->db, "DELETE FROM history", nullptr, nullptr, nullptr);
}

std::vector<Kw> AppCore::listKeywords() {
    std::vector<Kw> out;
    if (!m) return out;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT id,word,type,COALESCE(platform,''),sev,enabled FROM keywords ORDER BY id", -1, &st, nullptr) == SQLITE_OK) {
        while (sqlite3_step(st) == SQLITE_ROW) {
            Kw k;
            k.id = sqlite3_column_int(st, 0);
            k.word = ColStr(st, 1);
            k.type = ColStr(st, 2);
            k.platform = ColStr(st, 3);
            k.sev = sqlite3_column_int(st, 4);
            k.enabled = sqlite3_column_int(st, 5) != 0;
            if (k.sev < 1 || k.sev > 5) k.sev = 3;
            out.push_back(k);
        }
        sqlite3_finalize(st);
    }
    return out;
}

bool AppCore::addKeyword(const std::string& word, const std::string& type,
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
}

bool AppCore::delKeyword(int id) {
    if (!m) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "DELETE FROM keywords WHERE id=?", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_int(st, 1, id);
    bool ok = sqlite3_step(st) == SQLITE_DONE;
    sqlite3_finalize(st);
    return ok;
}

// ---------------- 规则表达式（敏感词/过滤词通用） ----------------
static void KwTrim(std::string& s) {
    size_t a = s.find_first_not_of(" \t\r\n");
    if (a == std::string::npos) { s.clear(); return; }
    size_t b = s.find_last_not_of(" \t\r\n");
    s = s.substr(a, b - a + 1);
}
static void KwReplaceAll(std::string& s, const char* from, const char* to) {
    const size_t fl = strlen(from);
    size_t p = 0;
    while ((p = s.find(from, p)) != std::string::npos) { s.replace(p, fl, to); p += strlen(to); }
}
std::string KwRuleNormalize(const std::string& raw) {
    std::string s = raw;
    KwReplaceAll(s, "\xEF\xBC\x9B", ";");   // ；
    KwReplaceAll(s, "\xEF\xBD\x9C", "|");   // ｜
    KwReplaceAll(s, "\xEF\xBC\x81", "!");   // ！
    KwReplaceAll(s, "\xEF\xBC\x8C", "|");   // ，（中文逗号也当"或"）
    KwReplaceAll(s, "\xE3\x80\x81", "|");   // 、
    return s;
}
// 规则求值（优先级：或(|) 结合更紧，与(;) 更松）：
//   "A|B;C"  =  (A 或 B) 且 C          —— 与舆情从业者的直觉一致
//   "A;!X"   =  A 且 不含 X
//   组内 ! 取反；纯负项组 = 该词不得出现
bool KwRuleMatch(const std::string& rule, const std::string& text) {
    if (rule.empty() || text.empty()) return false;
    std::string r = KwRuleNormalize(rule);
    bool anyTerm = false;
    size_t ts = 0;
    while (ts <= r.size()) {
        size_t te = r.find(';', ts);
        std::string term = r.substr(ts, te == std::string::npos ? std::string::npos : te - ts);
        if (!term.empty()) {
            anyTerm = true;
            bool anyPos = false, posHit = false, negBad = false;
            size_t as = 0;
            while (as <= term.size()) {
                size_t ae = term.find('|', as);
                std::string alt = term.substr(as, ae == std::string::npos ? std::string::npos : ae - as);
                KwTrim(alt);
                if (!alt.empty()) {
                    bool neg = (alt[0] == '!');
                    if (neg) { alt = alt.substr(1); KwTrim(alt); }
                    if (!alt.empty()) {
                        bool present = text.find(alt) != std::string::npos;
                        if (neg) { if (present) negBad = true; }
                        else { anyPos = true; if (present) posHit = true; }
                    }
                }
                if (ae == std::string::npos) break;
                as = ae + 1;
            }
            bool termOk = negBad ? false : (anyPos ? posHit : true);
            if (!termOk) return false;     // 与：任一项不满足即整体不命中
        }
        if (te == std::string::npos) break;
        ts = te + 1;
    }
    return anyTerm;
}

bool AppCore::kwHit(const std::string& text, const std::string& type) {
    if (!m || text.empty()) return false;
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT word FROM keywords WHERE type=? AND enabled=1 AND COALESCE(platform,'')=''", -1, &st, nullptr) != SQLITE_OK) return false;
    sqlite3_bind_text(st, 1, type.c_str(), -1, nullptr);
    bool hit = false;
    while (!hit && sqlite3_step(st) == SQLITE_ROW) {
        const char* w = (const char*)sqlite3_column_text(st, 0);
        if (w && KwRuleMatch(w, text)) hit = true;   // 支持 ; 与 | 或 ! 非 组合
    }
    sqlite3_finalize(st);
    return hit;
}


// ---------------- 预置涉军敏感词库（舆情专家整理：9 大类，含组合规则降噪） ----------------
// 说明：sev = 命中预警等级 1-5；en=1 默认启用、0 预置但默认关闭（强泛化词，避免刷屏噪声）
struct KwPreset { const char* w; int sev; int en; };
static const KwPreset kMilPresets[] = {
    // ── 1. 武装力量与编制
    {"中国人民解放军",4,1},{"解放军",3,1},{"人民解放军",4,1},{"军队",3,1},{"部队",3,1},
    {"陆军",3,1},{"海军",3,1},{"空军",3,1},{"火箭军",4,1},{"战略支援部队",4,1},{"武警",3,1},{"武警部队",3,1},
    {"军区",3,1},{"战区",3,1},{"东部战区",4,1},{"南部战区",4,1},{"西部战区",4,1},{"北部战区",4,1},{"中部战区",4,1},
    {"集团军",4,1},{"合成旅",4,1},{"空降兵",4,1},{"海军陆战队",4,1},{"特种兵",3,1},{"特战",3,1},
    {"边防",3,1},{"海防",3,1},{"驻军",3,1},{"守备",3,1},{"卫戍",3,1},{"预备役",3,1},{"民兵",3,1},
    {"军分区",3,1},{"人武部",3,1},{"武装部",3,1},{"军校",3,1},{"国防大学",3,1},{"国防科技大学",3,1},
    {"中央军委",4,1},{"军委",4,1},{"国防部长",4,1},{"国防部",3,1},{"总参谋部",4,1},{"联合作战指挥中心",5,1},
    // ── 2. 装备与武器型号
    {"歼-20",4,1},{"歼20",4,1},{"歼-35",4,1},{"歼-16",4,1},{"歼-10",4,1},{"歼-15",4,1},{"歼-11",4,1},
    {"运-20",4,1},{"运20",4,1},{"轰-6K",4,1},{"轰6K",4,1},{"轰-20",5,1},{"直-20",4,1},{"直-10",4,1},{"武直-10",4,1},
    {"055型",4,1},{"052D",4,1},{"054A",4,1},{"075型",4,1},{"076型",4,1},
    {"山东舰",4,1},{"福建舰",4,1},{"辽宁舰",4,1},{"航母",3,1},{"核潜艇",5,1},{"094型",5,1},{"096型",5,1},
    {"潜艇",3,1},{"驱逐舰",3,1},{"护卫舰",3,1},{"两栖攻击舰",4,1},
    {"东风-41",5,1},{"东风41",5,1},{"东风-17",5,1},{"巨浪-3",5,1},{"鹰击-21",4,1},
    {"红旗-9",4,1},{"红旗-19",4,1},{"霹雳-15",4,1},{"无侦-8",4,1},{"翼龙无人机",4,1},{"彩虹-4",4,1},{"攻击-11",4,1},
    {"高超声速",4,1},{"高超音速",4,1},{"隐身战机",4,1},{"五代机",3,1},{"六代机",4,1},{"激光武器",4,1},
    {"无人机蜂群",4,1},{"电磁炮",4,1},{"导弹",3,1},{"巡航导弹",4,1},{"弹道导弹",5,1},{"洲际导弹",5,1},{"反舰导弹",4,1},
    // ── 3. 演训与军事行动
    {"军演",3,1},{"军事演习",4,1},{"联合演习",4,1},{"实兵演练",4,1},{"实弹射击",4,1},{"战备",3,1},
    {"战备巡航",4,1},{"绕台",4,1},{"抵近侦察",5,1},{"战巡",4,1},{"增兵",3,1},{"调兵",3,1},{"兵力部署",4,1},
    {"试射",4,1},{"拉练",3,1},{"军事行动",3,1},{"动武",4,1},{"开战",4,1},{"交火",4,1},{"停火",3,1},
    {"撤军",3,1},{"增援",3,1},{"作战",3,1},{"空袭",4,1},{"轰炸",4,1},{"封锁",3,1},
    {"夺岛",5,1},{"登陆作战",5,1},{"实兵实弹",4,1},{"战备值班",3,1},
    // ── 4. 军事设施与地点
    {"军事基地",4,1},{"军港",4,1},{"军工厂",5,1},{"军工企业",3,1},{"靶场",3,1},{"试验场",3,1},
    {"导弹阵地",5,1},{"雷达站",3,1},{"洞库",4,1},{"军用机场",4,1},{"弹药库",5,1},{"军需仓库",4,1},
    {"地下指挥所",5,1},{"舰艇基地",4,1},{"核潜艇基地",5,1},{"军管区",4,1},
    // ── 5. 保密 · 情报 · 间谍
    {"泄密",5,1},{"泄露军事",5,1},{"涉密",5,1},{"绝密",5,1},{"机密文件",5,1},{"军事秘密",5,1},
    {"军事情报",5,1},{"间谍",5,1},{"策反",5,1},{"叛逃",5,1},{"出卖情报",5,1},{"侦察卫星",4,1},
    {"情报",3,1},{"渗透",3,1},{"监听",3,1},{"内部资料",3,0},{"保密协议",2,0},
    // ── 6. 涉军人员 · 权益 · 事件（组合规则降噪）
    {"退役军人",3,1},{"退伍军人",3,1},{"老兵",2,1},{"军属",3,1},{"烈属",3,1},{"军嫂",2,1},
    {"优抚",3,1},{"军转干部",3,1},{"征兵",3,1},{"应征入伍",3,1},{"退役军人事务部",2,1},
    {"军饷",3,1},{"军费",3,1},{"国防预算",3,1},{"国防开支",3,1},{"军民融合",3,1},
    {"军人维权",5,1},{"军人待遇",4,1},{"军属上访",5,1},{"军人上访",5,1},{"军转干部上访",5,1},
    {"伤亡;军",5,1},{"阵亡",5,1},{"牺牲;战士|军人|飞行员|官兵",5,1},{"坠机;军|战机|飞行员",5,1},
    {"演习;事故",5,1},{"军演|演习|演练;伤亡|事故",5,1},{"军演|演习;!招聘",4,1},{"训练;事故;军",5,1},{"弹药;爆炸",5,1},{"军车;事故",4,1},{"军机;坠毁",5,1},
    {"舰艇;沉没",5,1},{"军人;自杀",5,1},{"部队;腐败",4,1},{"军官;落马",4,1},
    // ── 7. 台海 · 南海 · 边境
    {"台海",4,1},{"台湾海峡",4,1},{"海峡中线",4,1},{"军机绕台",5,1},{"解放军绕台",5,1},
    {"南海诸岛",3,1},{"南沙",3,1},{"西沙",3,1},{"钓鱼岛",3,1},{"中印边境",4,1},{"加勒万河谷",4,1},
    {"边境冲突",4,1},{"领土争端",3,1},{"争议海域",4,1},{"东海防空识别区",4,1},{"仁爱礁",4,1},
    // ── 8. 国际军事
    {"美军",3,1},{"俄军",3,1},{"日本自卫队",3,1},{"北约",3,1},{"雇佣兵",4,1},{"瓦格纳",4,1},
    {"塔利班",3,1},{"军事援助",3,1},{"军售",3,1},{"军购",3,1},{"军事同盟",3,1},{"军贸",3,1},
    {"核武器",5,1},{"核试验",5,1},{"生化武器",5,1},{"化学武器",5,1},{"导弹防御系统",4,1},
    {"萨德",4,1},{"爱国者导弹",4,1},{"航母战斗群",4,1},
    // ── 9. 强泛化词（预置但默认关闭：开启后噪声较大，按需启用）
    {"军",1,0},{"军事",2,0},{"国防",2,0},{"军人",2,0},{"军工",2,0},{"军旅",1,0},
    {"军迷",1,0},{"军考",1,0},{"军恋",1,0},{"军人优先",1,0},{"集结",2,0},{"前线",2,0},{"拦截",2,0},
};

int AppCore::seedMilitaryKeywords() {
    if (!m) return 0;
    int added = 0;
    for (auto& p : kMilPresets) {
        sqlite3_stmt* q = nullptr;
        bool exists = false;
        if (sqlite3_prepare_v2(m->db, "SELECT 1 FROM keywords WHERE word=?1 AND type='sensitive' AND COALESCE(platform,'')='' LIMIT 1",
                               -1, &q, nullptr) == SQLITE_OK) {
            sqlite3_bind_text(q, 1, p.w, -1, SQLITE_TRANSIENT);
            exists = sqlite3_step(q) == SQLITE_ROW;
            sqlite3_finalize(q);
        }
        if (exists) continue;
        sqlite3_stmt* st = nullptr;
        if (sqlite3_prepare_v2(m->db, "INSERT INTO keywords(word,type,platform,sev,enabled,ctime) VALUES(?1,'sensitive','',?2,?3,?4)",
                               -1, &st, nullptr) != SQLITE_OK) continue;
        sqlite3_bind_text(st, 1, p.w, -1, SQLITE_TRANSIENT);
        sqlite3_bind_int(st, 2, p.sev);
        sqlite3_bind_int(st, 3, p.en);
        sqlite3_bind_text(st, 4, nowStr().c_str(), -1, SQLITE_TRANSIENT);
        if (sqlite3_step(st) == SQLITE_DONE) added++;
        sqlite3_finalize(st);
    }
    return added;
}

void AppCore::runTask(int id) {
    // 由外部（main）通过浏览引擎执行；此处仅计数
    noteRun(true, 0);
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(m->db, "UPDATE tasks SET count=count+1, last_run=? WHERE id=?", -1, &st, nullptr) == SQLITE_OK) {
        sqlite3_bind_int64(st, 1, (long long)time(nullptr));
        sqlite3_bind_int(st, 2, id);
        sqlite3_step(st);
        sqlite3_finalize(st);
    }
}

void AppCore::taskTick() {
    if (!m) return;
    long long now = (long long)time(nullptr);
    // 程序启动后首次巡检：不执行任何任务，只把启用中的任务 last_run 重置为当前时刻
    // （否则上次关闭期间已到期的任务会在启动后立刻自动运行 —— 用户要求：启动时不自动跑任务）
    if (!schedArmed) {
        schedArmed = true;
        std::string sql = "UPDATE tasks SET last_run = " + std::to_string(now) + " WHERE enabled = 1";
        sqlite3_exec(m->db, sql.c_str(), nullptr, nullptr, nullptr);
        return;
    }
    sqlite3_stmt* st = nullptr;
    // 收集到期任务 id 列表（简单遍历）
    if (sqlite3_prepare_v2(m->db, "SELECT id, interval_s, last_run FROM tasks WHERE enabled=1", -1, &st, nullptr) == SQLITE_OK) {
        while (sqlite3_step(st) == SQLITE_ROW) {
            int id = sqlite3_column_int(st, 0);
            int iv = sqlite3_column_int(st, 1);
            long long lr = sqlite3_column_int64(st, 2);
            if (now - lr >= iv) {
                // 到期：标记执行（main 层通过窗口消息触发采集）
                dueTaskId = id;
            }
        }
        sqlite3_finalize(st);
    }
}

// ---- 指标 ----
void AppCore::clearPosts() {
    if (!m) return;
    sqlite3_exec(m->db, "DELETE FROM posts", nullptr, nullptr, nullptr);
    streamBuf.clear();
}

void AppCore::noteRun(bool ok, int items) {
    m_runs++;
    if (ok) m_runOk++;
    if (m) {
        sqlite3_stmt* st = nullptr;
        if (sqlite3_prepare_v2(m->db, "INSERT INTO metrics(ts,ok,items) VALUES(?,?,?)", -1, &st, nullptr) == SQLITE_OK) {
            sqlite3_bind_int64(st, 1, (long long)time(nullptr));
            sqlite3_bind_int(st, 2, ok ? 1 : 0);
            sqlite3_bind_int(st, 3, items);
            sqlite3_step(st);
            sqlite3_finalize(st);
        }
    }
}

// ---- 分析（中文情感词典 + 否定翻转 + 程度） ----
std::string AppCore::analyzeSentiment(const std::string& text) {
    static const char* POS[] = {"好", "棒", "赞", "优秀", "成功", "增长", "突破", "创新", "繁荣", "满意", "喜欢", "利好",
                                "回升", "复苏", "振奋", "夺冠", "领先", "进步", "改善", "高效", "稳定", "安全", "健康", "顺畅",
                                "强劲", "丰收", "亮点", "突破", "飞跃", "里程碑", "点赞", "看好", "机遇", "红利", "回升", "走强"};
    static const char* NEG[] = {"差", "坏", "惨", "跌", "崩", "危机", "风险", "担忧", "恐慌", "暴跌", "下跌", "亏损", "裁员",
                                "事故", "故障", "违规", "处罚", "封禁", "造假", "曝光", "投诉", "不满", "愤怒", "谴责", "抵制",
                                "失控", "恶化", "衰退", "萧条", "失业", "倒闭", "暴雷", "失效", "泄露", "入侵", "攻击", "伤亡"};
    static const char* NEGATE[] = {"不", "没", "无", "未", "非", "并非", "毫无", "缺乏", "不算", "不太"};
    static const char* INTENS[] = {"非常", "十分", "极其", "特别", "格外", "相当", "很", "太", "超级", "绝对"};
    int score = 0;
    bool negate = false;
    int intens = 1;
    size_t i = 0;
    while (i < text.size()) {
        bool matched = false;
        for (const char* n : NEGATE) {
            std::string t = n;
            if (text.compare(i, t.size(), t) == 0) { negate = !negate; i += t.size(); matched = true; break; }
        }
        if (matched) continue;
        for (const char* n : INTENS) {
            std::string t = n;
            if (text.compare(i, t.size(), t) == 0) { intens = 2; i += t.size(); matched = true; break; }
        }
        if (matched) continue;
        for (const char* w : POS) {
            std::string t = w;
            if (text.compare(i, t.size(), t) == 0) {
                score += (negate ? -1 : 1) * intens;
                i += t.size(); matched = true; break;
            }
        }
        if (matched) { negate = false; intens = 1; continue; }
        for (const char* w : NEG) {
            std::string t = w;
            if (text.compare(i, t.size(), t) == 0) {
                score -= (negate ? -1 : 1) * intens;
                i += t.size(); matched = true; break;
            }
        }
        if (matched) { negate = false; intens = 1; continue; }
        // 感叹加强
        if (text[i] == '!' || text[i] == '！') { if (score > 0) score += 1; if (score < 0) score -= 1; }
        i++;
    }
    if (score > 0) return "正面";
    if (score < 0) return "负面";
    return "中性";
}

std::string AppCore::classify(const std::string& text) {
    static const struct { const char* cat; const char* words; } RULES[] = {
        {"军事", "军队 国防 导弹 战机 航母 演习 装备 部队 作战 边境 巡航 军演 军舰"},
        {"科技", "人工智能 AI 芯片 机器人 卫星 航天 量子 5G 新能源 数字人 大模型"},
        {"财经", "股市 金融 经济 投资 房价 利率 银行 保险 基金 财报 降息 通胀"},
        {"社会", "民生 教育 医疗 就业 交通 城市 社区 基层 养老 保障"},
        {"娱乐", "明星 电影 综艺 音乐 演唱会 热搜 网红 直播 电视剧"},
        {"体育", "足球 篮球 比赛 冠军 奥运 联赛 决赛 进球"},
        {"国际", "美国 俄罗斯 欧洲 中东 联合国 外交 制裁 峰会 冲突 战争"},
        {"灾难", "地震 台风 洪水 暴雨 火灾 事故 伤亡 预警 救援"},
    };
    for (auto& r : RULES) {
        std::istringstream ss(r.words);
        std::string w;
        while (ss >> w) {
            if (text.find(w) != std::string::npos) return r.cat;
        }
    }
    return "综合";
}

// ================= 全文累积 =================
bool AppCore::appendContent(const std::string& platform, const std::string& title,
                            const std::string& url, const std::string& block, int* outId, bool* wasNew) {
    if (outId) *outId = 0;
    if (wasNew) *wasNew = false;
    if (!m || block.empty()) {
        g_lastIngestReason = "empty-block";
        MobileDebug(("ingest-skip: empty-block plat=" + platform + " t=" + title.substr(0, 40)).c_str());
        return false;
    }
    // 注意：block.size() 是字节数，UTF-8 下一个汉字 3 字节 —— 旧阈值 8 字节等于「≥3 个汉字」，
    // 会把「第5集」「手搓一台坦克」这类短标题/短正文误杀（实测抖音 24 条被吞）。
    // 真正的垃圾内容由 quality gate（错误页/加载中）负责拦，这里只挡空壳。
    if (block.size() < 4 || block.size() > 4000) {
        g_lastIngestReason = "block-size";
        MobileDebug(("ingest-skip: block-size=" + std::to_string((int)block.size()) +
                     " plat=" + platform + " t=" + title.substr(0, 40)).c_str());
        return false;
    }

    // —— 入库质量闸门：错误页/跳转页/加载中文案一律拒收（舆情数据不掺垃圾）——
    {
        std::string lowTitle = title, lowUrl = url;
        for (auto& ch : lowTitle) ch = (char)tolower((unsigned char)ch);
        for (auto& ch : lowUrl) ch = (char)tolower((unsigned char)ch);
        if (lowUrl.rfind("chrome-error", 0) == 0 || lowUrl.rfind("about:", 0) == 0 ||
            lowUrl.rfind("data:", 0) == 0 || lowUrl.rfind("edge-error", 0) == 0 ||
            lowUrl.rfind("chrome://", 0) == 0) {
            g_lastIngestReason = "bad-url";
            MobileDebug(("ingest-reject: bad-url " + url.substr(0, 80)).c_str());
            bumpIngest(platform, "store", "rejected");
            return false;
        }
        static const char* kBadTitle[] = { "无法访问此页面", "页面不存在", "加载中", "正在加载",
                                          "err_", "网络连接已断开", "网页无法打开" };
        if (title.size() <= 30) {
            for (auto* kw : kBadTitle) {
                if (lowTitle.find(kw) != std::string::npos) {
                    g_lastIngestReason = "bad-title";
                    MobileDebug(("ingest-reject: bad-title " + title.substr(0, 60)).c_str());
                    bumpIngest(platform, "store", "rejected");
                    return false;
                }
            }
        }
    }

    int id = 0;
    std::string old, oldTitle;
    {
        // ① 链接优先：同一链接只保留一条记录（页面是 SPA 时标题会在渲染过程中变化，
        //    把标题当主键会把一条视频拆成十几条）。
        sqlite3_stmt* q = nullptr;
        if (!url.empty() &&
            sqlite3_prepare_v2(m->db, "SELECT id,COALESCE(content,''),COALESCE(title,'') FROM posts WHERE url=?1 LIMIT 1",
                               -1, &q, nullptr) == SQLITE_OK) {
            sqlite3_bind_text(q, 1, url.c_str(), -1, nullptr);
            if (sqlite3_step(q) == SQLITE_ROW) {
                id = sqlite3_column_int(q, 0);
                old = ColStr(q, 1);
                oldTitle = ColStr(q, 2);
            }
            sqlite3_finalize(q);
        }
        // ② 兜底：链接为空（或历史记录无链接）时按标题找
        if (id == 0 &&
            sqlite3_prepare_v2(m->db, "SELECT id,COALESCE(content,'') FROM posts WHERE title=?1 ORDER BY id DESC LIMIT 1",
                               -1, &q, nullptr) == SQLITE_OK) {
            sqlite3_bind_text(q, 1, title.c_str(), -1, nullptr);
            if (sqlite3_step(q) == SQLITE_ROW) {
                id = sqlite3_column_int(q, 0);
                old = ColStr(q, 1);
            }
            sqlite3_finalize(q);
        }
    }
    // 标题回写：碎片阶段抓到的短标题（如「00:03」「@作者」）会被后续完整描述覆盖
    if (id > 0 && !title.empty() && title.size() > oldTitle.size() + 6) {
        sqlite3_stmt* t = nullptr;
        if (sqlite3_prepare_v2(m->db, "UPDATE posts SET title=?1 WHERE id=?2", -1, &t, nullptr) == SQLITE_OK) {
            sqlite3_bind_text(t, 1, title.c_str(), -1, SQLITE_TRANSIENT);
            sqlite3_bind_int(t, 2, id);
            sqlite3_step(t);
            sqlite3_finalize(t);
        }
    }
    if (id == 0) {
        // 还没有这条记录：中文正文以「标题 + 链接」开头，随后是页面文字/评论
        std::string head = "标题：" + title + "\n链接：" + url + "\n\n";
        if (!addPost(platform, title, "", url, head + block, "")) return false;
        if (wasNew) *wasNew = true;      // 真新增（未命中已有记录）
        sqlite3_stmt* q2 = nullptr;
        if (sqlite3_prepare_v2(m->db, "SELECT id FROM posts WHERE title=?1 AND url=?2 LIMIT 1",
                               -1, &q2, nullptr) == SQLITE_OK) {
            sqlite3_bind_text(q2, 1, title.c_str(), -1, nullptr);
            sqlite3_bind_text(q2, 2, url.c_str(), -1, nullptr);
            if (sqlite3_step(q2) == SQLITE_ROW) id = sqlite3_column_int(q2, 0);
            sqlite3_finalize(q2);
        }
        if (outId) *outId = id;
        return true;
    }
    if (old.find(block) != std::string::npos) {
        // 已有相同文本块 → 不重复追加。
        // 注意：这不是"失败"，是同一条内容重复出现（滚动/刷新都会触发）。
        // 旧实现 return false → 被上层计为 rejected，把成功率污名化为"漏采"（实测抖音 13 条/轮）。
        g_lastIngestReason = "same-block";
        if (outId) *outId = id;
        return true;      // 视为命中已有（wasNew 保持 false → 上层记 dupe）
    }
    std::string merged = old.empty() ? block : (old + "\n" + block);
    if (merged.size() > 400000) merged = merged.substr(merged.size() - 300000);   // 上限保护
    sqlite3_stmt* u = nullptr;
    if (sqlite3_prepare_v2(m->db, "UPDATE posts SET content=?1 WHERE id=?2", -1, &u, nullptr) != SQLITE_OK) {
        g_lastIngestReason = "update-prepare";
        MobileDebug(("ingest-skip: update-prepare-fail id=" + std::to_string(id) + " t=" + title.substr(0, 40)).c_str());
        return false;
    }
    sqlite3_bind_text(u, 1, merged.c_str(), -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(u, 2, id);
    bool ok = sqlite3_step(u) == SQLITE_DONE;
    int stepRc = ok ? SQLITE_DONE : sqlite3_errcode(m->db);
    sqlite3_finalize(u);
    if (!ok)   // 更新失败（锁竞争/IO）→ 必须留痕，否则表现为"成功率莫名偏低"
        g_lastIngestReason = "update-step";
        MobileDebug(("ingest-skip: update-step-fail id=" + std::to_string(id) +
                     " rc=" + std::to_string(stepRc) + " t=" + title.substr(0, 40)).c_str());
    if (ok && outId) *outId = id;
    return ok;
}

std::string AppCore::postContentByUrl(const std::string& url) {
    if (!m || url.empty()) return "";
    std::string out;
    sqlite3_stmt* q = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT COALESCE(content,'') FROM posts WHERE url=?1 LIMIT 1", -1, &q, nullptr) == SQLITE_OK) {
        sqlite3_bind_text(q, 1, url.c_str(), -1, nullptr);
        if (sqlite3_step(q) == SQLITE_ROW) out = ColStr(q, 0);
        sqlite3_finalize(q);
    }
    return out;
}

std::string AppCore::postContentById(int id) {
    if (!m || id <= 0) return "";
    std::string out;
    sqlite3_stmt* q = nullptr;
    if (sqlite3_prepare_v2(m->db, "SELECT COALESCE(content,'') FROM posts WHERE id=?1", -1, &q, nullptr) == SQLITE_OK) {
        sqlite3_bind_int(q, 1, id);
        if (sqlite3_step(q) == SQLITE_ROW) out = ColStr(q, 0);
        sqlite3_finalize(q);
    }
    return out;
}
