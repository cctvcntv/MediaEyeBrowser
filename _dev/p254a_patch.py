# -*- coding: utf-8 -*-
"""p254（C++ 部分）：大模型多渠道 + 默认模型 + 获取模型列表 + 面板翻译（本地/大模型）

core.h  : 嵌套结构 LlmChannel + 5 个渠道方法声明
core.cpp: llm_channels 建表 + 方法实现（Key 用 DPAPI 加密存储）
main.cpp: 启动迁移（旧 ini 单渠道 → 首个渠道）、默认渠道解析到 g_llm*、
          PushState 下发渠道列表与翻译引擎、8 个面板命令、面板消息发送助手
"""
import io, sys

CORE_H = r"D:\AIbrower\MediaEyeBrowser\core.h"
CORE_C = r"D:\AIbrower\MediaEyeBrowser\core.cpp"
MAIN = r"D:\AIbrower\MediaEyeBrowser\main.cpp"

applied = []


def patch_file(path, edits, binary=False):
    src = io.open(path, encoding="utf-8", newline="").read()
    for tag, old, new, cnt in edits:
        n = src.count(old)
        if n != cnt:
            print("[FAIL] %s / %s：期望 %d 实际 %d" % (path, tag, cnt, n))
            print("       %r" % (old[:130],))
            sys.exit(1)
        src = src.replace(old, new, cnt)
        applied.append("%s/%s" % (path.split("\\")[-1], tag))
    io.open(path, "w", encoding="utf-8", newline="").write(src)


# ============================ core.h ============================
patch_file(CORE_H, [
    ("LlmChannel 结构+方法",
     "    // ---- 词库（过滤词 / 敏感词）----\n",
     '''    // ---- 大模型渠道（多渠道；API Key 用 DPAPI 加密入库）----
    struct LlmChannel {
        int id = 0;
        std::string name, base, key, model, models;   // key = 解密后的明文；models = 逗号分隔缓存
        bool isDefault = false;
    };
    std::vector<LlmChannel> listLlmChannels();                 // key 已解密（仅内存）
    int  saveLlmChannel(int id, const std::string& name, const std::string& base,
                        const std::string& key, const std::string& model,
                        const std::string& models);            // id<=0 新建；key 为空表示不修改
    bool delLlmChannel(int id);
    bool setDefaultLlmChannel(int id);
    LlmChannel defaultLlmChannel();                            // 无默认则返回 id=0

    // ---- 词库（过滤词 / 敏感词）----
''', 1),
])

# ============================ core.cpp ============================
patch_file(CORE_C, [
    ("建表 llm_channels",
     '''"CREATE TABLE IF NOT EXISTS judge_log(id INTEGER PRIMARY KEY AUTOINCREMENT, alert_id INTEGER DEFAULT 0, platform TEXT, title TEXT, sentiment TEXT, severity INTEGER DEFAULT 0, note TEXT, model TEXT, created_at TEXT);";''',
     '''"CREATE TABLE IF NOT EXISTS judge_log(id INTEGER PRIMARY KEY AUTOINCREMENT, alert_id INTEGER DEFAULT 0, platform TEXT, title TEXT, sentiment TEXT, severity INTEGER DEFAULT 0, note TEXT, model TEXT, created_at TEXT);"
            "CREATE TABLE IF NOT EXISTS llm_channels(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, base TEXT,"
            " key_enc TEXT, model TEXT, models TEXT, is_default INTEGER DEFAULT 0, sort INTEGER DEFAULT 0);";''', 1),
    ("渠道方法实现",
     "std::vector<Alert> AppCore::listAlerts() {",
     '''// ---------------- 大模型渠道 ----------------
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

std::vector<Alert> AppCore::listAlerts() {''', 1),
])

