// ---------------- 书签管理器（Chrome 结构 + Material 自绘列表） ----------------
// 布局：顶部 面包屑 + 搜索框 + ⋮ ；左侧原生树；右侧自绘列表（卡片行 / 细滚动条 / 行尾 ⋮）
static HWND g_bmmWnd = nullptr;
static HWND g_bmmTree = nullptr;
static HWND g_bmmList = nullptr;
static HWND g_bmmSearch = nullptr;
static HWND g_bmmCrumb = nullptr;
static HWND g_bmmMore = nullptr;
static int  g_bmmFolder = 0;
static std::wstring g_bmmQuery;

// ---- 自绘列表数据 ----
struct BmmRow {
    int id = 0;
    std::wstring name, url;
    bool isFolder = false;
    HBITMAP icon = nullptr;
};
static std::vector<BmmRow> g_bmmRows;
static int  g_bmmSel = -1;
static int  g_bmmHoverRow = -1;
static int  g_bmmScroll = 0;
static bool g_bmmDragOn = false;
static int  g_bmmDragFrom = -1;
static int  g_bmmDragY0 = 0;
static bool g_bmmListReg = false;

// 前向声明（定义在本块后部）
static void BmmFillTree();
static void BmmFillList();
static bool BmmRowBookmark(int row, Bookmark& out);
static void BmmListMenu(int row);
static void BmmEditDialog(const Bookmark* existing, int parentId);
static void BmmOpenRow(int row);

static int BmmRowH() { return D(40); }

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
static bool BmmMoreHit(HWND h, int x) {
    RECT rc; GetClientRect(h, &rc);
    return x >= rc.right - D(44);
}
static int BmmRowAt(HWND h, int x, int y) {
    if (x >= 0) {
        RECT rc; GetClientRect(h, &rc);
        if (x >= rc.right - D(12)) return -1;          // 滚动条区域
    }
    int idx = (y + g_bmmScroll) / BmmRowH();
    if (idx < 0 || idx >= (int)g_bmmRows.size()) return -1;
    return idx;
}

// 路径面包屑
static std::wstring BmmPathOf(int folderId) {
    std::wstring path = L"书签栏";
    if (folderId <= 0) return path;
    auto all = AppCore::inst().listBookmarks();
    std::vector<std::wstring> segs;
    int cur = folderId, guard = 0;
    while (cur > 0 && guard++ < 32) {
        bool found = false;
        for (auto& b : all) if (b.id == cur) { segs.push_back(u8to16(b.name)); cur = b.parentId; found = true; break; }
        if (!found) break;
    }
    for (auto it = segs.rbegin(); it != segs.rend(); ++it) { path += L" / "; path += *it; }
    return path;
}

// 树
static void BmmFillTree() {
    if (!g_bmmTree) return;
    TreeView_DeleteAllItems(g_bmmTree);
    TVINSERTSTRUCTW tv = {};
    tv.hInsertAfter = TVI_LAST;
    tv.item.mask = TVIF_TEXT | TVIF_PARAM;
    tv.item.pszText = (LPWSTR)L"书签栏";
    tv.item.lParam = 0;
    HTREEITEM root = (HTREEITEM)SendMessageW(g_bmmTree, TVM_INSERTITEMW, 0, (LPARAM)&tv);
    auto all = AppCore::inst().listBookmarks();
    std::function<void(HTREEITEM, int, int)> ins = [&](HTREEITEM parent, int pid, int depth) {
        if (depth > 8) return;
        for (auto& b : all) {
            if (!b.isFolder || b.parentId != pid) continue;
            TVINSERTSTRUCTW t2 = {};
            t2.hParent = parent;
            t2.hInsertAfter = TVI_LAST;
            t2.item.mask = TVIF_TEXT | TVIF_PARAM;
            std::wstring nm = u8to16(b.name);
            t2.item.pszText = (LPWSTR)nm.c_str();
            t2.item.lParam = b.id;
            HTREEITEM node = (HTREEITEM)SendMessageW(g_bmmTree, TVM_INSERTITEMW, 0, (LPARAM)&t2);
            ins(node, b.id, depth + 1);
        }
    };
    ins(root, 0, 0);
    SendMessageW(g_bmmTree, TVM_EXPAND, TVE_EXPAND, (LPARAM)root);
    SendMessageW(g_bmmTree, TVM_SELECTITEM, TVGN_CARET, (LPARAM)root);
}

