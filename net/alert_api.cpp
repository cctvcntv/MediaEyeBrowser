// 由 main.cpp 搬出（p192）：预警只读 HTTP 服务（独立线程 + select 轮询）
#include "alert_api.h"
#pragma comment(lib, "advapi32.lib")   // CryptAcquireContext/CryptGenRandom（令牌）

// ==================== 预警信息同步 API（本机 HTTP 服务，供其他系统读取预警）====================
// 工作台 → 系统设置 → 同步预警：可设监听 IP/端口、启用开关、授权 IP 白名单/黑名单。
// 只读、只暴露预警信息；默认关闭且只绑 127.0.0.1，避免无意对外。
#pragma comment(lib, "ws2_32.lib")

bool        g_syncEnabled  = false;
std::string g_syncBindIp   = "127.0.0.1";
int         g_syncPort     = 8899;
int         g_syncAclMode  = 0;      // 0=白名单（仅列表内可访问）1=黑名单（列表内禁止）
std::string g_syncAclList;           // 逗号分隔，支持 192.168.1.* 前缀通配
std::string g_syncLastReq;
std::string g_syncToken;            // 访问令牌（32 hex，非本机请求必须携带）           // 最近一次请求（状态展示用）
int         g_syncReqCount = 0;
static SOCKET      g_syncSock     = INVALID_SOCKET;
static std::thread g_syncThread;
static std::atomic<bool> g_syncStop{ false };
static bool        g_syncWsa      = false;

// —— 访问令牌：32 位十六进制，来自 CSPRNG；落 mediaeye.ini 的 sync_token ——
static std::string SyncGenToken() {
    unsigned char rnd[16] = {};
    bool ok = false;
    HCRYPTPROV prov = 0;
    if (CryptAcquireContextW(&prov, nullptr, nullptr, PROV_RSA_FULL, CRYPT_VERIFYCONTEXT)) {
        ok = CryptGenRandom(prov, sizeof(rnd), rnd) == TRUE;
        CryptReleaseContext(prov, 0);
    }
    if (!ok) {
        DWORD t = GetTickCount(), p = GetCurrentProcessId();
        for (int i = 0; i < 16; i++) rnd[i] = (unsigned char)((t >> ((i % 4) * 8)) ^ (p + i * 31));
    }
    static const char* hex = "0123456789abcdef";
    std::string s;
    for (int i = 0; i < 16; i++) { s += hex[rnd[i] >> 4]; s += hex[rnd[i] & 15]; }
    return s;
}

// 本机回环免令牌：面板自检与本机脚本无需配置
bool SyncIsLocal(const std::string& ip) {
    return ip == "127.0.0.1" || ip == "::1" || ip.rfind("127.", 0) == 0;
}

std::string SyncResetToken() {
    g_syncToken = SyncGenToken();
    SaveSyncToIni();
    MobileDebug(("alertapi: token rotated " + g_syncToken.substr(0, 4) + "****").c_str());
    return g_syncToken;
}

// 取请求头（大小写不敏感）
static std::string SyncHeader(const std::string& req, const char* name) {
    std::string low;
    low.reserve(req.size());
    for (char ch : req) low += (char)tolower((unsigned char)ch);
    std::string key = std::string(name) + ":";
    size_t p = low.find(std::string("\r\n") + key);
    if (p == std::string::npos) return "";
    p = low.find(':', p);
    if (p == std::string::npos) return "";
    size_t e = low.find("\r\n", p);
    std::string v = req.substr(p + 1, (e == std::string::npos ? req.size() : e) - p - 1);
    while (!v.empty() && (v.front() == ' ' || v.front() == '\t')) v.erase(v.begin());
    while (!v.empty() && (v.back() == ' ' || v.back() == '\t' || v.back() == '\r')) v.pop_back();
    return v;
}

static std::string SyncToday() {
    time_t t = time(nullptr);
    tm lt{};
    localtime_s(&lt, &t);
    char b[16] = {};
    strftime(b, sizeof(b), "%Y-%m-%d", &lt);
    return b;
}

