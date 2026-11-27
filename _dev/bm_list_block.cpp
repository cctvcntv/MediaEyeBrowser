// ---------------- 自绘书签列表（Material 风格：卡片行 + 细滚动条 + 行尾 ⋮） ----------------
struct BmmRow {
    int id = 0;
    std::wstring name, url;
    bool isFolder = false;
    HBITMAP icon = nullptr;
};

static std::vector<BmmRow> g_bmmRows;
static int  g_bmmSel = -1;          // 选中行
static int  g_bmmHoverRow = -1;     // 悬停行
static int  g_bmmScroll = 0;        // 滚动量（物理像素）
static bool g_bmmDragOn = false;
static int  g_bmmDragFrom = -1;
static int  g_bmmDragY0 = 0;
static bool g_bmmListReg = false;

static int BmmRowH() { return D(40); }

// 行总数、可见行数、最大滚动量
static int BmmMaxScroll(HWND h) {
    RECT rc; GetClientRect(h, &rc);
    int total = (int)g_bmmRows.size() * BmmRowH();
    int view = rc.bottom - rc.top;
    return total > view ? total - view : 0;
}

static void BmmClampScroll(HWND h) {
    int ms = BmmMaxScroll(h);
    if (g_bmmScroll < 0) g_bmmScroll = 0;
    if (g_bmmScroll > ms) g_bmmScroll = ms;
}

// 行尾 ⋮ 命中区
static bool BmmMoreHit(HWND h, int x) {
    RECT rc; GetClientRect(h, &rc);
    return x >= rc.right - D(44);
}

// 按坐标取行
static int BmmRowAt(HWND h, int x, int y) {
    if (x >= 0) {
        RECT rc; GetClientRect(h, &rc);
        if (x >= rc.right - D(10)) return -1;         // 滚动条区域不算行
    }
    int idx = (y + g_bmmScroll) / BmmRowH();
    if (idx < 0 || idx >= (int)g_bmmRows.size()) return -1;
    return idx;
}

// 打开行（文件夹进目录 / 网站打开）
static void BmmOpenRow(int row) {
    if (row < 0 || row >= (int)g_bmmRows.size()) return;
    const BmmRow& r = g_bmmRows[row];
    if (r.isFolder) {
        g_bmmFolder = r.id;
        g_bmmQuery.clear();
        if (g_bmmSearch) SetWindowTextW(g_bmmSearch, L"");
        BmmFillList();
    } else {
        std::string url, plat;
        int bid = r.id;
        for (auto& b : AppCore::inst().listBookmarks())
            if (b.id == r.id) { plat = b.platform; break; }
        url = u16to8(r.url);
        CreateTab(u8to16(url), plat, bid);
        SetConsoleMode(false);
    }
}

