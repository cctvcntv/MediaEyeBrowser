"""p193b_security.py —— 续做：令牌（cpp）+ DPAPI + 入库质量闸门 + 崩溃转储"""
import io, os, sys
ROOT = r'D:\AIbrower\MediaEyeBrowser'
def rd(p): return io.open(os.path.join(ROOT, p), encoding='utf-8', newline='').read()
def wr(p, s): io.open(os.path.join(ROOT, p), 'w', encoding='utf-8', newline='').write(s)
def rep(s, a, b, tag, cnt=1):
    if s.count(a) != cnt:
        sys.exit('[FAIL] %s: 命中 %d（期望 %d）' % (tag, s.count(a), cnt))
    print('[ok] ' + tag); return s.replace(a, b, cnt)

# ---------- net/alert_api.cpp ----------
c = rd('net/alert_api.cpp')
if 'std::string g_syncToken;' not in c:
    c = rep(c, 'std::string g_syncLastReq;',
            'std::string g_syncLastReq;\nstd::string g_syncToken;            // 访问令牌（32 hex，非本机请求必须携带）', 'cpp: 定义 g_syncToken')
if 'SyncGenToken' not in c:
    c = rep(c, 'static std::string SyncToday() {',
'''// —— 访问令牌：32 位十六进制，来自 CSPRNG；落 mediaeye.ini 的 sync_token ——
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
    size_t p = low.find(std::string("\\r\\n") + key);
    if (p == std::string::npos) return "";
    p = low.find(':', p);
    if (p == std::string::npos) return "";
    size_t e = low.find("\\r\\n", p);
    std::string v = req.substr(p + 1, (e == std::string::npos ? req.size() : e) - p - 1);
    while (!v.empty() && (v.front() == ' ' || v.front() == '\\t')) v.erase(v.begin());
    while (!v.empty() && (v.back() == ' ' || v.back() == '\\t' || v.back() == '\\r')) v.pop_back();
    return v;
}

static std::string SyncToday() {''', 'cpp: 令牌工具 + 头解析')
if 'g_syncToken = IniGetLine("sync_token")' not in c:
    c = rep(c, '    if (!(v = IniGetLine("sync_acl_list")).empty()) g_syncAclList = v;',
'''    if (!(v = IniGetLine("sync_acl_list")).empty()) g_syncAclList = v;
    g_syncToken = IniGetLine("sync_token");
    if (g_syncToken.empty()) {                 // 首次启用/升级：自动生成并落盘
        g_syncToken = SyncGenToken();
        IniSetLine("sync_token", g_syncToken);
    }''', 'cpp: 读取/自动生成令牌')
if 'alertapi: 401' not in c:
    c = rep(c, '''    std::string query;
    size_t qp = path.find('?');''',
'''    // —— 令牌鉴权：非本机请求必须带 X-API-Key 头或 ?key= ——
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
            SyncSend(c, 401, "{\\"ok\\":false,\\"error\\":\\"invalid or missing api key\\",\\"hint\\":\\"header X-API-Key 或 ?key=\\"}");
            closesocket(c);
            return;
        }
    }
    std::string query;
    size_t qp = path.find('?');''', 'cpp: 令牌鉴权')
if 'o.set("token"' not in c:
    c = rep(c, '    o.set("lanIp", Json::makeStr(lan));',
            '    o.set("lanIp", Json::makeStr(lan));\n    o.set("token", Json::makeStr(g_syncToken));   // 面板展示/复制用', 'cpp: 状态含令牌')
wr('net/alert_api.cpp', c)

# ---------- core.cpp：DPAPI + 质量闸门 ----------
k = rd('core.cpp')
if 'DpapiSeal' not in k:
    k = rep(k, '#include <sqlite3.h>',
'''#include <sqlite3.h>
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
}''', 'core: DPAPI + base64')
if 'sealedCookie' not in k:
    k = rep(k, '''    sqlite3_bind_text(st, 4, cookie.c_str(), -1, nullptr);''',
'''    std::string sealedCookie = DpapiSeal(cookie);       // 凭据加密落库（DPAPI）
    sqlite3_bind_text(st, 4, sealedCookie.c_str(), -1, nullptr);''', 'core: addAccount 加密 cookie')
