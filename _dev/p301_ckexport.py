# -*- coding: utf-8 -*-
"""p301: 账号中心「导出 Cookie」——把各平台 Cookie 全部写到桌面 cookie 目录
- 新命令：acc_export_cookies（可选 params.dir；默认 桌面\\cookie）
- 用 WebView2 CookieManager 读取（含 HttpOnly），按平台写：
    <platform>.txt   Netscape cookies.txt（curl / yt-dlp / requests 可直接用）
    <platform>.json  {platform, url, exported, cookie:"k=v; ...", cookies:[...]}
    _index.json      每个平台导出条数（不含 cookie 值）
- 账号中心页面新增按钮「⤓ 导出 Cookie」
"""
import io, sys

MAIN = r"D:\AIbrower\MediaEyeBrowser\main.cpp"
PNL = r"D:\AIbrower\MediaEyeBrowser\panel\panel.html"
done = []


def patch(path, edits):
    s = io.open(path, encoding="utf-8", newline="").read()
    for tag, old, new, cnt in edits:
        n = s.count(old)
        if n != cnt:
            print("[FAIL] %s/%s 期望 %d 实际 %d\n  %r" % (path.split("\\")[-1], tag, cnt, n, old[:130]))
            sys.exit(1)
        s = s.replace(old, new, cnt)
        done.append(tag)
    io.open(path, "w", encoding="utf-8", newline="").write(s)