# ============================ main.cpp ============================
patch_file(MAIN, [
    # 1) 状态变量
    ("trEngine 变量",
     "static bool  g_trAuto = false;      // 自动翻译其他语种页面\n",
     'static bool  g_trAuto = false;      // 旧版自动翻译开关（已下线，仅保留读取兼容）\n'
     'static std::string g_trEngine = "local";   // 翻译引擎：local=本地 MiniMT / llm=大模型\n', 1),

    # 2) 面板消息助手 + 渠道 → g_llm* 解析（放在 HttpPostJson 之前）
    ("渠道解析与面板助手",
     "static bool HttpPostJson(const std::string& url, const std::string& body, int sec, std::string& resp) {",
     '''// ---- 面板消息下发助手（type + data JSON）----
static void PanelSendJson(const std::string& type, const std::string& dataJson) {
    if (!g_panelWebview) return;
    std::string s = "{\\"type\\":\\"" + type + "\\",\\"data\\":" + (dataJson.empty() ? "null" : dataJson) + "}";
    g_panelWebview->PostWebMessageAsJson(u8to16(s).c_str());
}

// ---- 默认大模型渠道 → 全局 g_llm*（所有 AI 功能沿用原有代码路径）----
static void ApplyDefaultLlmChannel() {
    auto ch = AppCore::inst().defaultLlmChannel();
    if (ch.id > 0) {
        if (!ch.base.empty()) g_llmBase = ch.base;
        if (!ch.model.empty()) g_llmModel = ch.model;
        if (!ch.key.empty()) g_llmKey = ch.key;
    }
}

// ---- 旧 ini 单渠道配置 → 首个渠道（幂等迁移，仅当渠道表为空时执行）----
static void MigrateLlmChannelFromIni() {
    auto& C = AppCore::inst();
    if (!C.listLlmChannels().empty()) return;
    std::string b = IniGetLine("llm_base"), m = IniGetLine("llm_model"), k = IniGetLine("llm_key");
    if (b.empty() || k.empty()) return;
    int id = C.saveLlmChannel(0, "默认渠道（由旧配置迁移）", b, k, m, m);
    if (id > 0) { C.setDefaultLlmChannel(id); ToastMsg("已把原有大模型配置迁移到「模型设置」"); }
}

// ---- GET 请求（用于获取模型列表 /v1/models）----
static bool HttpGetJsonAuth(const std::string& url, const std::string& bearer, int sec, std::string& resp) {
    std::string scheme = "https", hostn, path = "/";
    size_t p = url.find("://");
    if (p != std::string::npos) { scheme = url.substr(0, p); p += 3; } else p = 0;
    size_t q = url.find('/', p);
    if (q == std::string::npos) { hostn = url.substr(p); } else { hostn = url.substr(p, q - p); path = url.substr(q); }
    INTERNET_PORT port = (scheme == "http") ? 80 : 443;
    bool tls = (scheme != "http");
    HINTERNET hs = WinHttpOpen(L"MediaEyeBrowser/1.0", WINHTTP_ACCESS_TYPE_DEFAULT_PROXY,
                               WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    if (!hs) return false;
    HINTERNET hc = WinHttpConnect(hs, u8to16(hostn).c_str(), port, 0);
    if (!hc) { WinHttpCloseHandle(hs); return false; }
    HINTERNET hr = WinHttpOpenRequest(hc, L"GET", u8to16(path).c_str(), nullptr,
                                      WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES,
                                      tls ? WINHTTP_FLAG_SECURE : 0);
    if (!hr) { WinHttpCloseHandle(hc); WinHttpCloseHandle(hs); return false; }
    DWORD fl = SECURITY_FLAG_IGNORE_UNKNOWN_CA | SECURITY_FLAG_IGNORE_CERT_DATE_INVALID |
               SECURITY_FLAG_IGNORE_CERT_CN_INVALID | SECURITY_FLAG_IGNORE_CERT_WRONG_USAGE;
    WinHttpSetOption(hr, WINHTTP_OPTION_SECURITY_FLAGS, &fl, sizeof(fl));
    WinHttpSetTimeouts(hr, sec * 1000, sec * 1000, sec * 1000, sec * 1000);
    std::wstring hdr = L"Accept: application/json\\r\\n";
    if (!bearer.empty()) hdr += L"Authorization: Bearer " + u8to16(bearer) + L"\\r\\n";
    bool ok = false;
    if (WinHttpSendRequest(hr, hdr.c_str(), (DWORD)-1L, nullptr, 0, 0, 0) &&
        WinHttpReceiveResponse(hr, nullptr)) {
        DWORD avail = 0, total = 0;
        char buf[8192];
        while (WinHttpQueryDataAvailable(hr, &avail) && avail > 0) {
            DWORD rd = 0;
            if (WinHttpReadData(hr, buf, avail < sizeof(buf) ? avail : (DWORD)sizeof(buf), &rd) && rd > 0) {
                resp.append(buf, rd); total += rd;
            }
            if (total > 4000000) break;
        }
        ok = !resp.empty();
    }
    WinHttpCloseHandle(hr); WinHttpCloseHandle(hc); WinHttpCloseHandle(hs);
    return ok;
}

// ---- 从 /v1/models 响应里抽取模型 id 列表（不依赖 JSON 库，兼容各家字段）----
static std::vector<std::string> ExtractModelIds(const std::string& body) {
    std::vector<std::string> out;
    size_t p = 0;
    while ((p = body.find("\\"id\\"", p)) != std::string::npos) {
        size_t c = body.find(':', p);
        if (c == std::string::npos) break;
        size_t q1 = body.find('"', c), q2 = (q1 == std::string::npos) ? std::string::npos : body.find('"', q1 + 1);
        if (q1 == std::string::npos || q2 == std::string::npos) break;
        std::string id = body.substr(q1 + 1, q2 - q1 - 1);
        if (!id.empty() && id.size() < 200) out.push_back(id);
        p = q2 + 1;
        if (out.size() > 500) break;
    }
    return out;
}

static bool HttpPostJson(const std::string& url, const std::string& body, int sec, std::string& resp) {''', 1),
])
print("[OK] 阶段一（core/main 基础）应用 %d 处" % len(applied))
for a in applied:
    print("     -", a)