// Gdiplus::Image → HBITMAP
static HBITMAP BmmImageToBitmap(Gdiplus::Image* img, int w, int h) {
    if (!img) return nullptr;
    BITMAPINFO bi = {};
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth = w;
    bi.bmiHeader.biHeight = -h;
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 32;
    bi.bmiHeader.biCompression = BI_RGB;
    void* bits = nullptr;
    HDC sdc = GetDC(nullptr);
    HDC mdc = CreateCompatibleDC(sdc);
    HBITMAP bmp = CreateDIBSection(mdc, &bi, DIB_RGB_COLORS, &bits, nullptr, 0);
    if (bmp && bits) {
        HGDIOBJ old = SelectObject(mdc, bmp);
        Gdiplus::Graphics g(mdc);
        g.SetInterpolationMode(Gdiplus::InterpolationModeHighQuality);
        g.SetSmoothingMode(Gdiplus::SmoothingModeHighQuality);
        g.Clear(Gdiplus::Color(0, 0, 0, 0));
        g.DrawImage(img, 0, 0, w, h);
        SelectObject(mdc, old);
    }
    DeleteDC(mdc);
    ReleaseDC(nullptr, sdc);
    return bmp;
}

// 列表数据
static void BmmFillList() {
    g_bmmRows.clear();
    g_bmmSel = -1;
    g_bmmHoverRow = -1;
    g_bmmScroll = 0;
    auto all = AppCore::inst().listBookmarks();
    std::wstring q = SugLower(TrimWs(g_bmmQuery.c_str()));
    for (auto& b : all) {
        if (q.empty()) {
            if (b.parentId != g_bmmFolder) continue;
        } else {
            std::wstring nm = SugLower(u8to16(b.name)), ur = SugLower(u8to16(b.url));
            if (nm.find(q) == std::wstring::npos && ur.find(q) == std::wstring::npos) continue;
        }
        BmmRow r;
        r.id = b.id;
        r.name = u8to16(b.name);
        r.url = u8to16(b.url);
        r.isFolder = b.isFolder;
        if (!b.isFolder) {
            auto ic = g_iconCache.find(b.id);
            if (ic != g_iconCache.end() && ic->second) r.icon = BmmImageToBitmap(ic->second, D(16), D(16));
        }
        g_bmmRows.push_back(r);
    }
    if (g_bmmCrumb)
        SetWindowTextW(g_bmmCrumb, (q.empty() ? BmmPathOf(g_bmmFolder) : L"搜索结果（全部文件夹）").c_str());
    if (g_bmmList) InvalidateRect(g_bmmList, nullptr, TRUE);
}

static bool BmmRowBookmark(int row, Bookmark& out) {
    if (row < 0 || row >= (int)g_bmmRows.size()) return false;
    int id = g_bmmRows[row].id;
    for (auto& b : AppCore::inst().listBookmarks()) if (b.id == id) { out = b; return true; }
    return false;
}

static void BmmOpenRow(int row) {
    if (row < 0 || row >= (int)g_bmmRows.size()) return;
    Bookmark b;
    if (!BmmRowBookmark(row, b)) return;
    if (b.isFolder) {
        g_bmmFolder = b.id;
        g_bmmQuery.clear();
        if (g_bmmSearch) SetWindowTextW(g_bmmSearch, L"");
        BmmFillList();
    } else {
        CreateTab(u8to16(b.url), b.platform, b.id);
        SetConsoleMode(false);
    }
}