CODE = r'''
// ===================== 账号中心：导出各平台 Cookie =====================
// 数据来源：WebView2 CookieManager（按平台首页 URL 取匹配 Cookie，含 HttpOnly），
// 输出：<dir>\<platform>.txt（Netscape cookies.txt）+ <platform>.json + _index.json
static std::wstring CkDesktopDir() {
    wchar_t buf[MAX_PATH] = {};
    if (SUCCEEDED(SHGetFolderPathW(nullptr, CSIDL_DESKTOPDIRECTORY, nullptr, 0, buf))) return buf;
    return AppDir();
}
static std::string CkCleanField(const std::string& v) {
    std::string o;
    o.reserve(v.size());
    for (char c : v) { if (c == '\r' || c == '\n' || c == '\t') o += ' '; else o += c; }
    return o;
}
static bool CkWriteAll(const std::wstring& path, const std::string& data) {
    FILE* f = nullptr;
    if (_wfopen_s(&f, path.c_str(), L"wb") != 0 || !f) return false;
    fwrite(data.data(), 1, data.size(), f);
    fclose(f);
    return true;
}

struct CkExpCookie { std::string name, value, domain, path; bool secure, httpOnly; long long expires; };
static std::vector<CkExpCookie> g_ckCookies;
static std::vector<std::pair<std::string, std::string>> g_ckQueue;   // (platform, home)
static size_t g_ckPos = 0;
static std::wstring g_ckOutDir;
static ComPtr<ICoreWebView2> g_ckWvKeep;
static ComPtr<ICoreWebView2_12> g_ckWv12;
static ComPtr<ICoreWebView2CookieManager> g_ckCm;
static std::string g_ckIndexJson;
static int g_ckOkPlats = 0, g_ckTotalCookies = 0;

static void CkExpReport(bool ok, const std::string& msg) {
    Json d = Json::makeObj();
    d.set("ok", Json::makeBool(ok));
    d.set("msg", Json::makeStr(msg));
    d.set("dir", Json::makeStr(u16to8(g_ckOutDir)));
    PanelSendJson("acc_export", d.dump());
    ToastMsg(msg);
}

static void CkExpNext();

static void CkExpCollect(std::vector<CkExpCookie>& out) {
    // 排序：同一域下按 name 稳定输出
    std::sort(out.begin(), out.end(), [](const CkExpCookie& a, const CkExpCookie& b) {
        if (a.domain != b.domain) return a.domain < b.domain;
        return a.name < b.name;
    });
}

static void CkExpWritePlatform(const std::string& plat, const std::string& home, std::vector<CkExpCookie>& cks) {
    CkExpCollect(cks);
    // Netscape cookies.txt
    std::string ns = "# Netscape HTTP Cookie File\n# 由 MediaEyeBrowser 账号中心导出（含 HttpOnly）\n";
    std::string hdr;   // Cookie 请求头形式
    Json arr = Json::makeArr();
    for (auto& c : cks) {
        bool sub = !c.domain.empty() && c.domain[0] == '.';
        ns += c.domain + "\t" + (sub ? "TRUE" : "FALSE") + "\t" + (c.path.empty() ? "/" : c.path) + "\t" +
              (c.secure ? "TRUE" : "FALSE") + "\t" + std::to_string(c.expires) + "\t" + CkCleanField(c.name) +
              "\t" + CkCleanField(c.value) + "\n";
        if (!hdr.empty()) hdr += "; ";
        hdr += c.name + "=" + c.value;
        Json o = Json::makeObj();
        o.set("name", Json::makeStr(c.name));
        o.set("value", Json::makeStr(c.value));
        o.set("domain", Json::makeStr(c.domain));
        o.set("path", Json::makeStr(c.path));
        o.set("secure", Json::makeBool(c.secure));
        o.set("httpOnly", Json::makeBool(c.httpOnly));
        o.set("expires", Json::makeNum((double)c.expires));
        arr.push(o);
    }
    std::wstring base = g_ckOutDir + L"\\" + u8to16(plat);
    CkWriteAll(base + L".txt", ns);
    Json j = Json::makeObj();
    j.set("platform", Json::makeStr(plat));
    j.set("url", Json::makeStr(home));
    SYSTEMTIME st; GetLocalTime(&st);
    char ts[32];
    sprintf_s(ts, "%04d-%02d-%02d %02d:%02d:%02d", st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    j.set("exported", Json::makeStr(ts));
    j.set("count", Json::makeNum((double)cks.size()));
    j.set("cookie", Json::makeStr(hdr));
    j.set("cookies", Json::make(arr.dump()));
    CkWriteAll(base + L".json", j.dump());
    if (!g_ckIndexJson.empty()) g_ckIndexJson += ",\n";
    g_ckIndexJson += "  {\"platform\":\"" + plat + "\",\"count\":" + std::to_string(cks.size()) +
                     ",\"file\":\"" + plat + ".txt\"}";
    if (!cks.empty()) g_ckOkPlats++;
    g_ckTotalCookies += (int)cks.size();
}

static void CkExpNext() {
    if (g_ckPos >= g_ckQueue.size()) {
        // 收尾：写索引
        std::string idx = "{\n \"exported\": true,\n \"platforms\": [\n" + g_ckIndexJson + "\n ]\n}\n";
        CkWriteAll(g_ckOutDir + L"\\_index.json", idx);
        std::string msg = "已导出 " + std::to_string(g_ckOkPlats) + " 个平台的 Cookie（共 " +
                          std::to_string(g_ckTotalCookies) + " 条）→ " + u16to8(g_ckOutDir);
        CkExpReport(g_ckOkPlats > 0, msg);
        g_ckWv12.Reset(); g_ckCm.Reset(); g_ckWvKeep.Reset();
        return;
    }
    auto item = g_ckQueue[g_ckPos++];
    std::string plat = item.first, home = item.second;
    ComPtr<ICoreWebView2CookieManager> cm = g_ckCm;
    cm->GetCookies(u8to16(home).c_str(),
        Make<CookieHandler>([plat, home, cm](ICoreWebView2CookieList* list) {
            std::vector<CkExpCookie> cks;
            if (list) {
                UINT n = 0;
                list->get_Count(&n);
                for (UINT i = 0; i < n; i++) {
                    ComPtr<ICoreWebView2Cookie> ck;
                    if (FAILED(list->GetValueAtIndex(i, &ck)) || !ck) continue;
                    CkExpCookie c{};
                    LPWSTR nm = nullptr, val = nullptr, dom = nullptr, pth = nullptr;
                    ck->get_Name(&nm); ck->get_Value(&val); ck->get_Domain(&dom); ck->get_Path(&pth);
                    c.name = nm ? u16to8(nm) : "";
                    c.value = val ? u16to8(val) : "";
                    c.domain = dom ? u16to8(dom) : "";
                    c.path = pth ? u16to8(pth) : "/";
                    if (nm) CoTaskMemFree(nm);
                    if (val) CoTaskMemFree(val);
                    if (dom) CoTaskMemFree(dom);
                    if (pth) CoTaskMemFree(pth);
                    BOOL sec = FALSE, ho = FALSE, ses = FALSE;
                    ck->get_IsSecure(&sec); ck->get_IsHttpOnly(&ho); ck->get_IsSession(&ses);
                    c.secure = sec != FALSE;
                    c.httpOnly = ho != FALSE;
                    double exp = 0;
                    ck->get_Expires(&exp);
                    long long e = 0;
                    if (!ses && exp > 0) {
                        // WebView2 返回 1601 纪元（与 Chromium 一致）；转成 Unix 秒
                        e = (long long)(exp > 11644473600.0 * 2 ? (exp - 11644473600.0) : exp);
                    }
                    c.expires = e;
                    cks.push_back(c);
                }
            }
            if (!cks.empty()) CkExpWritePlatform(plat, home, cks);
            CkExpNext();
        }));
}

static void AccExportCookies(const std::string& dirArg) {
    auto& C = AppCore::inst();
    ICoreWebView2* wv = nullptr;
    for (auto& t : g_tabs) if (t.webview) { wv = t.webview.Get(); break; }
    if (!wv && g_panelWebview) wv = g_panelWebview.Get();
    if (!wv) { CkExpReport(false, "导出失败：当前没有可用的 WebView2 实例（请先打开任意标签或工作台）"); return; }
    ComPtr<ICoreWebView2_12> wv12;
    if (FAILED(wv->QueryInterface(__uuidof(ICoreWebView2_12), (void**)&wv12)) || !wv12) {
        CkExpReport(false, "导出失败：WebView2 版本不支持 CookieManager");
        return;
    }
    ComPtr<ICoreWebView2CookieManager> cm;
    if (FAILED(wv12->get_CookieManager(&cm)) || !cm) { CkExpReport(false, "导出失败：取不到 CookieManager"); return; }

    g_ckOutDir = dirArg.empty() ? (CkDesktopDir() + L"\\cookie") : u8to16(dirArg);
    CreateDirectoryW(CkDesktopDir().c_str(), nullptr);
    CreateDirectoryW(g_ckOutDir.c_str(), nullptr);
    if (::GetFileAttributesW(g_ckOutDir.c_str()) == INVALID_FILE_ATTRIBUTES) {
        CkExpReport(false, "导出失败：无法创建目录 " + u16to8(g_ckOutDir));
        return;
    }
    g_ckQueue.clear(); g_ckPos = 0; g_ckIndexJson.clear(); g_ckOkPlats = 0; g_ckTotalCookies = 0;
    for (auto& a : C.listAccounts()) {
        if (a.platform.empty()) continue;
        std::string home = platformHomeUrl(a.platform);
        if (home.empty()) continue;
        bool dup = false;
        for (auto& q : g_ckQueue) if (q.first == a.platform) { dup = true; break; }
        if (!dup) g_ckQueue.push_back(std::make_pair(a.platform, home));
    }
    if (g_ckQueue.empty()) { CkExpReport(false, "导出失败：账号中心没有可导出的平台"); return; }
    g_ckWvKeep = wv; g_ckWv12 = wv12; g_ckCm = cm;
    CkExpNext();
}

'''

