# -*- coding: utf-8 -*-
# p8: 仿移动端 + 启动最大化（main.cpp）
p = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
m = open(p, encoding='utf-8').read()
def rep(old, new, tag):
    global m
    assert m.count(old) == 1, 'anchor x%d: %s' % (m.count(old), tag)
    m = m.replace(old, new)
    print('ok:', tag)

# 1) 控件 ID
rep('#define ID_ALERT_JUDGE 6094     // 预警区标题行右侧「AI研判」勾选（g_aiJudge：入库预警先研判）',
    '#define ID_ALERT_JUDGE 6094     // 预警区标题行右侧「AI研判」勾选（g_aiJudge：入库预警先研判）\n#define ID_MOBILE_EMU 6096      // 右栏浏览控制行「仿移动端」勾选（g_mobileMode：UA/视口/触摸/指纹伪装）',
    '1 id define')

# 2) 全局
rep('static std::string g_defaultTabUrl;     // default new-tab url (empty=blank)',
    '''static std::string g_defaultTabUrl;     // default new-tab url (empty=blank)
// ---- 仿移动端（移动仿真：UA / 视口 / 触摸 / 平台与 Apple API / WebGL 指纹） ----
static bool g_mobileMode = false;      // ini mobile_emu
static std::wstring g_uaDesktop;       // 启动后首次捕获的桌面 UA（关闭仿真时还原）
static const wchar_t* kMobileUA =
    L"Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1";''',
    '2 globals')

# 3) BrowserTab 字段（脚本 id）
rep('''    Gdiplus::Image* fav = nullptr;    // 网站 favicon（导航完成异步获取）
    ComPtr<ICoreWebView2Controller> controller;
    ComPtr<ICoreWebView2> webview;
};''',
    '''    Gdiplus::Image* fav = nullptr;    // 网站 favicon（导航完成异步获取）
    ComPtr<ICoreWebView2Controller> controller;
    ComPtr<ICoreWebView2> webview;
    WCHAR mobileScriptId[64] = L"";   // 仿移动端 doc-start 注入脚本 id（空=未注册）
};''',
    '3 struct field')

# 4) DocScriptHandler 类（注入完成回调，取脚本 id 以便移除）
rep('class MsgHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,',
    '''class DocScriptHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                              ICoreWebView2AddScriptToExecuteOnDocumentCreatedCompletedHandler> {
    std::function<void(HRESULT, LPCWSTR)> f;
public:
    explicit DocScriptHandler(std::function<void(HRESULT, LPCWSTR)> fn) : f(std::move(fn)) {}
    HRESULT STDMETHODCALLTYPE Invoke(HRESULT r, LPCWSTR id) override { f(r, id); return S_OK; }
};
class MsgHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,''',
    '4 docscript class')

# 5) 前向声明（CreateTab 之前）
rep('static void CreateTab(const std::wstring& url, const std::string& platform = "", int bmId = 0) {',
    '''static void ApplyMobileEmu(ICoreWebView2* wv, bool on);
static void SetMobileMode(bool on);
static void SaveMobileCfgToIni();
static void LoadMobileCfgFromIni();
static void CreateTab(const std::wstring& url, const std::string& platform = "", int bmId = 0) {''',
    '5 fwd decls')

# 6) CreateTab：首次导航前应用仿真
rep('                t.webview->Navigate(t.url.c_str());',
    '''                ApplyMobileEmu(t.webview.Get(), g_mobileMode);  // 仿移动端（UA/视口/触摸/注入脚本）
                t.webview->Navigate(t.url.c_str());''',
    '6 createtab apply')

