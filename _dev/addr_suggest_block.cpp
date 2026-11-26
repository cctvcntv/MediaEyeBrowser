// ---------------- 地址栏下拉补全（Chrome 风格：历史/收藏匹配 + ↑↓ + Enter + 点击） ----------------
// 说明：WS_EX_NOACTIVATE 弹出窗，不抢焦点（地址栏保持输入态），鼠标点击用坐标判定。
#define SUG_MAX 8
static HWND g_sugWnd = nullptr;
struct SugItem { std::wstring url, title; };
static std::vector<SugItem> g_sugItems;
static int g_sugSel = -1;

static int SugRowH() { return D(30); }
static std::wstring SugLower(const std::wstring& s) {
    std::wstring o = s;
    for (auto& c : o) c = (wchar_t)towlower(c);
    return o;
}
static bool SugVisible() { return g_sugWnd && IsWindowVisible(g_sugWnd) && !g_sugItems.empty(); }

static void SugHide() {
    if (g_sugWnd) ShowWindow(g_sugWnd, SW_HIDE);
    g_sugSel = -1;
}

static void SugBuild(const std::wstring& q) {
    g_sugItems.clear();
    g_sugSel = -1;
    std::wstring ql = SugLower(TrimWs(q.c_str()));
    if (ql.empty()) return;
    std::vector<std::wstring> seen;
    auto push = [&](const std::wstring& u, const std::wstring& t) {
        if ((int)g_sugItems.size() >= SUG_MAX || u.empty()) return;
        for (auto& s : seen) if (s == u) return;
        seen.push_back(u);
        SugItem it; it.url = u; it.title = t;
        g_sugItems.push_back(it);
    };
    // ① 浏览历史（最近优先）
    for (auto& h : AppCore::inst().listHistory(600)) {
        if ((int)g_sugItems.size() >= SUG_MAX) break;
        std::wstring u = u8to16(h.url), t = u8to16(h.title);
        if (SugLower(u).find(ql) == std::wstring::npos && SugLower(t).find(ql) == std::wstring::npos) continue;
        push(u, t);
    }
    // ② 收藏补充
    for (auto& b : AppCore::inst().listBookmarks()) {
        if ((int)g_sugItems.size() >= SUG_MAX) break;
        if (b.isFolder) continue;
        std::wstring u = u8to16(b.url), t = u8to16(b.name);
        if (SugLower(u).find(ql) == std::wstring::npos && SugLower(t).find(ql) == std::wstring::npos) continue;
        push(u, t);
    }
}

static void SugNavigate(const std::wstring& u);