patch(MAIN, [
    ("1 模块",
     'static void DetectLogin(ICoreWebView2* wv, const std::string& platform, const std::string& url) {',
     CODE + 'static void DetectLogin(ICoreWebView2* wv, const std::string& platform, const std::string& url) {', 1),

    ("2 命令",
     '    } else if (cmd == "acc_open") {',
     '''    } else if (cmd == "acc_export_cookies") {
        AccExportCookies(P("dir"));
    } else if (cmd == "acc_open") {''', 1),
])

patch(PNL, [
    ("3 按钮",
     '<button type="button" class="ghost" id="btnChromeSync">⇄ 同步 Chrome 登录态</button>',
     '<button type="button" class="ghost" id="btnChromeSync">⇄ 同步 Chrome 登录态</button>\n'
     '        <button type="button" class="ghost" id="btnCkExport" title="把各平台 Cookie 导出到 桌面\\cookie（Netscape cookies.txt + JSON）">⤓ 导出 Cookie</button>', 1),
])

# 4) 前端绑定
s = io.open(PNL, encoding="utf-8", newline="").read()
anchor = "$('#btnChromeSync').onclick = () => {"
assert s.count(anchor) == 1
add = """$('#btnCkExport') && ($('#btnCkExport').onclick = () => {
    const b = $('#btnCkExport'); b.disabled = true; b.textContent = '⤓ 导出中…';
    call('acc_export_cookies', {});
    setTimeout(() => { b.disabled = false; b.textContent = '⤓ 导出 Cookie'; }, 12000);
  });
"""
s = s.replace(anchor, add + anchor, 1)
io.open(PNL, "w", encoding="utf-8", newline="").write(s)
done.append("4 前端绑定")

# 5) 结果消息提示
s = io.open(PNL, encoding="utf-8", newline="").read()
a = "  if (d.type === 'acc_sync') {"
assert s.count(a) == 1
s = s.replace(a, """  if (d.type === 'acc_export') {
    const x = d.data || {};
    showToast(x.msg || (x.ok ? 'Cookie 已导出' : '导出失败'));
    const el = $('#accMsg'); if (el) el.textContent = x.msg || '';
  }
""" + a, 1)
io.open(PNL, "w", encoding="utf-8", newline="").write(s)
done.append("5 消息提示")

patch(MAIN, [
    ("6 缓存版本", 'panel.html?v=20261205a', 'panel.html?v=20261205b', 1),
])
print("[OK] 应用 %d 处: %s" % (len(done), ", ".join(done)))