# 7) 自绘：仿移动端勾选按钮（右栏浏览控制行，风格同 AI研判 勾选）
rep('    if (id == ID_ALERT_CAP) {',
    '''    if (id == ID_MOBILE_EMU) {
        // 「仿移动端」：移动仿真总开关（iPhone Safari UA + 手机视口 + 触摸 + 指纹伪装）
        bool on = g_mobileMode;
        bool pressed = (ds->itemState & ODS_SELECTED) != 0;
        int hoverProg = 0;
        auto ha = g_hoverAnim.find(ds->hwndItem);
        if (ha != g_hoverAnim.end()) hoverProg = ha->second;
        {
            COLORREF bg = pressed ? BlendCol(g_chromeActive, g_chromeAcc, 16)
                                  : BlendCol(g_chromeActive, g_chromeTextOn, 7 * hoverProg / 100);
            HRGN hr = CreateRoundRectRgn(r.left + 2, r.top + 3, r.right - 2, r.bottom - 3, 6, 6);
            HBRUSH bb = CreateSolidBrush(bg);
            FillRgn(dc, hr, bb);
            DeleteObject(bb);
            DeleteObject(hr);
        }
        int cb = 14, cy = (r.top + r.bottom) / 2 - cb / 2, cx = r.left + 9;
        HBRUSH fb = CreateSolidBrush(on ? RGB(255, 255, 255) : g_chromeActive);
        HPEN fp = CreatePen(PS_SOLID, 1, on ? RGB(80, 170, 100) : g_chromeIcon);
        HGDIOBJ oo = SelectObject(dc, fp);
        HGDIOBJ ob = SelectObject(dc, fb);
        RoundRect(dc, cx, cy, cx + cb, cy + cb, 4, 4);
        if (on) {
            HPEN gp = CreatePen(PS_SOLID, 2, RGB(80, 170, 100));
            SelectObject(dc, gp);
            POINT pts[3] = { { cx + 3, cy + 7 }, { cx + 6, cy + 10 }, { cx + 11, cy + 3 } };
            Polyline(dc, pts, 3);
            DeleteObject(gp);
        }
        SelectObject(dc, oo);
        SelectObject(dc, ob);
        DeleteObject(fp);
        DeleteObject(fb);
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, on ? g_chromeTextOn : g_chromeIcon);
        HFONT of = (HFONT)SelectObject(dc, GetFontBar());
        RECT tr = { r.left + 29, r.top + 1, r.right - 4, r.bottom - 1 };
        DrawTextW(dc, L"仿移动端", -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        SelectObject(dc, of);
        return true;
    }
    if (id == ID_ALERT_CAP) {''',
    '7 owner draw')

# 8) 右栏控件创建（模式按钮右侧第二控件位 218,4）
rep('''        SendMessageW(bm, WM_SETFONT, (WPARAM)GetStockObject(DEFAULT_GUI_FONT), TRUE);
        HWND rt = CreateWindowW(L"BUTTON", L"» 实时信息流", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,''',
    '''        SendMessageW(bm, WM_SETFONT, (WPARAM)GetStockObject(DEFAULT_GUI_FONT), TRUE);
        // 「仿移动端」勾选（模式按钮右侧；与工作台自动浏览卡同开关）
        HWND mb = CreateWindowW(L"BUTTON", L"仿移动端", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                218, 4, 80, 26, g_rightHost, (HMENU)(INT_PTR)ID_MOBILE_EMU, nullptr, nullptr);
        SendMessageW(mb, WM_SETFONT, (WPARAM)GetStockObject(DEFAULT_GUI_FONT), TRUE);
        EnableHover(mb);
        HWND rt = CreateWindowW(L"BUTTON", L"» 实时信息流", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,''',
    '8 right ctrl')

# 9) WM_COMMAND 切换
rep('''        if (id == ID_BM_MANAGE) {''',
    '''        if (id == ID_MOBILE_EMU) {
            // 「仿移动端」：切换移动仿真（UA/视口/触摸/指纹）并同步工作台卡
            SetMobileMode(!g_mobileMode);
            return 0;
        }
        if (id == ID_BM_MANAGE) {''',
    '9 wm command')

# 10) BuildState：bp 增加 mobile（面板复选框回显）
rep('    bpj.set("store", Json::makeBool(C.storePosts));',
    '    bpj.set("store", Json::makeBool(C.storePosts));\n    bpj.set("mobile", Json::makeBool(g_mobileMode));',
    '10 buildstate')

# 11) 面板命令 mobile_set
rep('    } else if (cmd == "notify_set") {',
    '''    } else if (cmd == "mobile_set") {
        // 仿移动端开关（工作台自动浏览卡 → C++ 全局 + 已开标签即时生效）
        std::string on = P("on");
        if (!on.empty()) SetMobileMode(on == "1");
        PushState();
    } else if (cmd == "notify_set") {''',
    '11 cmd mobile_set')

# 12) 启动加载
rep('        LoadAlertCfgFromIni();           // 恢复预警推送设置',
    '        LoadAlertCfgFromIni();           // 恢复预警推送设置\n        LoadMobileCfgFromIni();           // 恢复仿移动端设置',
    '12 startup load')

# 13) 启动最大化
rep('    ShowWindow(g_hwnd, nCmdShow);',
    '    (void)nCmdShow;\n    ShowWindow(g_hwnd, SW_MAXIMIZE);   // 启动即最大化（产品要求）',
    '13 maximized')