static LRESULT CALLBACK SugProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT rc;
        GetClientRect(h, &rc);
        HBRUSH bg = CreateSolidBrush(g_chromeBar);
        FillRect(dc, &rc, bg);
        DeleteObject(bg);
        HPEN pen = CreatePen(PS_SOLID, 1, BlendCol(g_chromeBar, g_chromeIcon, 26));
        HPEN op = (HPEN)SelectObject(dc, pen);
        HBRUSH ob = (HBRUSH)SelectObject(dc, GetStockObject(NULL_BRUSH));
        Rectangle(dc, rc.left, rc.top, rc.right, rc.bottom);
        SelectObject(dc, op);
        SelectObject(dc, ob);
        DeleteObject(pen);
        SetBkMode(dc, TRANSPARENT);
        HFONT of = (HFONT)SelectObject(dc, GetFontAddr());
        int rh = SugRowH();
        for (int i = 0; i < (int)g_sugItems.size(); ++i) {
            RECT row = { rc.left, rc.top + i * rh + 1, rc.right - 1, rc.top + (i + 1) * rh };
            if (i == g_sugSel) {
                HBRUSH sb = CreateSolidBrush(BlendCol(g_chromeBar, g_chromeIcon, 22));
                FillRect(dc, &row, sb);
                DeleteObject(sb);
            }
            // 主行：URL（主题前景色）；次行右侧：标题（弱化色），单行省略
            RECT r1 = row;
            r1.left += D(12);
            r1.right -= D(12);
            SetTextColor(dc, g_chromeIcon);
            std::wstring line = g_sugItems[i].url;
            if (!g_sugItems[i].title.empty()) {
                std::wstring t = g_sugItems[i].title;
                line += L"   ";
                line += t;
            }
            DrawTextW(dc, line.c_str(), -1, &r1, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS | DT_NOPREFIX);
        }
        SelectObject(dc, of);
        EndPaint(h, &ps);
        return 0;
    }
    case WM_MOUSEMOVE: {
        int rh = SugRowH();
        int idx = GET_Y_LPARAM(l) / (rh ? rh : 1);
        if (idx != g_sugSel && idx >= 0 && idx < (int)g_sugItems.size()) {
            g_sugSel = idx;
            InvalidateRect(h, nullptr, FALSE);
        }
        break;
    }
    case WM_MOUSELEAVE:
        if (g_sugSel != -1) { g_sugSel = -1; InvalidateRect(h, nullptr, FALSE); }
        break;
    case WM_LBUTTONDOWN: {
        int rh = SugRowH();
        int idx = GET_Y_LPARAM(l) / (rh ? rh : 1);
        if (idx >= 0 && idx < (int)g_sugItems.size()) {
            std::wstring u = g_sugItems[idx].url;
            SugHide();
            SugNavigate(u);
        }
        return 0;
    }
    }
    return DefWindowProcW(h, m, w, l);
}

// 打开 URL（当前标签或新标签），并回填地址栏
static void SugNavigate(const std::wstring& u) {
    if (u.empty()) return;
    BrowserTab* at = ActiveTab();
    if (at && at->webview) {
        at->url = u;
        at->platform = "";
        at->webview->Navigate(u.c_str());
        if (g_consoleMode) SetConsoleMode(false);
    } else {
        CreateTab(u, "", 0, false);
        SetConsoleMode(false);
    }
    HWND t = AddrTarget();
    if (t) { SetWindowTextW(t, u.c_str()); SendMessageW(t, EM_SETSEL, 0, 0); }
}

static void SugShow(const std::wstring& q) {
    SugBuild(q);
    if (g_sugItems.empty()) { SugHide(); return; }
    if (!g_sugWnd) {
        WNDCLASSEXW wc = { sizeof(wc) };
        wc.lpfnWndProc = SugProc;
        wc.hInstance = GetModuleHandleW(nullptr);
        wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
        wc.lpszClassName = L"MEBSugWnd";
        RegisterClassExW(&wc);
        g_sugWnd = CreateWindowExW(WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST, L"MEBSugWnd", L"",
                                   WS_POPUP, 0, 0, 10, 10, g_hwnd, nullptr, GetModuleHandleW(nullptr), nullptr);
    }
    HWND ed = AddrTarget();
    if (!ed || !g_sugWnd) return;
    RECT er;
    GetWindowRect(ed, &er);
    int rh = SugRowH();
    int hgt = (int)g_sugItems.size() * rh + 2;
    SetWindowPos(g_sugWnd, HWND_TOPMOST, er.left, er.bottom + D(2), er.right - er.left, hgt, SWP_NOACTIVATE | SWP_SHOWWINDOW);
    InvalidateRect(g_sugWnd, nullptr, TRUE);
}

// 键盘操作（在地址栏子类/消息循环里调用）：±1 移动
static void SugMove(int delta) {
    if (g_sugItems.empty()) return;
    int n = (int)g_sugItems.size();
    if (g_sugSel < 0) g_sugSel = (delta > 0 ? 0 : n - 1);
    else g_sugSel = (g_sugSel + delta + n) % n;
    if (g_sugWnd) InvalidateRect(g_sugWnd, nullptr, FALSE);
}

static std::wstring SugSelected() {
    if (g_sugSel >= 0 && g_sugSel < (int)g_sugItems.size()) return g_sugItems[g_sugSel].url;
    return L"";
}