if 'ingest-reject' not in k:
    k = rep(k, '''    if (!m || block.empty()) return false;
    if (block.size() < 8 || block.size() > 4000) return false;''',
'''    if (!m || block.empty()) return false;
    if (block.size() < 8 || block.size() > 4000) return false;

    // —— 入库质量闸门：错误页/跳转页/加载中文案一律拒收（舆情数据不掺垃圾）——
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

# ---------- core.h ----------
ch = rd('core.h')
if 'DpapiSeal' not in ch:
    ch = rep(ch, 'void        MobileDebug(const char* s);             // 追加诊断日志（自动轮转）',
'''void        MobileDebug(const char* s);             // 追加诊断日志（自动轮转）

// —— 凭据加密（DPAPI）：accounts.cookie 落库前密封，读取时透明解密 ——
std::string DpapiSeal(const std::string& plain);
std::string DpapiOpen(const std::string& stored);''', 'core.h: DPAPI 声明')
wr('core.h', ch)

# ---------- main.cpp：崩溃转储 + 重置令牌命令 ----------
m = rd('main.cpp')
if 'MebCrashHandler' not in m:
    m = rep(m, '
void MobileDebug(const char* s) {',
'''// ================= 崩溃转储（MiniDump，便于事后定位）=================
#include <dbghelp.h>
#pragma comment(lib, "dbghelp.lib")
static LONG WINAPI MebCrashHandler(EXCEPTION_POINTERS* ep) {
    CreateDirectoryW(L"crash", nullptr);
    SYSTEMTIME st{}; GetLocalTime(&st);
    wchar_t name[80] = {};
    _snwprintf_s(name, _TRUNCATE, L"crash\\\\crash_%04d%02d%02d_%02d%02d%02d.dmp",
                 st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    HANDLE hf = CreateFileW(name, GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (hf != INVALID_HANDLE_VALUE) {
        MINIDUMP_EXCEPTION_INFORMATION ei{};
        ei.ThreadId = GetCurrentThreadId();
        ei.ExceptionPointers = ep;
        ei.ClientPointers = FALSE;
        MiniDumpWriteDump(GetCurrentProcess(), GetCurrentProcessId(), hf,
                          (MINIDUMP_TYPE)(MiniDumpWithDataSegs | MiniDumpWithHandleData),
                          ep ? &ei : nullptr, nullptr, nullptr);
        CloseHandle(hf);
    }
    MobileDebug("CRASH: unhandled exception, dump -> crash\\\\");
    return EXCEPTION_EXECUTE_HANDLER;
}


void MobileDebug(const char* s) {''', 'main: MiniDump 崩溃转储')
if 'SetUnhandledExceptionFilter(MebCrashHandler)' not in m:
    m = rep(m, '        LoadSyncFromIni();               // 预警同步 API（IP/端口/白黑名单）',
'''        SetUnhandledExceptionFilter(MebCrashHandler);   // 崩溃转储（crash\\*.dmp）
        LoadSyncFromIni();               // 预警同步 API（IP/端口/白黑名单）''', 'main: 安装崩溃处理器')
if 'cmd == "sync_token_reset"' not in m:
    m = rep(m, '    } else if (cmd == "sync_get") {',
'''    } else if (cmd == "sync_token_reset") {
        SyncResetToken();
        Json st = SyncBuildState();
        st.set("msg", Json::makeStr("令牌已重置，其他系统需更新 X-API-Key"));
        SendPanel("sync_state", st);
    } else if (cmd == "sync_get") {''', 'main: 重置令牌命令')
wr('main.cpp', m)
print('\n完成')