static void BmmDrawRow(HDC dc, HWND h, int row, const RECT& rcRow) {
    const BmmRow& r = g_bmmRows[row];
    const bool sel = (row == g_bmmSel);
    const bool hot = (row == g_bmmHoverRow);
    // 行底：选中淡蓝 / 悬停淡灰（Chrome 书签管理器观感）
    if (sel || hot) {
        COLORREF bg = sel ? RGB(232, 240, 254) : BlendCol(g_chromeActive, g_chromeTextOn, 6);
        HBRUSH b = CreateSolidBrush(bg);
        FillRect(dc, &rcRow, b);
        DeleteObject(b);
    }
    RECT rc; GetClientRect(h, &rc);
    const int padL = D(16);
    const int iconS = D(16);
    const int urlX = rc.left + (rc.right - rc.left) / 2;     // 网址列起点（半宽）
    int cy = (rcRow.top + rcRow.bottom) / 2;

    // 图标：favicon 或文件夹矢量图标
    int icX = rcRow.left + padL;
    if (r.isFolder) {
        DrawFolderIcon(dc, icX, cy - iconS / 2, 16, RGB(236, 190, 84), RGB(198, 145, 40));
    } else if (r.icon) {
        HDC mdc = CreateCompatibleDC(dc);
        HGDIOBJ old = SelectObject(mdc, r.icon);
        BitBlt(dc, icX, cy - iconS / 2, iconS, iconS, mdc, 0, 0, SRCCOPY);
        SelectObject(mdc, old);
        DeleteDC(mdc);
    }
    // 名称
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, g_chromeTextOn);
    HFONT of = (HFONT)SelectObject(dc, GetFontBm());
    RECT nr = { icX + iconS + D(10), rcRow.top, urlX - D(16), rcRow.bottom };
    DrawTextW(dc, r.name.c_str(), -1, &nr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS | DT_NOPREFIX);
    // 网址（弱化色）
    SetTextColor(dc, g_chromeTextOff);
    RECT ur = { urlX, rcRow.top, rc.right - D(52), rcRow.bottom };
    DrawTextW(dc, r.url.c_str(), -1, &ur, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS | DT_NOPREFIX);
    SelectObject(dc, of);
    // 悬停行尾 ⋮
    if (hot) {
        SetTextColor(dc, g_chromeTextOff);
        HFONT of2 = (HFONT)SelectObject(dc, GetFontAddr());
        RECT mr = { rc.right - D(40), rcRow.top, rc.right - D(8), rcRow.bottom };
        DrawTextW(dc, L"⋮", -1, &mr, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        SelectObject(dc, of2);
    }
}

// 细滚动条（8px，圆角滑块）
static void BmmDrawScrollbar(HDC dc, HWND h) {
    RECT rc; GetClientRect(h, &rc);
    int total = (int)g_bmmRows.size() * BmmRowH();
    int view = rc.bottom - rc.top;
    if (total <= view) return;
    int sbW = D(8);
    int x0 = rc.right - sbW - D(2);
    HBRUSH tb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 4));
    RECT tr = { x0, D(4), x0 + sbW, rc.bottom - D(4) };
    HRGN rg = CreateRoundRectRgn(tr.left, tr.top, tr.right, tr.bottom, sbW, sbW);
    FillRgn(dc, rg, tb);
    DeleteObject(rg);
    DeleteObject(tb);
    int trackH = tr.bottom - tr.top;
    int thumbH = (int)((long long)trackH * view / total);
    if (thumbH < D(24)) thumbH = D(24);
    int thumbY = tr.top + (int)((long long)(trackH - thumbH) * g_bmmScroll / (total - view));
    HBRUSH thb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 32));
    RECT hr = { x0, thumbY, x0 + sbW, thumbY + thumbH };
    HRGN hg = CreateRoundRectRgn(hr.left, hr.top, hr.right, hr.bottom, sbW, sbW);
    FillRgn(dc, hg, thb);
    DeleteObject(hg);
    DeleteObject(thb);
}