void LoadSyncFromIni() {
    std::string v;
    if (!(v = IniGetLine("sync_enabled")).empty()) g_syncEnabled = (v == "1");
    if (!(v = IniGetLine("sync_ip")).empty())      g_syncBindIp = v;
    if (!(v = IniGetLine("sync_port")).empty())    { int n = atoi(v.c_str()); if (n >= 1024 && n <= 65535) g_syncPort = n; }
    if (!(v = IniGetLine("sync_acl_mode")).empty()) g_syncAclMode = atoi(v.c_str()) == 1 ? 1 : 0;
    if (!(v = IniGetLine("sync_acl_list")).empty()) g_syncAclList = v;
    g_syncToken = IniGetLine("sync_token");
    if (g_syncToken.empty()) {                 // 首次启用/升级：自动生成并落盘
        g_syncToken = SyncGenToken();
        IniSetLine("sync_token", g_syncToken);
    }
}

void SaveSyncToIni() {
    IniSetLine("sync_enabled", g_syncEnabled ? "1" : "0");
    IniSetLine("sync_ip", g_syncBindIp);
    IniSetLine("sync_port", std::to_string(g_syncPort));
    IniSetLine("sync_acl_mode", std::to_string(g_syncAclMode));
    IniSetLine("sync_acl_list", g_syncAclList);
}

static bool SyncIpMatch(const std::string& ip, const std::string& rule) {
    if (rule.empty()) return false;
    if (rule == "*") return true;
    size_t star = rule.find('*');
    if (star == std::string::npos) return ip == rule;
    return ip.size() >= star && ip.compare(0, star, rule.substr(0, star)) == 0;
}

// 白名单：仅列表内可访问；黑名单：除列表外都可访问。本机始终放行（面板自检不会被自己拦）
static bool SyncAclAllows(const std::string& ip) {
    if (ip == "127.0.0.1" || ip == "::1") return true;
    std::vector<std::string> rules;
    std::string cur;
    for (char c : g_syncAclList) {
        if (c == ',' || c == ';' || c == ' ' || c == '\n' || c == '\r') {
            if (!cur.empty()) { rules.push_back(cur); cur.clear(); }
        } else cur += c;
    }
    if (!cur.empty()) rules.push_back(cur);
    if (rules.empty()) return true;                       // 未配规则：不拦（避免误锁死）
    bool hit = false;
    for (auto& r : rules) if (SyncIpMatch(ip, r)) { hit = true; break; }
    return g_syncAclMode == 0 ? hit : !hit;
}

// ---- JSON 输出 ----
static Json SyncAlertToJson(const Alert& a, bool withContent) {
    Json o = Json::makeObj();
    o.set("id", Json::makeNum(a.id));
    o.set("platform", Json::makeStr(a.platform));
    o.set("platformName", Json::makeStr(u16to8(PlatZh(a.platform))));
    o.set("title", Json::makeStr(a.title));
    o.set("author", Json::makeStr(a.author));
    o.set("url", Json::makeStr(a.url));
    o.set("sentiment", Json::makeStr(a.sentiment));
    o.set("level", Json::makeNum(a.severity));
    o.set("note", Json::makeStr(a.note));
    o.set("time", Json::makeStr(a.time));
    if (withContent) o.set("content", Json::makeStr(a.content));
    return o;
}

static std::string SyncBuildAlertsJson(int limit, int offset, const std::string& plat, int sinceId, bool withContent) {
    auto& C = AppCore::inst();
    auto all = C.listAlerts();
    Json arr = Json::makeArr();
    int total = 0, skipped = 0;
    for (auto& a : all) {
        if (sinceId > 0 && a.id <= sinceId) continue;
        if (!plat.empty() && a.platform != plat) continue;
        total++;
        if (skipped < offset) { skipped++; continue; }
        if ((int)arr.arr.size() >= limit) continue;
        arr.push(SyncAlertToJson(a, withContent));
    }
    Json out = Json::makeObj();
    out.set("ok", Json::makeBool(true));
    out.set("total", Json::makeNum(total));
    out.set("count", Json::makeNum((long long)arr.arr.size()));
    out.set("items", arr);
    return out.dump();
}

