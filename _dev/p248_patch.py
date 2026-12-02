# -*- coding: utf-8 -*-
"""p248: 收藏对话框改自绘（Chrome 风格）—— 圆角卡片 + 自绘标题栏/输入框/按钮 + 自绘文件夹下拉
   对外 API 不变：ShowBmDlg(parent,title,name,url,curFolderId) → BmDlgCtx，10 个调用点零改动。
"""
import io, re, sys

P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, encoding='utf-8', newline='').read()

# ---------- 1) 删除旧实现（BmDlgProc + ShowBmDlg），用花括号配平定位 ----------
def cut_func(src, signature):
    i = src.find(signature)
    if i < 0:
        return src, False
    j = src.find('{', i)
    depth = 0
    k = j
    while k < len(src):
        if src[k] == '{':
            depth += 1
        elif src[k] == '}':
            depth -= 1
            if depth == 0:
                k += 1
                break
        k += 1
    return src[:i] + src[k:], True

s, ok1 = cut_func(s, 'static LRESULT CALLBACK BmDlgProc(HWND h, UINT m, WPARAM w, LPARAM l) {')
s, ok2 = cut_func(s, 'static BmDlgCtx ShowBmDlg(HWND parent, const std::wstring& title, const std::wstring& name,')
print('删除旧 BmDlgProc=%s 旧 ShowBmDlg=%s' % (ok1, ok2))
if not (ok1 and ok2):
    sys.exit(1)

