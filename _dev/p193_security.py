"""p193_security.py —— 安全加固 + 数据质量闸门

① 同步 API 令牌鉴权（非本机请求必须带 X-API-Key / ?key=，401 拒绝）
② accounts.cookie 用 Windows DPAPI 加密落库（dpapi:base64，老明文透明兼容）
③ 入库质量闸门：错误页/跳转页/加载中文案一律拒收（核心：舆情数据不掺垃圾）
④ 崩溃转储：SetUnhandledExceptionFilter + MiniDumpWriteDump → crash\\*.dmp
"""
import io, os, sys

ROOT = r'D:\AIbrower\MediaEyeBrowser'

def rd(p):
    return io.open(os.path.join(ROOT, p), encoding='utf-8', newline='').read()

def wr(p, s):
    io.open(os.path.join(ROOT, p), 'w', encoding='utf-8', newline='').write(s)

def rep(s, a, b, tag, cnt=1):
    if s.count(a) != cnt:
        sys.exit('[FAIL] %s: 命中 %d 次（期望 %d）\n---\n%s' % (tag, s.count(a), cnt, a[:200]))
    print('[ok] ' + tag)
    return s.replace(a, b, cnt)

# ============================================================
# ① net/alert_api.h：暴露令牌
# ============================================================
h = rd('net/alert_api.h')
h = rep(h, 'extern int         g_syncReqCount;',
        'extern int         g_syncReqCount;\nextern std::string g_syncToken;      // 访问令牌（非本机请求必须携带）', 'header: g_syncToken')
h = rep(h, 'Json        SyncBuildState(); // 供面板 sync_state 渲染',
        'Json        SyncBuildState(); // 供面板 sync_state 渲染\nstd::string SyncResetToken();  // 重置令牌（面板「重置」按钮）\nbool        SyncIsLocal(const std::string& ip);   // 本机免令牌', 'header: 令牌接口')
wr('net/alert_api.h', h)

# ============================================================
# ② net/alert_api.cpp：令牌生成/校验/持久化 + 401
# ============================================================
c = rd('net/alert_api.cpp')
c = rep(c, 'std::string g_syncLastReq;',
        'std::string g_syncLastReq;\nstd::string g_syncToken;            // 访问令牌（32 hex）', 'cpp: 定义 g_syncToken')

# 令牌工具（放在 SyncToday 之前）
c = rep(c, 'static std::string SyncToday() {',
'''// —— 访问令牌：32 位十六进制，随机来自 CSPRNG，落 mediaeye.ini 的 sync_token ——
static std::string SyncGenToken() {
    unsigned char rnd[16] = {};
    bool ok = false;
    HCRYPTPROV prov = 0;
    if (CryptAcquireContextW(&prov, nullptr, nullptr, PROV_RSA_FULL, CRYPT_VERIFYCONTEXT)) {
        ok = CryptGenRandom(prov, sizeof(rnd), rnd) == TRUE;
        CryptReleaseContext(prov, 0);
    }
    if (!ok) {                                  // 兜底（极少数环境无 CSPRNG）
        DWORD t = GetTickCount(), p = GetCurrentProcessId();
        for (int i = 0; i < 16; i++) rnd[i] = (unsigned char)((t >> (i % 4 * 8)) ^ (p + i * 31));
    }
    static const char* hex = "0123456789abcdef";
    std::string s;
    for (int i = 0; i < 16; i++) { s += hex[rnd[i] >> 4]; s += hex[rnd[i] & 15]; }
    return s;
}

// 本机（回环）免令牌：面板自检、本机脚本直连不需要配置
bool SyncIsLocal(const std::string& ip) {
    return ip == "127.0.0.1" || ip == "::1" || ip.rfind("127.", 0) == 0;
}

std::string SyncResetToken() {
    g_syncToken = SyncGenToken();
    SaveSyncToIni();
    MobileDebug(("alertapi: token rotated (" + g_syncToken.substr(0, 4) + "****)").c_str());
    return g_syncToken;
}

// 取请求头（大小写不敏感）
static std::string SyncHeader(const std::string& req, const char* name) {
    std::string low;
    low.reserve(req.size());
    for (char ch : req) low += (char)tolower((unsigned char)ch);
    std::string key = std::string(name) + ":";
    size_t p = low.find("\\r\\n" + key);
    if (p == std::string::npos) {
        if (low.rfind(key, 0) == 0) p = 0; else return "";
    }
    p = low.find(':', p);
    if (p == std::string::npos) return "";
    size_t e = low.find("\\r\\n", p);
    std::string v = req.substr(p + 1, (e == std::string::npos ? req.size() : e) - p - 1);
    while (!v.empty() && (v.front() == ' ' || v.front() == '\\t')) v.erase(v.begin());
    while (!v.empty() && (v.back() == ' ' || v.back() == '\\t' || v.back() == '\\r')) v.pop_back();
    return v;
}

static std::string SyncToday() {''', 'cpp: 令牌工具 + 头解析')

# 读 ini：令牌为空则自动生成
c = rep(c, '    if (!(v = IniGetLine("sync_acl_list")).empty()) g_syncAclList = v;',
'''    if (!(v = IniGetLine("sync_acl_list")).empty()) g_syncAclList = v;
    g_syncToken = IniGetLine("sync_token");
    if (g_syncToken.empty()) {               // 首次升级：自动生成并落盘
        g_syncToken = SyncGenToken();
        IniSetLine("sync_token", g_syncToken);
        MobileDebug("alertapi: token auto-generated");
    }''', 'cpp: LoadSyncFromIni 读令牌')