static LRESULT CALLBACK BmmListProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        HBRUSH bg = CreateSolidBrush(g_chromeActive);
        FillRect(dc, &rc, bg);
        DeleteObject(bg);
        int rh = BmmRowH();
        int first = g_bmmScroll / rh;
        int last = (g_bmmScroll + (rc.bottom - rc.top)) / rh + 1;
        for (int i = first; i <= last && i < (int)g_bmmRows.size(); ++i) {
            if (i < 0) continue;
            RECT rr = { rc.left, i * rh - g_bmmScroll, rc.right, (i + 1) * rh - g_bmmScroll };
            if (rr.bottom < 0 || rr.top > rc.bottom) continue;
            BmmDrawRow(dc, h, i, rr);
        }
        BmmDrawScrollbar(dc, h);
        EndPaint(h, &ps);
        return 0;
    }
    case WM_ERASEBKGND:
        return 1;
    case WM_MOUSEMOVE: {
        int x = GET_X_LPARAM(l), y = GET_Y_LPARAM(l);
        if (g_bmmDragFrom >= 0 && (w & MK_LBUTTON) && !g_bmmDragOn) {
            if (abs(y - g_bmmDragY0) > D(6)) { g_bmmDragOn = true; SetCursor(LoadCursorW(nullptr, IDC_SIZENS)); }
        }
        if (!g_bmmDragOn) {
            int row = BmmRowAt(h, x, y);
            if (row != g_bmmHoverRow) { g_bmmHoverRow = row; InvalidateRect(h, nullptr, FALSE); }
            TRACKMOUSEEVENT tme = { sizeof(tme), TME_LEAVE, h, 0 };
            TrackMouseEvent(&tme);
        }
        return 0;
    }
    case WM_MOUSELEAVE:
        if (g_bmmHoverRow != -1) { g_bmmHoverRow = -1; InvalidateRect(h, nullptr, FALSE); }
        return 0;
    case WM_LBUTTONDOWN: {
        int x = GET_X_LPARAM(l), y = GET_Y_LPARAM(l);   // 注意：y 是客户区坐标，减去滚动量再判行
        int row = BmmRowAt(h, x, y + 0);
        if (row >= 0 && BmmMoreHit(h, x)) {             // 行尾 ⋮
            g_bmmSel = row; InvalidateRect(h, nullptr, FALSE);
            BmmListMenu(row);
            return 0;
        }
        if (row >= 0) {
            g_bmmSel = row;
            g_bmmDragFrom = row; g_bmmDragY0 = GET_Y_LPARAM(l); g_bmmDragOn = false;
            InvalidateRect(h, nullptr, FALSE);
        }
        SetFocus(h);
        return 0;
    }
    case WM_LBUTTONUP: {
        int from = g_bmmDragFrom; bool dragged = g_bmmDragOn;
        g_bmmDragFrom = -1; g_bmmDragOn = false;
        if (dragged && from >= 0) {
            int to = BmmRowAt(h, GET_X_LPARAM(l), GET_Y_LPARAM(l));
            if (to >= 0 && to != from && from < (int)g_bmmRows.size() && to < (int)g_bmmRows.size()) {
                Bookmark a, b2;
                if (BmmRowBookmark(from, a) && BmmRowBookmark(to, b2)) {
                    AppCore::inst().moveBookmark(a.id, b2.sort, b2.parentId);
                    BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
                }
            }
            return 0;
        }
        return 0;
    }
    case WM_LBUTTONDBLCLK: {
        int row = BmmRowAt(h, GET_X_LPARAM(l), GET_Y_LPARAM(l));
        if (row >= 0) BmmOpenRow(row);
        return 0;
    }
    case WM_MOUSEWHEEL: {
        int delta = GET_WHEEL_DELTA_WPARAM(w);
        g_bmmScroll -= (delta / WHEEL_DELTA) * BmmRowH() * 3;
        BmmClampScroll(h);
        InvalidateRect(h, nullptr, FALSE);
        return 0;
    }
    case WM_KEYDOWN: {
        int n = (int)g_bmmRows.size();
        if (w == VK_DOWN && g_bmmSel + 1 < n) { ++g_bmmSel; InvalidateRect(h, nullptr, FALSE); }
        else if (w == VK_UP && g_bmmSel > 0) { --g_bmmSel; InvalidateRect(h, nullptr, FALSE); }
        else if (w == VK_RETURN && g_bmmSel >= 0) { BmmOpenRow(g_bmmSel); }
        else if (w == VK_DELETE && g_bmmSel >= 0) {
            Bookmark b;
            if (BmmRowBookmark(g_bmmSel, b) &&
                MessageBoxW(h, L"删除所选书签？", L"书签管理器", MB_OKCANCEL | MB_ICONQUESTION) == IDOK) {
                AppCore::inst().delBookmark(b.id);
                BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
            }
        }
        return 0;
    }
    case WM_SETFOCUS:
    case WM_KILLFOCUS:
        InvalidateRect(h, nullptr, FALSE);
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}