NEW = r'''
// ==================== 收藏对话框（自绘，Chrome 风格） ====================
// 对外 API 与旧实现一致：ShowBmDlg(parent,title,name,url,curFolderId) → BmDlgCtx
// 自绘内容：圆角卡片 / 自绘标题 / 关闭按钮 / 输入框底与焦点环 / 文件夹下拉 / 圆角按钮
static HWND g_bmDlgWnd = nullptr;
static int  g_bmDlgHot = 0;              // 1=关闭 2=确定 3=取消 4=文件夹字段
static bool g_bmDlgDone = false;
static HWND g_foldPop = nullptr;
static int  g_foldHot = -1, g_foldTop = 0;

static const int BMDLW = 460;
static int BmDlgH()          { return g_bmDlg.folderMode ? 266 : 330; }
static int BmDlgRows()       { return g_bmDlg.folderMode ? 2 : 3; }
static RECT BmDlgRow(int i)  { int x = D(24), w = D(BMDLW - 48), y = D(76) + i * D(64);
                               RECT r = { x, y, x + w, y + D(34) }; return r; }
static RECT BmDlgOkRect()    { int y = D(BmDlgH() - 56);
                               RECT r = { D(BMDLW - 24 - 96), y, D(BMDLW - 24), y + D(34) }; return r; }
static RECT BmDlgCancelRect(){ RECT o = BmDlgOkRect(); RECT r = { o.left - D(100), o.top, o.left - D(10), o.bottom }; return r; }
static RECT BmDlgCloseRect() { RECT r = { D(BMDLW - 24 - 22), D(16), D(BMDLW - 24), D(38) }; return r; }
static RECT BmDlgFieldRect(int i) {
    RECT r = BmDlgRow(i);
    r.left += D(10); r.right -= D(10); r.top += D(6); r.bottom -= D(6);
    return r;
}
static bool PtIn_(RECT r, POINT p) { return p.x >= r.left && p.x < r.right && p.y >= r.top && p.y < r.bottom; }
static std::wstring BmDlgFolderName() {
    for (auto& f : g_bmFolders) if (f.first == g_bmDlg.folderId) return f.second;
    return L"收藏夹（根）";
}

// ---- 输入框子类：焦点变化通知父窗口重绘焦点环；Tab 切换；Enter 提交 ----
static LRESULT CALLBACK BmDlgEditProc(HWND h, UINT m, WPARAM w, LPARAM l, UINT_PTR, DWORD_PTR) {
    if (m == WM_SETFOCUS || m == WM_KILLFOCUS) {
        if (g_bmDlgWnd) InvalidateRect(g_bmDlgWnd, nullptr, FALSE);
    } else if (m == WM_KEYDOWN) {
        if (w == VK_TAB) {
            HWND nx = (h == g_bmDlg.edName && g_bmDlg.edUrl) ? g_bmDlg.edUrl : g_bmDlg.edName;
            if (nx) { SetFocus(nx); SendMessageW(nx, EM_SETSEL, 0, -1); }
            return 0;
        }
        if (w == VK_RETURN) { PostMessageW(g_bmDlgWnd, WM_COMMAND, IDOK, 0); return 0; }
        if (w == VK_ESCAPE) { PostMessageW(g_bmDlgWnd, WM_COMMAND, IDCANCEL, 0); return 0; }
    }
    return DefSubclassProc(h, m, w, l);
}

// ---- 文件夹下拉（自绘浮动列表） ----
static int FoldRowH() { return D(28); }
static int FoldPad()  { return D(6); }
static int FoldVisibleRows() { return min(9, (int)g_bmFolders.size()); }
static void FoldPopClose() {
    if (g_foldPop) { HWND p = g_foldPop; g_foldPop = nullptr; DestroyWindow(p); }
}
static LRESULT CALLBACK FoldPopProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_ERASEBKGND: return 1;
    case WM_PAINT: {
        PAINTSTRUCT ps; HDC dc0 = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        ChromeBuf cb; cb.begin(dc0, rc);
        HDC dc = cb.mem;
        { HRGN rr = CreateRoundRectRgn(0, 0, rc.right + 1, rc.bottom + 1, D(16), D(16));
          HBRUSH bb = CreateSolidBrush(g_chromeActive); FillRgn(dc, rr, bb);
          DeleteObject(bb); DeleteObject(rr);
          HPEN pen = CreatePen(PS_SOLID, max(1, D(1)), g_themeSep);
          HPEN op = (HPEN)SelectObject(dc, pen);
          HBRUSH ob = (HBRUSH)SelectObject(dc, GetStockObject(NULL_BRUSH));
          RoundRect(dc, 0, 0, rc.right - 1, rc.bottom - 1, D(16), D(16));
          SelectObject(dc, op); SelectObject(dc, ob); DeleteObject(pen); }
        SetBkMode(dc, TRANSPARENT);
        HFONT of = (HFONT)SelectObject(dc, GetFontBm());
        int y = FoldPad();
        for (int i = g_foldTop; i < (int)g_bmFolders.size() && y < rc.bottom - FoldRowH(); i++) {
            RECT r = { FoldPad(), y, rc.right - FoldPad(), y + FoldRowH() };
            if (i == g_foldHot) {
                HRGN hr = CreateRoundRectRgn(r.left, r.top + D(1), r.right, r.bottom - D(1), D(10), D(10));
                HBRUSH hb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 8));
                FillRgn(dc, hr, hb); DeleteObject(hb); DeleteObject(hr);
            }
            SetTextColor(dc, g_bmFolders[i].first == g_bmDlg.folderId ? RGB(13, 148, 180) : g_chromeTextOn);
            RECT tr = r; tr.left += D(12);
            DrawTextW(dc, g_bmFolders[i].second.c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
            y += FoldRowH();
        }
        SelectObject(dc, of);
        cb.end();
        EndPaint(h, &ps);
        return 0;
    }
    case WM_MOUSEMOVE: {
        int y = GET_Y_LPARAM(l) - FoldPad();
        int idx = (y < 0) ? -1 : g_foldTop + y / FoldRowH();
        if (idx >= (int)g_bmFolders.size()) idx = -1;
        if (idx != g_foldHot) { g_foldHot = idx; InvalidateRect(h, nullptr, FALSE); }
        return 0;
    }
    case WM_MOUSEWHEEL: {
        int d = GET_WHEEL_DELTA_WPARAM(w) > 0 ? -1 : 1;
        g_foldTop = max(0, min((int)g_bmFolders.size() - FoldVisibleRows(), g_foldTop + d));
        InvalidateRect(h, nullptr, FALSE);
        return 0;
    }
    case WM_LBUTTONUP: {
        int y = GET_Y_LPARAM(l) - FoldPad();
        int idx = (y < 0) ? -1 : g_foldTop + y / FoldRowH();
        if (idx >= 0 && idx < (int)g_bmFolders.size()) {
            g_bmDlg.folderId = g_bmFolders[idx].first;
        }
        FoldPopClose();
        if (g_bmDlgWnd) InvalidateRect(g_bmDlgWnd, nullptr, FALSE);
        return 0;
    }
    case WM_ACTIVATE:
        if (LOWORD(w) == WA_INACTIVE) FoldPopClose();
        return 0;
    case WM_DESTROY:
        if (g_bmDlgWnd) SetForegroundWindow(g_bmDlgWnd);
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

static void FoldPopOpen() {
    static bool reg = false;
    if (!reg) {
        WNDCLASSW wc = {};
        wc.lpfnWndProc = FoldPopProc;
        wc.hInstance = GetModuleHandleW(nullptr);
        wc.lpszClassName = L"MEBFoldPop";
        wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
        RegisterClassW(&wc);
        reg = true;
    }
    RECT fr = BmDlgRow(BmDlgRows() - 1);
    POINT tl = { fr.left, fr.bottom + D(4) };
    ClientToScreen(g_bmDlgWnd, &tl);
    int w = fr.right - fr.left;
    int h = FoldPad() * 2 + FoldVisibleRows() * FoldRowH() + D(2);
    g_foldHot = -1;
    g_foldTop = 0;
    for (int i = 0; i < (int)g_bmFolders.size(); i++)
        if (g_bmFolders[i].first == g_bmDlg.folderId) { g_foldTop = max(0, i - 3); break; }
    g_foldPop = CreateWindowExW(WS_EX_TOOLWINDOW | WS_EX_TOPMOST, L"MEBFoldPop", L"", WS_POPUP,
                                tl.x, tl.y, w, h, g_bmDlgWnd, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (!g_foldPop) return;
    HRGN rg = CreateRoundRectRgn(0, 0, w + 1, h + 1, D(16), D(16));
    SetWindowRgn(g_foldPop, rg, TRUE);
    ShowWindow(g_foldPop, SW_SHOWNA);
    InvalidateRect(g_foldPop, nullptr, FALSE);
    UpdateWindow(g_foldPop);
    SetCapture(g_foldPop);
}

// ---- 主对话框窗口 ----
static LRESULT CALLBACK BmDlgProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_ERASEBKGND: return 1;
    case WM_CREATE: {
        HFONT f = GetFontBm();
        g_bmDlgWnd = h;
        g_bmDlg.edName = CW(L"EDIT", L"", WS_CHILD | WS_VISIBLE | ES_AUTOHSCROLL | ES_LEFT,
                            0, 0, 10, 10, h, (HMENU)201, nullptr, nullptr);
        SendMessageW(g_bmDlg.edName, WM_SETFONT, (WPARAM)f, TRUE);
        SendMessageW(g_bmDlg.edName, EM_SETCUEBANNER, TRUE, (LPARAM)L"给这个收藏起个名字");
        SetWindowSubclass(g_bmDlg.edName, BmDlgEditProc, 1, 0);
        if (!g_bmDlg.folderMode) {
            g_bmDlg.edUrl = CW(L"EDIT", L"", WS_CHILD | WS_VISIBLE | ES_AUTOHSCROLL | ES_LEFT,
                               0, 0, 10, 10, h, (HMENU)203, nullptr, nullptr);
            SendMessageW(g_bmDlg.edUrl, WM_SETFONT, (WPARAM)f, TRUE);
            SendMessageW(g_bmDlg.edUrl, EM_SETCUEBANNER, TRUE, (LPARAM)L"https://");
            SetWindowSubclass(g_bmDlg.edUrl, BmDlgEditProc, 2, 0);
        }
        SetWindowTextW(g_bmDlg.edName, g_bmDlg.name.c_str());
        if (g_bmDlg.edUrl) SetWindowTextW(g_bmDlg.edUrl, g_bmDlg.url.c_str());
        // 输入框定位到自绘框内
        RECT r0 = BmDlgFieldRect(0);
        MoveWindow(g_bmDlg.edName, r0.left, r0.top, r0.right - r0.left, r0.bottom - r0.top, TRUE);
        if (g_bmDlg.edUrl) {
            RECT r1 = BmDlgFieldRect(1);
            MoveWindow(g_bmDlg.edUrl, r1.left, r1.top, r1.right - r1.left, r1.bottom - r1.top, TRUE);
        }
        SendMessageW(g_bmDlg.edName, EM_SETSEL, 0, -1);
        SetFocus(g_bmDlg.edName);
        return 0;
    }
    case WM_PAINT: {
        PAINTSTRUCT ps; HDC dc0 = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        ChromeBuf cb; cb.begin(dc0, rc);
        HDC dc = cb.mem;
        { HRGN rr = CreateRoundRectRgn(0, 0, rc.right + 1, rc.bottom + 1, D(18), D(18));
          HBRUSH bb = CreateSolidBrush(g_chromeActive); FillRgn(dc, rr, bb);
          DeleteObject(bb); DeleteObject(rr);
          HPEN pen = CreatePen(PS_SOLID, max(1, D(1)), g_themeSep);
          HPEN op = (HPEN)SelectObject(dc, pen);
          HBRUSH ob = (HBRUSH)SelectObject(dc, GetStockObject(NULL_BRUSH));
          RoundRect(dc, 0, 0, rc.right - 1, rc.bottom - 1, D(18), D(18));
          SelectObject(dc, op); SelectObject(dc, ob); DeleteObject(pen); }
        SetBkMode(dc, TRANSPARENT);
        // 标题
        wchar_t ttl[128] = {}; GetWindowTextW(h, ttl, 128);
        HFONT fTitle = CreateFontW(-D(17), 0, 0, 0, FW_SEMIBOLD, 0, 0, 0, DEFAULT_CHARSET,
                                   OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY,
                                   DEFAULT_PITCH, L"Microsoft YaHei");
        HFONT of = (HFONT)SelectObject(dc, fTitle);
        SetTextColor(dc, g_chromeTextOn);
        RECT tr = { D(24), D(14), rc.right - D(56), D(46) };
        DrawTextW(dc, ttl, -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE);
        SelectObject(dc, of); DeleteObject(fTitle);
        // 关闭 ×
        { RECT cr = BmDlgCloseRect();
          if (g_bmDlgHot == 1) {
              HRGN hr = CreateRoundRectRgn(cr.left, cr.top, cr.right, cr.bottom, D(8), D(8));
              HBRUSH hb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 12));
              FillRgn(dc, hr, hb); DeleteObject(hb); DeleteObject(hr);
          }
          HPEN pen = CreatePen(PS_SOLID, max(1, D(2)), BlendCol(g_chromeTextOn, g_chromeActive, 30));
          HPEN op = (HPEN)SelectObject(dc, pen);
          int p = D(6);
          MoveToEx(dc, cr.left + p, cr.top + p, nullptr); LineTo(dc, cr.right - p, cr.bottom - p);
          MoveToEx(dc, cr.right - p, cr.top + p, nullptr); LineTo(dc, cr.left + p, cr.bottom - p);
          SelectObject(dc, op); DeleteObject(pen);
        }
        // 行：标签 + 输入框底
        HFONT fBm = (HFONT)SelectObject(dc, GetFontBm());
        const wchar_t* labels[3] = { L"名称", g_bmDlg.folderMode ? L"文件夹" : L"网址", L"文件夹" };
        for (int i = 0; i < BmDlgRows(); i++) {
            RECT fr0 = BmDlgRow(i);
            RECT lr = { fr0.left, fr0.top - D(22), fr0.right, fr0.top - D(2) };
            SetTextColor(dc, g_chromeTextOff);
            DrawTextW(dc, labels[i], -1, &lr, DT_LEFT | DT_BOTTOM | DT_SINGLELINE);
            bool isSel = (i == BmDlgRows() - 1);
            bool focused = false;
            if (!g_bmDlg.folderMode) {
                focused = (i == 0 && g_bmDlg.edName && GetFocus() == g_bmDlg.edName) ||
                          (i == 1 && g_bmDlg.edUrl && GetFocus() == g_bmDlg.edUrl);
            } else {
                focused = (i == 0 && g_bmDlg.edName && GetFocus() == g_bmDlg.edName);
            }
            HBRUSH fb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 5));
            HRGN rgn = CreateRoundRectRgn(fr0.left, fr0.top, fr0.right, fr0.bottom, D(10), D(10));
            FillRgn(dc, rgn, fb);
            DeleteObject(fb); DeleteObject(rgn);
            HPEN bp = CreatePen(PS_SOLID, max(1, D(focused ? 2 : 1)),
                                focused ? RGB(13, 148, 180) : g_themeSep);
            HPEN op2 = (HPEN)SelectObject(dc, bp);
            HBRUSH ob2 = (HBRUSH)SelectObject(dc, GetStockObject(NULL_BRUSH));
            RoundRect(dc, fr0.left, fr0.top, fr0.right, fr0.bottom, D(10), D(10));
            SelectObject(dc, op2); SelectObject(dc, ob2); DeleteObject(bp);
            if (isSel) {          // 文件夹字段：显示当前文件夹 + ▾
                RECT vr = fr0; vr.left += D(10); vr.right -= D(26);
                SetTextColor(dc, g_chromeTextOn);
                DrawTextW(dc, BmDlgFolderName().c_str(), -1, &vr,
                          DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
                SetTextColor(dc, g_chromeTextOff);
                RECT ar2 = { fr0.right - D(26), fr0.top, fr0.right - D(10), fr0.bottom };
                DrawTextW(dc, L"\x25BE", -1, &ar2, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
            }
        }
        // 按钮
        { RECT o = BmDlgOkRect();
          HRGN hr = CreateRoundRectRgn(o.left, o.top, o.right, o.bottom, D(10), D(10));
          COLORREF base = RGB(13, 148, 180);
          if (g_bmDlgHot == 2) base = BlendCol(base, RGB(255, 255, 255), 18);
          HBRUSH hb = CreateSolidBrush(base);
          FillRgn(dc, hr, hb); DeleteObject(hb); DeleteObject(hr);
          SetTextColor(dc, RGB(255, 255, 255));
          DrawTextW(dc, L"确定", -1, &o, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
          RECT c = BmDlgCancelRect();
          HRGN hr2 = CreateRoundRectRgn(c.left, c.top, c.right, c.bottom, D(10), D(10));
          HBRUSH hb2 = CreateSolidBrush(g_bmDlgHot == 3 ? BlendCol(g_chromeActive, g_chromeTextOn, 12)
                                                        : BlendCol(g_chromeActive, g_chromeTextOn, 5));
          FillRgn(dc, hr2, hb2); DeleteObject(hb2); DeleteObject(hr2);
          HPEN pen = CreatePen(PS_SOLID, max(1, D(1)), g_themeSep);
          HPEN op = (HPEN)SelectObject(dc, pen);
          HBRUSH ob = (HBRUSH)SelectObject(dc, GetStockObject(NULL_BRUSH));
          RoundRect(dc, c.left, c.top, c.right, c.bottom, D(10), D(10));
          SelectObject(dc, op); SelectObject(dc, ob); DeleteObject(pen);
          SetTextColor(dc, g_chromeTextOn);
          DrawTextW(dc, L"取消", -1, &c, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        }
        SelectObject(dc, fBm);
        cb.end();
        EndPaint(h, &ps);
        return 0;
    }
    case WM_CTLCOLOREDIT: {
        HDC dc = (HDC)w;
        SetBkColor(dc, BlendCol(g_chromeActive, g_chromeTextOn, 5));
        SetTextColor(dc, g_chromeTextOn);
        static HBRUSH br = nullptr;
        if (!br) br = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 5));
        return (LRESULT)br;
    }
    case WM_MOUSEMOVE: {
        POINT p = { GET_X_LPARAM(l), GET_Y_LPARAM(l) };
        int hot = 0;
        if (PtIn_(BmDlgCloseRect(), p)) hot = 1;
        else if (PtIn_(BmDlgOkRect(), p)) hot = 2;
        else if (PtIn_(BmDlgCancelRect(), p)) hot = 3;
        if (hot != g_bmDlgHot) { g_bmDlgHot = hot; InvalidateRect(h, nullptr, FALSE); }
        return 0;
    }
    case WM_LBUTTONUP: {
        POINT p = { GET_X_LPARAM(l), GET_Y_LPARAM(l) };
        if (PtIn_(BmDlgCloseRect(), p) || PtIn_(BmDlgCancelRect(), p)) {
            PostMessageW(h, WM_COMMAND, IDCANCEL, 0);
        } else if (PtIn_(BmDlgOkRect(), p)) {
            PostMessageW(h, WM_COMMAND, IDOK, 0);
        } else if (PtIn_(BmDlgRow(BmDlgRows() - 1), p)) {
            if (g_foldPop) FoldPopClose(); else FoldPopOpen();
        }
        return 0;
    }
    case WM_COMMAND: {
        if (LOWORD(w) == IDOK) {
            wchar_t nb[2048] = {}, ub[2048] = {};
            GetWindowTextW(g_bmDlg.edName, nb, 2048);
            if (g_bmDlg.edUrl) GetWindowTextW(g_bmDlg.edUrl, ub, 2048);
            std::wstring nm = TrimWs(nb), ur = TrimWs(ub);
            if (nm.empty()) {
                ToastMsg(g_bmDlg.folderMode ? "请输入文件夹名称" : "请输入名称");
                SetFocus(g_bmDlg.edName);
                return 0;
            }
            if (!g_bmDlg.folderMode && ur.empty()) {
                ToastMsg("请输入要收藏的网址");
                if (g_bmDlg.edUrl) SetFocus(g_bmDlg.edUrl);
                return 0;
            }
            g_bmDlg.name = nm;
            g_bmDlg.url = ur;
            g_bmDlg.ok = true;
            g_bmDlgDone = true;
            FoldPopClose();
            return 0;
        }
        if (LOWORD(w) == IDCANCEL) {
            g_bmDlg.ok = false;
            g_bmDlgDone = true;
            FoldPopClose();
            return 0;
        }
        break;
    }
    case WM_KEYDOWN:
        if (w == VK_ESCAPE) { PostMessageW(h, WM_COMMAND, IDCANCEL, 0); return 0; }
        if (w == VK_RETURN) { PostMessageW(h, WM_COMMAND, IDOK, 0); return 0; }
        break;
    case WM_CLOSE:
        g_bmDlg.ok = false;
        g_bmDlgDone = true;
        FoldPopClose();
        return 0;
    case WM_DESTROY:
        g_bmDlgWnd = nullptr;
        g_bmDlgDone = true;
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

// 显示收藏添加/修改对话框（自绘）；返回 ok=true 时 name/url/folderId 为编辑后的值
static BmDlgCtx ShowBmDlg(HWND parent, const std::wstring& title, const std::wstring& name,
                          const std::wstring& url, int curFolderId = 0) {
    g_bmDlg = BmDlgCtx();
    g_bmDlg.name = name;
    g_bmDlg.url = url;
    g_bmDlg.folderId = curFolderId;
    g_bmDlg.folderMode = (title.find(L"文件夹") != std::wstring::npos);
    g_bmFolders.clear();
    g_bmFolders.push_back({ 0, L"收藏夹（根）" });
    {
        auto all = AppCore::inst().listBookmarks();
        std::function<void(int, int)> walk = [&](int pid, int dep) {
            for (auto& b : all)
                if (b.isFolder && b.parentId == pid) {
                    g_bmFolders.push_back({ b.id, std::wstring((size_t)dep * 2, L' ') + u8to16(b.name) });
                    walk(b.id, dep + 1);
                }
        };
        walk(0, 1);
    }
    static bool registered = false;
    if (!registered) {
        WNDCLASSW wc = {};
        wc.lpfnWndProc = BmDlgProc;
        wc.hInstance = GetModuleHandleW(nullptr);
        wc.lpszClassName = L"MEBmDlgClass";
        wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
        wc.hbrBackground = nullptr;
        RegisterClassW(&wc);
        registered = true;
    }
    int dw = D(BMDLW), dh = D(BmDlgH());
    RECT pr; GetWindowRect(parent ? parent : g_hwnd, &pr);
    int x = pr.left + ((pr.right - pr.left) - dw) / 2;
    int y = pr.top + ((pr.bottom - pr.top) - dh) / 3;
    g_bmDlgDone = false;
    g_bmDlgHot = 0;
    HWND d = CreateWindowExW(WS_EX_TOOLWINDOW, L"MEBmDlgClass", title.c_str(), WS_POPUP,
                             x, y, dw, dh, parent, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (!d) { g_bmDlg.ok = false; return g_bmDlg; }
    HRGN rg = CreateRoundRectRgn(0, 0, dw + 1, dh + 1, D(18), D(18));
    SetWindowRgn(d, rg, TRUE);
    ShowWindow(d, SW_SHOW);
    SetForegroundWindow(d);
    InvalidateRect(d, nullptr, FALSE);
    MSG msg;
    while (!g_bmDlgDone && GetMessageW(&msg, nullptr, 0, 0)) {
        if (!IsWindow(d)) break;
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    FoldPopClose();
    if (IsWindow(d)) DestroyWindow(d);
    g_bmDlgWnd = nullptr;
    return g_bmDlg;
}
'''

# ---------- 2) 插到 g_bmFolders 声明之后 ----------
anchor = 'static std::vector<std::pair<int, std::wstring>> g_bmFolders;  // 对话框文件夹下拉数据 (id, 显示名)'
if s.count(anchor) == 1:
    s = s.replace(anchor, anchor + '\n' + NEW, 1)
    print('[ok] 插入自绘对话框实现')
else:
    print('[FAIL] 插入锚点 %d' % s.count(anchor)); sys.exit(1)

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('[done]')