static std::string SyncBuildStatsJson() {
    auto& C = AppCore::inst();
    auto all = C.listAlerts();
    std::map<std::string, int> byPlat;
    int today = 0, neg = 0;
    std::string d = SyncToday();
    for (auto& a : all) {
        byPlat[a.platform]++;
        if (a.time.rfind(d, 0) == 0) today++;
        if (a.sentiment.find("负面") != std::string::npos) neg++;
    }
    Json plats = Json::makeArr();
    for (auto& kv : byPlat) {
        Json o = Json::makeObj();
        o.set("platform", Json::makeStr(kv.first));
        o.set("count", Json::makeNum(kv.second));
        plats.push(o);
    }
    Json o = Json::makeObj();
    o.set("ok", Json::makeBool(true));
    o.set("alerts", Json::makeNum((long long)all.size()));
    o.set("today", Json::makeNum(today));
    o.set("negative", Json::makeNum(neg));
    o.set("byPlatform", plats);
    o.set("posts", Json::makeNum(C.countAll()));
    return o.dump();
}

// ---- 极简 HTTP 服务 ----
static void SyncSend(SOCKET c, int code, const std::string& body, const char* ctype = "application/json; charset=utf-8") {
    const char* reason = code == 200 ? "OK" : (code == 403 ? "Forbidden" : (code == 404 ? "Not Found" : "Bad Request"));
    std::string head = "HTTP/1.1 " + std::to_string(code) + " " + reason + "\r\n";
    head += std::string("Content-Type: ") + ctype + "\r\n";
    head += "Content-Length: " + std::to_string(body.size()) + "\r\n";
    head += "Access-Control-Allow-Origin: *\r\nAccess-Control-Allow-Headers: *\r\nAccess-Control-Allow-Methods: GET, OPTIONS\r\n";
    head += "Cache-Control: no-store\r\nConnection: close\r\n\r\n";
    std::string all = head + body;
    send(c, all.c_str(), (int)all.size(), 0);
}

static std::string SyncUrlDecode(const std::string& s) {
    std::string out;
    for (size_t i = 0; i < s.size(); i++) {
        if (s[i] == '%' && i + 2 < s.size()) {
            auto hex = [](char c) { return (c >= '0' && c <= '9') ? c - '0' : (c >= 'a' && c <= 'f') ? c - 'a' + 10 : (c >= 'A' && c <= 'F') ? c - 'A' + 10 : 0; };
            out += (char)(hex(s[i + 1]) * 16 + hex(s[i + 2]));
            i += 2;
        } else if (s[i] == '+') out += ' ';
        else out += s[i];
    }
    return out;
}