# 14) 核心实现（RunCdp 之后追加）
rep('''    wv5->CallDevToolsProtocolMethod(method.c_str(), params.c_str(),
        Make<CDPMethodHandler>(std::move(cb)).Get());
}''',
    '''    wv5->CallDevToolsProtocolMethod(method.c_str(), params.c_str(),
        Make<CDPMethodHandler>(std::move(cb)).Get());
}

// ================= 仿移动端（移动仿真） =================
// 运行期调试日志（mobile_debug.log；ASCII）
static void MobileDebug(const char* s) {
    FILE* f = nullptr;
    if (_wfopen_s(&f, L"mobile_debug.log", L"ab") == 0 && f) {
        fwrite(s, 1, strlen(s), f);
        fwrite("\\n", 1, 1, f);
        fclose(f);
    }
}
static BrowserTab* TabOfWebview(ICoreWebView2* wv) {
    for (auto& t : g_tabs) if (t.webview.Get() == wv) return &t;
    return nullptr;
}
// doc-start 注入脚本（ASCII）：按当前 UA 是否移动端自决定伪装与否（UA 由 CDP 在导航前改写）
static const wchar_t* kMobileSpoofJs =
    L"(()=>{let on=false;try{on=/iPhone|iPad|Android/i.test(navigator.userAgent);}catch(e){}"
    L"const D=(o,p,v)=>{try{Object.defineProperty(o,p,{value:v,configurable:true,writable:true});}catch(e){}};"
    L"if(on){D(navigator,'platform','iPhone');D(navigator,'vendor','Apple Computer, Inc.');"
    L"D(navigator,'maxTouchPoints',5);D(navigator,'hardwareConcurrency',8);D(navigator,'standalone',true);"
    L"try{if(!('ontouchstart' in window)){window.ontouchstart=null;window.ontouchmove=null;window.ontouchend=null;}}catch(e){}"
    L"try{window.ApplePaySession=window.ApplePaySession||{supportsVersion:function(){return true;},"
    L"canMakePayments:function(){return Promise.resolve(true);},openPaymentSetup:function(){return Promise.resolve(true);}};}catch(e){}"
    L"try{const R=WebGLRenderingContext?WebGLRenderingContext.prototype:null;"
    L"if(R&&!R.__meS){R.__meS=1;const gp=R.getParameter;"
    L"R.getParameter=function(p){if(p===37445){return 'Apple Inc.';}if(p===37446){return 'Apple GPU (Apple M2 Pro)';}"
    L"return gp.apply(this,arguments);};"
    L"const ge=R.getExtension;R.getExtension=function(n){const e=ge.apply(this,arguments);"
    L"if(n==='WEBGL_debug_renderer_info'&&!e){return {UNMASKED_VENDOR_WEBGL:37445,UNMASKED_RENDERER_WEBGL:37446};}"
    L"return e;};}}catch(e){}"
    L"}else{try{D(navigator,'platform','Win32');D(navigator,'maxTouchPoints',0);D(navigator,'standalone',false);"
    L"try{delete window.ApplePaySession;}catch(e){}"
    L"try{window.ontouchstart=undefined;window.ontouchmove=undefined;window.ontouchend=undefined;}catch(e){}}catch(e){}}"
    L"return true;})();";
static void MobileRemoveDocScript(ICoreWebView2* wv) {
    BrowserTab* t = TabOfWebview(wv);
    if (!t || t->mobileScriptId[0] == 0) return;
    ComPtr<ICoreWebView2_10> w10;
    if (SUCCEEDED(wv->QueryInterface(IID_PPV_ARGS(&w10))))
        w10->RemoveScriptToExecuteOnDocumentCreated(t->mobileScriptId);
    t->mobileScriptId[0] = 0;
    MobileDebug("mobile: docscript removed");
}
// 应用/还原移动仿真：UA（Settings2）+ CDP 视口/UA元数据/触摸 + doc-start 指纹脚本
static void ApplyMobileEmu(ICoreWebView2* wv, bool on) {
    if (!wv) return;
    ComPtr<ICoreWebView2Settings> s;
    if (SUCCEEDED(wv->get_Settings(&s))) {
        ComPtr<ICoreWebView2Settings2> s2;
        if (SUCCEEDED(s->QueryInterface(IID_PPV_ARGS(&s2)))) {
            if (g_uaDesktop.empty()) {
                LPWSTR ua = nullptr;
                if (SUCCEEDED(s2->get_UserAgent(&ua)) && ua) { g_uaDesktop = ua; CoTaskMemFree(ua); }
                MobileDebug(("mobile: desktopUA len=" + std::to_string(g_uaDesktop.size())).c_str());
            }
            s2->put_UserAgent(on ? kMobileUA : (g_uaDesktop.empty() ? nullptr : g_uaDesktop.c_str()));
            MobileDebug(on ? "mobile: UA->iPhone" : "mobile: UA->desktop");
        }
    }
    if (on) {
        RunCdp(wv, L"Emulation.setDeviceMetricsOverride",
               L"{\\"width\\":390,\\"height\\":844,\\"deviceScaleFactor\\":3,\\"mobile\\":true,\\"screenWidth\\":390,\\"screenHeight\\":844}",
               nullptr);
        RunCdp(wv, L"Emulation.setUserAgentOverride",
               L"{\\"userAgent\\":\\"Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1\\",\\"platform\\":\\"iPhone\\","
               L"\\"userAgentMetadata\\":{\\"platform\\":\\"iPhone\\",\\"platformVersion\\":\\"17.2\\",\\"mobile\\":true,\\"architecture\\":\\"\\",\\"model\\":\\"iPhone\\",\\"bitness\\":\\"\\",\\"uaFullVersion\\":\\"17.2\\"}}",
               nullptr);
        RunCdp(wv, L"Emulation.setTouchEmulationEnabled", L"{\\"enabled\\":true,\\"maxTouchPoints\\":5}", nullptr);
        MobileDebug("mobile: cdp metrics+touch on");
        // 注入指纹伪装脚本（首次注册；脚本按 UA 自决定，后续关仿真可移除）
        BrowserTab* t = TabOfWebview(wv);
        if (t && t->mobileScriptId[0] == 0) {
            wv->AddScriptToExecuteOnDocumentCreated(kMobileSpoofJs,
                Make<DocScriptHandler>([wv](HRESULT, LPCWSTR id) {
                    BrowserTab* tt = TabOfWebview(wv);
                    if (tt && id) { tt->mobileScriptId[0] = 0; wcsncpy_s(tt->mobileScriptId, id, _TRUNCATE); }
                    MobileDebug("mobile: docscript registered");
                }).Get());
        }
    } else {
        RunCdp(wv, L"Emulation.clearDeviceMetricsOverride", L"{}", nullptr);
        RunCdp(wv, L"Emulation.setTouchEmulationEnabled", L"{\\"enabled\\":false}", nullptr);
        MobileDebug("mobile: cdp cleared");
        MobileRemoveDocScript(wv);
    }
}
// 切换模式：应用/还原所有浏览器标签；活动标签已加载则刷新一次立即生效
static void SetMobileMode(bool on) {
    if (g_mobileMode == on) { PushState(); return; }
    g_mobileMode = on;
    bool reloadActive = false;
    for (auto& t : g_tabs) {
        if (!t.webview) continue;
        ApplyMobileEmu(t.webview.Get(), on);
        if (on && &t == ActiveTab() && !t.url.empty() &&
            (t.url.find(L"http://") == 0 || t.url.find(L"https://") == 0)) reloadActive = true;
    }
    HWND cb = FindChildRec(g_hwnd, ID_MOBILE_EMU);
    if (cb) InvalidateRect(cb, nullptr, TRUE);
    SaveMobileCfgToIni();
    PushState();
    if (reloadActive && ActiveTab() && ActiveTab()->webview) ActiveTab()->webview->Reload();
    ToastMsg(on ? "仿移动端已开启：以 iPhone Safari 指纹访问（UA/视口/触摸/WebGL 伪装）"
                : "仿移动端已关闭：恢复桌面指纹");
    MobileDebug(on ? "mobile: mode ON" : "mobile: mode OFF");
}
static void SaveMobileCfgToIni() {
    IniSetLine("mobile_emu", g_mobileMode ? "1" : "0");
}
static void LoadMobileCfgFromIni() {
    std::string v = IniGetLine("mobile_emu");
    if (v == "1") {
        g_mobileMode = true;
        HWND cb = FindChildRec(g_hwnd, ID_MOBILE_EMU);
        if (cb) InvalidateRect(cb, nullptr, TRUE);
        MobileDebug("mobile: mode ON (ini)");
    }
}''',
    '14 impl')

open(p, 'w', encoding='utf-8', newline='').write(m)
print('p8 ALL OK')