// 绘制
static void BmmDrawRow(HDC dc, HWND h, int row, const RECT& rcRow) {
    const BmmRow& r = g_bmmRows[row];
    const bool sel = (row == g_bmmSel);
    const bool hot = (row == g_bmmHoverRow);
    if (sel || hot) {
        COLORREF bg = sel ? RGB(232, 240, 254) : BlendCol(g_chromeActive, g_chromeTextOn, 6);
        HBRUSH b = CreateSolidBrush(bg);
        FillRect(dc, &rcRow, b);
        DeleteObject(b);
    }
    RECT rc; GetClientRect(h, &rc);
    const int padL = D(16), iconS = D(16);
    const int urlX = rc.left + (rc.right - rc.left) / 2;
    int cy = (rcRow.top + rcRow.bottom) / 2;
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
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, g_chromeTextOn);
    HFONT of = (HFONT)SelectObject(dc, GetFontBm());
    RECT nr = { icX + iconS + D(10), rcRow.top, urlX - D(16), rcRow.bottom };
    DrawTextW(dc, r.name.c_str(), -1, &nr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS | DT_NOPREFIX);
    SetTextColor(dc, g_chromeTextOff);
    RECT ur = { urlX, rcRow.top, rc.right - D(52), rcRow.bottom };
    DrawTextW(dc, r.url.c_str(), -1, &ur, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS | DT_NOPREFIX);
    SelectObject(dc, of);
    if (hot) {
        SetTextColor(dc, g_chromeTextOff);
        HFONT of2 = (HFONT)SelectObject(dc, GetFontAddr());
        RECT mr = { rc.right - D(40), rcRow.top, rc.right - D(8), rcRow.bottom };
        DrawTextW(dc, L"⋮", -1, &mr, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        SelectObject(dc, of2);
    }
}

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
        int x = GET_X_LPARAM(l), y = GET_Y_LPARAM(l);
        int row = BmmRowAt(h, x, y);
        if (row >= 0 && BmmMoreHit(h, x)) {
            g_bmmSel = row;
            InvalidateRect(h, nullptr, FALSE);
            BmmListMenu(row);
            return 0;
        }
        if (row >= 0) {
            g_bmmSel = row;
            g_bmmDragFrom = row; g_bmmDragY0 = y; g_bmmDragOn = false;
            InvalidateRect(h, nullptr, FALSE);
        }
        SetFocus(h);
        return 0;
    }
    case WM_LBUTTONUP: {
        int from = g_bmmDragFrom;
        bool dragged = g_bmmDragOn;
        g_bmmDragFrom = -1;
        g_bmmDragOn = false;
        if (dragged && from >= 0) {
            int to = BmmRowAt(h, GET_X_LPARAM(l), GET_Y_LPARAM(l));
            if (to >= 0 && to != from) {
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
    }
    return DefWindowProcW(h, m, w, l);
}

// 修改/新建收藏弹窗
static void BmmEditDialog(const Bookmark* existing, int parentId) {
    BmDlgCtx r = ShowBmDlg(g_bmmWnd ? g_bmmWnd : g_hwnd, existing ? L"修改书签" : L"添加书签",
                           existing ? u8to16(existing->name) : L"",
                           existing ? u8to16(existing->url) : L"",
                           existing ? existing->parentId : parentId);
    if (!r.ok) return;
    std::wstring u = TrimWs(r.url), nm = TrimWs(r.name);
    if (u.empty()) return;
    if (u.find(L"://") == std::wstring::npos && u.find(L'.') != std::wstring::npos) u = L"https://" + u;
    if (nm.empty()) nm = u;
    if (existing) AppCore::inst().updateBookmark(existing->id, u16to8(nm), u16to8(u), existing->platform);
    else AppCore::inst().addBookmark(u16to8(nm), u16to8(u), "", r.folderId);
    BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
}

// 行菜单（Chrome 条目/文件夹两套）
static void BmmListMenu(int row) {
    Bookmark b;
    bool ok = BmmRowBookmark(row, b);
    HMENU m = CreatePopupMenu();
    if (ok && !b.isFolder) {
        AppendMenuW(m, MF_STRING, 101, L"在新标签页中打开");
        AppendMenuW(m, MF_STRING, 102, L"在新窗口中打开");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendMenuW(m, MF_STRING, 110, L"修改…");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendMenuW(m, MF_STRING, 121, L"复制");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendMenuW(m, MF_STRING, 130, L"删除");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendMenuW(m, MF_STRING, 140, L"添加网页…");
        AppendMenuW(m, MF_STRING, 141, L"添加文件夹…");
    } else if (ok && b.isFolder) {
        AppendMenuW(m, MF_STRING, 160, L"打开全部书签");
        AppendMenuW(m, MF_STRING, 161, L"在新窗口中打开全部书签");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendMenuW(m, MF_STRING, 111, L"重命名…");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendMenuW(m, MF_STRING, 121, L"复制");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendMenuW(m, MF_STRING, 130, L"删除");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendMenuW(m, MF_STRING, 140, L"添加网页…");
        AppendMenuW(m, MF_STRING, 141, L"添加文件夹…");
    } else {
        AppendMenuW(m, MF_STRING, 140, L"添加网页…");
        AppendMenuW(m, MF_STRING, 141, L"添加文件夹…");
    }
    POINT pt;
    GetCursorPos(&pt);
    int r = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_bmmWnd, nullptr);
    DestroyMenu(m);
    if (!r) return;
    if (r == 101 || r == 102) { CreateTab(u8to16(b.url), b.platform, b.id); SetConsoleMode(false); }
    else if (r == 110) BmmEditDialog(&b, b.parentId);
    else if (r == 111) {
        BmDlgCtx rr = ShowBmDlg(g_bmmWnd, L"重命名文件夹", u8to16(b.name), L"", b.parentId);
        if (rr.ok) { std::wstring nm = TrimWs(rr.name); if (!nm.empty()) AppCore::inst().renameBookmark(b.id, u16to8(nm)); }
        BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
    } else if (r == 121) { AppCore::inst().copyBookmark(b.id); BmmFillList(); RefreshBookmarkBar(); }
    else if (r == 130) {
        if (MessageBoxW(g_bmmWnd, b.isFolder ? L"删除该文件夹及其中的所有书签？" : L"删除该书签？",
                        L"书签管理器", MB_OKCANCEL | MB_ICONQUESTION) == IDOK) {
            AppCore::inst().delBookmark(b.id);
            BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
        }
    } else if (r == 160 || r == 161) {
        for (auto& x : AppCore::inst().listBookmarks())
            if (x.parentId == b.id && !x.isFolder) CreateTab(u8to16(x.url), x.platform, x.id, true);
        SetConsoleMode(false);
    } else if (r == 140) BmmEditDialog(nullptr, g_bmmFolder);
    else if (r == 141) {
        BmDlgCtx rf = ShowBmDlg(g_bmmWnd, L"添加文件夹", L"新建文件夹", L"", g_bmmFolder);
        if (rf.ok) {
            std::wstring nm = TrimWs(rf.name);
            if (nm.empty()) nm = L"新建文件夹";
            AppCore::inst().addFolder(u16to8(nm), rf.folderId);
            BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
        }
    }
}