static void SyncHandleClient(SOCKET c, const std::string& clientIp) {
    char buf[4096] = {};
    int n = recv(c, buf, sizeof(buf) - 1, 0);
    if (n <= 0) { closesocket(c); return; }
    std::string req(buf, n);
    size_t sp1 = req.find(' ');
    size_t sp2 = req.find(' ', sp1 + 1);
    if (sp1 == std::string::npos || sp2 == std::string::npos) { SyncSend(c, 400, "{\"ok\":false,\"error\":\"bad request\"}"); closesocket(c); return; }
    std::string method = req.substr(0, sp1);
    std::string path = req.substr(sp1 + 1, sp2 - sp1 - 1);
    if (method == "OPTIONS") { SyncSend(c, 200, "{}"); closesocket(c); return; }
    if (!SyncAclAllows(clientIp)) {
        MobileDebug(("alertapi: DENY " + method + " " + path + " from " + clientIp).c_str());
        g_syncLastReq = clientIp + " 被拒绝（" + path + "）";
        SyncSend(c, 403, "{\"ok\":false,\"error\":\"ip not allowed\"}");
        closesocket(c);
        return;
    }
    // —— 令牌鉴权：非本机请求必须带 X-API-Key 头或 ?key= ——
    if (!SyncIsLocal(clientIp)) {
        std::string key;
        size_t kp = path.find("key=");
        if (kp != std::string::npos) {
            size_t amp = path.find('&', kp);
            key = path.substr(kp + 4, amp == std::string::npos ? std::string::npos : amp - kp - 4);
        }
        if (key.empty()) key = SyncHeader(req, "x-api-key");
        if (g_syncToken.empty() || key != g_syncToken) {
            MobileDebug(("alertapi: 401 " + method + " " + clientIp + " bad-token").c_str());
            g_syncLastReq = clientIp + " 令牌无效（" + method + "）";
            SyncSend(c, 401, "{\"ok\":false,\"error\":\"invalid or missing api key\",\"hint\":\"header X-API-Key 或 ?key=\"}");
            closesocket(c);
            return;
        }
    }
    std::string query;
    size_t qp = path.find('?');
    if (qp != std::string::npos) { query = path.substr(qp + 1); path = path.substr(0, qp); }
    std::map<std::string, std::string> qs;
    {
        size_t i = 0;
        while (i < query.size()) {
            size_t amp = query.find('&', i);
            std::string kv = query.substr(i, amp == std::string::npos ? std::string::npos : amp - i);
            size_t eq = kv.find('=');
            if (eq != std::string::npos) qs[kv.substr(0, eq)] = SyncUrlDecode(kv.substr(eq + 1));
            if (amp == std::string::npos) break;
            i = amp + 1;
        }
    }
    auto num = [&](const char* k, int def) { auto it = qs.find(k); return it == qs.end() ? def : atoi(it->second.c_str()); };
    std::string body;
    int code = 200;
    if (path == "/api/health") {
        Json o = Json::makeObj();
        o.set("ok", Json::makeBool(true));
        o.set("app", Json::makeStr("MediaEyeBrowser"));
        o.set("version", Json::makeStr("2.2"));
        o.set("alerts", Json::makeNum(AppCore::inst().listAlerts().size()));
        body = o.dump();
    } else if (path == "/api/stats") {
        body = SyncBuildStatsJson();
    } else if (path == "/api/alerts") {
        int limit = num("limit", 200);
        if (limit <= 0 || limit > 2000) limit = 200;
        int offset = num("offset", 0);
        if (offset < 0) offset = 0;
        std::string plat = qs.count("platform") ? qs["platform"] : "";
        int since = num("since_id", 0);
        bool withContent = num("content", 0) == 1;
        body = SyncBuildAlertsJson(limit, offset, plat, since, withContent);
    } else if (path.rfind("/api/alerts/", 0) == 0) {
        int id = atoi(path.substr(std::string("/api/alerts/").size()).c_str());   // 路径前缀长度别写死
        auto& C = AppCore::inst();
        bool found = false;
        for (auto& a : C.listAlerts()) {
            if (a.id != id) continue;
            Json o = SyncAlertToJson(a, true);
            body = o.dump();
            found = true;
            break;
        }
        if (!found) { code = 404; body = "{\"ok\":false,\"error\":\"alert not found\"}"; }
    } else {
        code = 404;
        body = "{\"ok\":false,\"error\":\"not found\",\"endpoints\":[\"/api/health\",\"/api/stats\",\"/api/alerts?limit=&offset=&platform=&since_id=&content=1\",\"/api/alerts/<id>\"]}";
    }
    SyncSend(c, code, body);
    closesocket(c);
    g_syncReqCount++;
    g_syncLastReq = clientIp + " " + method + " " + path + " -> " + std::to_string(code);
    MobileDebug(("alertapi: " + method + " " + path + " " + std::to_string(code) + " from " + clientIp).c_str());
}

static void SyncAcceptLoop() {
    while (!g_syncStop.load()) {
        fd_set rs;
        FD_ZERO(&rs);
        FD_SET(g_syncSock, &rs);
        timeval tv{ 0, 200000 };
        int sel = select(0, &rs, nullptr, nullptr, &tv);
        if (sel <= 0) continue;
        sockaddr_in addr{};
        int alen = sizeof(addr);
        SOCKET c = accept(g_syncSock, (sockaddr*)&addr, &alen);
        if (c == INVALID_SOCKET) continue;
        char ip[64] = {};
        inet_ntop(AF_INET, &addr.sin_addr, ip, sizeof(ip));
        SyncHandleClient(c, ip);
    }
}