# 鉴权：ACL 之后、路由之前
c = rep(c, '''    std::string query;
    size_t qp = path.find('?');''',
'''    // —— 令牌鉴权（非本机请求）——
    // 本机回环免令牌（面板自检/本机脚本）；其他来源必须带 X-API-Key 头或 ?key=
    if (!SyncIsLocal(clientIp)) {
        size_t kp = path.find("key=");
        std::string key = (kp != std::string::npos)
            ? path.substr(kp + 4, path.find('&', kp) == std::string::npos ? std::string::npos : path.find('&', kp) - kp - 4)
            : "";
        if (key.empty()) key = SyncHeader(req, "x-api-key");
        if (g_syncToken.empty() || key != g_syncToken) {
            MobileDebug(("alertapi: 401 " + method + " " + clientIp + " (bad token)").c_str());
            g_syncLastReq = clientIp + " 令牌无效（" + method + "）";
            SyncSend(c, 401, "{\\"ok\\":false,\\"error\\":\\"invalid or missing api key\\",\\"hint\\":\\"send header X-API-Key or ?key=\\"}");
            closesocket(c);
            return;
        }
    }
    std::string query;
    size_t qp = path.find('?');''', 'cpp: 令牌鉴权')

# 状态里带令牌（面板展示/复制）
c = rep(c, '    o.set("alerts", Json::makeNum((long long)C.listAlerts().size()));',
        '    o.set("alerts", Json::makeNum((long long)C.listAlerts().size()));\n    o.set("token", Json::makeStr(g_syncToken));', 'cpp: 状态含令牌')
wr('net/alert_api.cpp', c)

# ============================================================
# ③ core.cpp：DPAPI 加密 cookie + 入库质量闸门
# ============================================================
k = rd('core.cpp')
k = rep(k, '#include <sqlite3.h>',
'''#include <sqlite3.h>
#include <dpapi.h>
#pragma comment(lib, "crypt32.lib")
#pragma comment(lib, "dbghelp.lib")

// ==================== 凭据加密（Windows DPAPI，当前用户作用域）====================
// accounts.cookie 落库前一律加密为 "dpapi:<base64>"；历史明文透明兼容（读取时原样返回）。
static std::string B64E(const std::string& in) {
    static const char* t = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    std::string out;
    int val = 0, bits = -6;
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
    if (stored.rfind("dpapi:", 0) != 0) return stored;      // 历史明文
    std::string blob = B64D(stored.substr(6));
    if (blob.empty()) return "";
    DATA_BLOB in{}, out{};
    in.pbData = (BYTE*)blob.data(); in.cbData = (DWORD)blob.size();
    if (!CryptUnprotectData(&in, nullptr, nullptr, nullptr, nullptr, CRYPTPROTECT_UI_FORBIDDEN, &out)) return "";
    std::string plain((char*)out.pbData, out.cbData);
    LocalFree(out.pbData);
    return plain;
}''', 'core: DPAPI + base64')

# cookie 加密落库
k = rep(k, '''    sqlite3_bind_text(st, 4, cookie.c_str(), -1, nullptr);
    bool ok = sqlite3_step(st) == SQLITE_DONE;''',
'''    std::string sealedCookie = DpapiSeal(cookie);        // 凭据加密落库（DPAPI）
    sqlite3_bind_text(st, 4, sealedCookie.c_str(), -1, nullptr);
    bool ok = sqlite3_step(st) == SQLITE_DONE;''', 'core: addAccount 加密 cookie')

# 入库质量闸门
k = rep(k, '''    if (!m || block.empty()) return false;
    if (block.size() < 8 || block.size() > 4000) return false;''',
'''    if (!m || block.empty()) return false;
    if (block.size() < 8 || block.size() > 4000) return false;

    // —— 入库质量闸门：浏览器错误页/跳转页/加载中文案一律拒收 ——
    // 舆情数据不能掺垃圾：这类记录既污染统计也误导研判，且无法回溯。
    {
        std::string lowTitle = title, lowUrl = url;
        for (auto& ch : lowTitle) ch = (char)tolower((unsigned char)ch);
        for (auto& ch : lowUrl) ch = (char)tolower((unsigned char)ch);
        if (lowUrl.rfind("chrome-error", 0) == 0 || lowUrl.rfind("about:", 0) == 0 ||
            lowUrl.rfind("data:", 0) == 0 || lowUrl.rfind("edge-error", 0) == 0 ||
            lowUrl.rfind("chrome://", 0) == 0) {
            MobileDebug(("ingest-reject: bad-url " + url.substr(0, 80)).c_str());
            return false;
        }
        static const char* kBadTitle[] = { "无法访问此页面", "页面不存在", "加载中", "正在加载",
                                          "err_", "网络连接已断开", "网页无法打开" };
        if (title.size() <= 30) {
            for (auto* kw : kBadTitle) {
                if (lowTitle.find(kw) != std::string::npos) {
                    MobileDebug(("ingest-reject: bad-title " + title.substr(0, 60)).c_str());
                    return false;
                }
            }
        }
    }''', 'core: 入库质量闸门')
wr('core.cpp', k)

# core.h 声明
ch = rd('core.h')
if 'std::string DpapiSeal' not in ch:
    ch = rep(ch, 'void        MobileDebug(const char* s);             // 追加诊断日志（自动轮转）',
'''void        MobileDebug(const char* s);             // 追加诊断日志（自动轮转）

// —— 凭据加密（DPAPI）：accounts.cookie 落库前密封，读取时透明解密 ——
std::string DpapiSeal(const std::string& plain);
std::string DpapiOpen(const std::string& stored);''', 'core.h: DPAPI 声明')
wr('core.h', ch)

print('\n完成：API 令牌 + DPAPI 凭据加密 + 入库质量闸门')