static LRESULT CALLBACK BmmProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_CREATE: {
        HFONT fb = GetFontBm();
        g_bmmCrumb = CW(L"STATIC", L"书签栏", WS_CHILD | WS_VISIBLE, 0, 0, 10, 10, h, nullptr, nullptr, nullptr);
        SendMessageW(g_bmmCrumb, WM_SETFONT, (WPARAM)fb, TRUE);
        g_bmmSearch = CW(L"EDIT", L"", WS_CHILD | WS_VISIBLE | ES_AUTOHSCROLL | WS_BORDER, 0, 0, 10, 10, h,
                         (HMENU)(INT_PTR)9001, nullptr, nullptr);
        SendMessageW(g_bmmSearch, WM_SETFONT, (WPARAM)GetFontAddr(), TRUE);
        SendMessageW(g_bmmSearch, EM_SETCUEBANNER, TRUE, (LPARAM)L"搜索书签");
        g_bmmMore = CW(L"BUTTON", L"⋮", WS_CHILD | WS_VISIBLE | BS_PUSHBUTTON, 0, 0, 10, 10, h,
                       (HMENU)(INT_PTR)9004, nullptr, nullptr);
        SendMessageW(g_bmmMore, WM_SETFONT, (WPARAM)GetFontAddr(), TRUE);
        g_bmmTree = CW(WC_TREEVIEWW, L"", WS_CHILD | WS_VISIBLE | TVS_HASLINES | TVS_HASBUTTONS | TVS_LINESATROOT | TVS_SHOWSELALWAYS,
                       0, 0, 10, 10, h, (HMENU)(INT_PTR)9002, nullptr, nullptr);
        SendMessageW(g_bmmTree, WM_SETFONT, (WPARAM)fb, TRUE);
        // 自绘列表
        if (!g_bmmListReg) {
            WNDCLASSEXW wc = { sizeof(wc) };
            wc.lpfnWndProc = BmmListProc;
            wc.hInstance = GetModuleHandleW(nullptr);
            wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
            wc.lpszClassName = L"MEBBmList";
            RegisterClassExW(&wc);
            g_bmmListReg = true;
        }
        g_bmmList = CW(L"MEBBmList", L"", WS_CHILD | WS_VISIBLE, 0, 0, 10, 10, h,
                       (HMENU)(INT_PTR)9003, nullptr, nullptr);
        BmmFillTree();
        BmmFillList();
        return 0;
    }
    case WM_SIZE: {
        RECT rc; GetClientRect(h, &rc);
        int top = D(56), sbW = D(240);
        if (g_bmmCrumb) MoveWindow(g_bmmCrumb, D(16), D(18), D(560), D(26), TRUE);
        if (g_bmmSearch) MoveWindow(g_bmmSearch, rc.right - D(400), D(14), D(340), D(28), TRUE);
        if (g_bmmMore) MoveWindow(g_bmmMore, rc.right - D(52), D(12), D(36), D(30), TRUE);
        if (g_bmmTree) MoveWindow(g_bmmTree, 0, top, sbW, rc.bottom - top, TRUE);
        if (g_bmmList) MoveWindow(g_bmmList, sbW + D(1), top, rc.right - sbW - D(1), rc.bottom - top, TRUE);
        return 0;
    }
    case WM_NOTIFY: {
        LPNMHDR nh = (LPNMHDR)l;
        if (nh->idFrom == 9002 && nh->code == TVN_SELCHANGEDW) {
            LPNMTREEVIEWW tv = (LPNMTREEVIEWW)l;
            g_bmmFolder = (int)tv->itemNew.lParam;
            g_bmmQuery.clear();
            if (g_bmmSearch) SetWindowTextW(g_bmmSearch, L"");
            BmmFillList();
        }
        break;
    }
    case WM_COMMAND: {
        int id = LOWORD(w);
        if (id == 9004) {   // ⋮ 菜单
            HMENU m = CreatePopupMenu();
            AppendMenuW(m, MF_STRING, 1, L"添加新书签");
            AppendMenuW(m, MF_STRING, 2, L"添加新文件夹");
            AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
            AppendMenuW(m, MF_STRING, 4, L"导入书签（HTML）…");
            AppendMenuW(m, MF_STRING, 5, L"导出书签（HTML）…");
            AppendMenuW(m, MF_STRING, 3, L"返回书签栏");
            RECT br; GetWindowRect(g_bmmMore, &br);
            int r = (int)TrackPopupMenu(m, TPM_LEFTBUTTON | TPM_RETURNCMD, br.left, br.bottom, 0, h, nullptr);
            DestroyMenu(m);
            if (r == 1) BmmEditDialog(nullptr, g_bmmFolder);
            else if (r == 2) {
                BmDlgCtx rf = ShowBmDlg(h, L"添加文件夹", L"新建文件夹", L"", g_bmmFolder);
                if (rf.ok) {
                    std::wstring nm = TrimWs(rf.name);
                    if (nm.empty()) nm = L"新建文件夹";
                    AppCore::inst().addFolder(u16to8(nm), rf.folderId);
                    BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
                }
            } else if (r == 4) {
                std::wstring path;
                if (BmFileDlg(false, path)) {
                    std::string err;
                    int n = BmImportHtml(path, &err);
                    wchar_t msg[256];
                    if (n < 0) _snwprintf_s(msg, 256, _TRUNCATE, L"导入失败：%s", u8to16(err).c_str());
                    else _snwprintf_s(msg, 256, _TRUNCATE, L"已导入 %d 条书签", n);
                    MessageBoxW(h, msg, L"导入书签", MB_OK | MB_ICONINFORMATION);
                    BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
                }
            } else if (r == 5) {
                std::wstring path;
                if (BmFileDlg(true, path)) {
                    bool ok = BmExportHtml(path);
                    MessageBoxW(h, ok ? L"已导出为 Chrome 兼容的书签 HTML" : L"导出失败（无法写入文件）",
                                L"导出书签", MB_OK | MB_ICONINFORMATION);
                }
            } else if (r == 3) {
                g_bmmFolder = 0;
                g_bmmQuery.clear();
                if (g_bmmSearch) SetWindowTextW(g_bmmSearch, L"");
                BmmFillList();
            }
            return 0;
        }
        if (id == 9001 && HIWORD(w) == EN_CHANGE) {
            wchar_t buf[256] = {};
            GetWindowTextW(g_bmmSearch, buf, 256);
            g_bmmQuery = buf;
            BmmFillList();
            return 0;
        }
        break;
    }
    case WM_CLOSE:
        DestroyWindow(h);
        return 0;
    case WM_DESTROY:
        g_bmmWnd = nullptr;
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

static void ShowBmManager() {
    if (g_bmmWnd && IsWindow(g_bmmWnd)) {
        ShowWindow(g_bmmWnd, SW_SHOW);
        SetForegroundWindow(g_bmmWnd);
        return;
    }
    static bool reg = false;
    if (!reg) {
        WNDCLASSEXW wc = { sizeof(wc) };
        wc.lpfnWndProc = BmmProc;
        wc.hInstance = GetModuleHandleW(nullptr);
        wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
        wc.hbrBackground = CreateSolidBrush(g_chromeActive);
        wc.lpszClassName = L"MEBBmManager";
        RegisterClassExW(&wc);
        reg = true;
    }
    int w = D(1100), hh = D(720);
    RECT mr; GetWindowRect(g_hwnd, &mr);
    int x = mr.left + ((mr.right - mr.left) - w) / 2;
    int y = mr.top + ((mr.bottom - mr.top) - hh) / 2;
    g_bmmWnd = CreateWindowExW(0, L"MEBBmManager", L"书签管理器", WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN,
                               x, y, w, hh, g_hwnd, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (g_bmmWnd) { ShowWindow(g_bmmWnd, SW_SHOW); UpdateWindow(g_bmmWnd); }
}