void SyncStop() {
    g_syncStop.store(true);
    if (g_syncSock != INVALID_SOCKET) { closesocket(g_syncSock); g_syncSock = INVALID_SOCKET; }
    if (g_syncThread.joinable()) g_syncThread.join();
}

std::string SyncStart() {
    SyncStop();
    if (!g_syncEnabled) return "未启用";
    if (!g_syncWsa) {
        WSADATA wsa{};
        if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) return "WSAStartup 失败";
        g_syncWsa = true;
    }
    SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s == INVALID_SOCKET) return "创建套接字失败";
    int reuse = 1;
    setsockopt(s, SOL_SOCKET, SO_REUSEADDR, (const char*)&reuse, sizeof(reuse));
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = htons((u_short)g_syncPort);
    std::string ip = g_syncBindIp.empty() ? "127.0.0.1" : g_syncBindIp;
    if (ip == "0.0.0.0" || ip == "*") addr.sin_addr.s_addr = INADDR_ANY;
    else if (inet_pton(AF_INET, ip.c_str(), &addr.sin_addr) != 1) { closesocket(s); return "监听 IP 无效"; }
    if (bind(s, (sockaddr*)&addr, sizeof(addr)) == SOCKET_ERROR) {
        closesocket(s);
        return "端口被占用或权限不足（" + ip + ":" + std::to_string(g_syncPort) + "）";
    }
    if (listen(s, 8) == SOCKET_ERROR) { closesocket(s); return "listen 失败"; }
    g_syncSock = s;
    g_syncStop.store(false);
    g_syncThread = std::thread(SyncAcceptLoop);
    MobileDebug(("alertapi: listening " + ip + ":" + std::to_string(g_syncPort)).c_str());
    return "监听中 " + ip + ":" + std::to_string(g_syncPort);
}

// 取本机第一个非回环 IPv4（用于展示可被其他系统访问的地址）
static std::string SyncLanIp() {
    char host[256] = {};
    if (gethostname(host, sizeof(host)) != 0) return "";
    addrinfo hints{};
    hints.ai_family = AF_INET;
    hints.ai_socktype = SOCK_STREAM;
    addrinfo* res = nullptr;
    if (getaddrinfo(host, nullptr, &hints, &res) != 0 || !res) return "";
    std::string ip;
    for (addrinfo* p = res; p; p = p->ai_next) {
        sockaddr_in* sa = (sockaddr_in*)p->ai_addr;
        char buf[64] = {};
        inet_ntop(AF_INET, &sa->sin_addr, buf, sizeof(buf));
        if (strncmp(buf, "127.", 4) != 0 && strcmp(buf, "0.0.0.0") != 0) { ip = buf; break; }
    }
    freeaddrinfo(res);
    return ip;
}

Json SyncBuildState() {
    Json o = Json::makeObj();
    o.set("enabled", Json::makeBool(g_syncEnabled));
    o.set("ip", Json::makeStr(g_syncBindIp));
    o.set("port", Json::makeNum(g_syncPort));
    o.set("aclMode", Json::makeNum(g_syncAclMode));
    o.set("aclList", Json::makeStr(g_syncAclList));
    o.set("listening", Json::makeBool(g_syncSock != INVALID_SOCKET));
    o.set("lastReq", Json::makeStr(g_syncLastReq));
    o.set("reqCount", Json::makeNum(g_syncReqCount));
    // 给出可直接复制的接口地址（本机外网/内网 IP 优先展示监听 IP）
    std::string lan = SyncLanIp();
    std::string base = g_syncBindIp;
    if (base.empty() || base == "0.0.0.0" || base == "*") base = lan.empty() ? "127.0.0.1" : lan;
    o.set("baseUrl", Json::makeStr("http://" + base + ":" + std::to_string(g_syncPort)));
    o.set("lanIp", Json::makeStr(lan));
    o.set("token", Json::makeStr(g_syncToken));   // 面板展示/复制用
    {
        Json urls = Json::makeArr();
        urls.push(Json::makeStr("http://127.0.0.1:" + std::to_string(g_syncPort)));
        if (!lan.empty()) urls.push(Json::makeStr("http://" + lan + ":" + std::to_string(g_syncPort)));
        o.set("baseUrls", urls);
    }
    return o;
}
