// ---------------- 书签管理器（对齐 Chrome 书签管理器：左侧树 + 右侧列表 + 搜索 + ⋮ 菜单） ----------------
static HWND g_bmmWnd = nullptr;
static HWND g_bmmTree = nullptr;
static HWND g_bmmList = nullptr;
static HWND g_bmmSearch = nullptr;
static HWND g_bmmCrumb = nullptr;
static int  g_bmmFolder = 0;            // 当前文件夹 id（0 = 书签栏根）
static std::wstring g_bmmQuery;         // 搜索词（非空 = 全库搜索）

// 收藏路径（面包屑）：书签栏 / A / B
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

// 左侧树：书签栏 + 递归子文件夹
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
    // 递归插入（深度 ≤ 8 防环）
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

// 右侧列表：当前文件夹子项（或全库搜索结果）
static void BmmFillList() {
    if (!g_bmmList) return;
    SendMessageW(g_bmmList, LVM_DELETEALLITEMS, 0, 0);
    auto all = AppCore::inst().listBookmarks();
    std::wstring q = SugLower(TrimWs(g_bmmQuery.c_str()));
    int row = 0;
    for (auto& b : all) {
        if (q.empty()) {
            if (b.parentId != g_bmmFolder) continue;
        } else {
            std::wstring nm = SugLower(u8to16(b.name)), ur = SugLower(u8to16(b.url));
            if (nm.find(q) == std::wstring::npos && ur.find(q) == std::wstring::npos) continue;
        }
        std::wstring name = u8to16(b.name);
        if (b.isFolder) name = L"📁 " + name;
        LVITEMW it = {};
        it.mask = LVIF_TEXT | LVIF_PARAM;
        it.iItem = row;
        it.iSubItem = 0;
        it.pszText = (LPWSTR)name.c_str();
        it.lParam = b.id;
        int idx = (int)SendMessageW(g_bmmList, LVM_INSERTITEMW, 0, (LPARAM)&it);
        std::wstring url = b.isFolder ? L"" : u8to16(b.url);
        LVITEMW it2 = {};
        it2.iItem = idx;
        it2.iSubItem = 1;
        it2.mask = LVIF_TEXT;
        it2.pszText = (LPWSTR)url.c_str();
        SendMessageW(g_bmmList, LVM_SETITEMW, 0, (LPARAM)&it2);
        ++row;
    }
    if (g_bmmCrumb) SetWindowTextW(g_bmmCrumb, (q.empty() ? BmmPathOf(g_bmmFolder) : L"搜索结果（全部文件夹）").c_str());
}

// 取列表中某行的收藏
static bool BmmRowBookmark(int row, Bookmark& out) {
    if (row < 0 || !g_bmmList) return false;
    LVITEMW it = {};
    it.mask = LVIF_PARAM;
    it.iItem = row;
    if (!SendMessageW(g_bmmList, LVM_GETITEMW, 0, (LPARAM)&it)) return false;
    for (auto& b : AppCore::inst().listBookmarks()) if (b.id == (int)it.lParam) { out = b; return true; }
    return false;
}

static void BmmOpenSelected() {
    int row = (int)SendMessageW(g_bmmList, LVM_GETNEXTITEM, (WPARAM)-1, LVNI_SELECTED);
    Bookmark b;
    if (!BmmRowBookmark(row, b)) return;
    if (b.isFolder) { g_bmmFolder = b.id; g_bmmQuery.clear(); if (g_bmmSearch) SetWindowTextW(g_bmmSearch, L""); BmmFillList(); }
    else { CreateTab(u8to16(b.url), b.platform, b.id); SetConsoleMode(false); }
}

// 修改/新建收藏（Chrome 的「修改…」弹窗）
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

// 列表右键菜单（Chrome 条目/文件夹两种形态）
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
    POINT pt; GetCursorPos(&pt);
    int r = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_bmmWnd, nullptr);
    DestroyMenu(m);
    if (!r) return;
    if (r == 101 || r == 102) { CreateTab(u8to16(b.url), b.platform, b.id); SetConsoleMode(false); }
    else if (r == 110) BmmEditDialog(&b, b.parentId);
    else if (r == 111) {   // 重命名文件夹
        BmDlgCtx rr = ShowBmDlg(g_bmmWnd, L"重命名文件夹", u8to16(b.name), L"", b.parentId);
        if (rr.ok) { std::wstring nm = TrimWs(rr.name); if (!nm.empty()) AppCore::inst().renameBookmark(b.id, u16to8(nm)); }
        BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
    }
    else if (r == 121) { AppCore::inst().copyBookmark(b.id); BmmFillList(); RefreshBookmarkBar(); }
    else if (r == 130) {
        if (MessageBoxW(g_bmmWnd, b.isFolder ? L"删除该文件夹及其中的所有书签？" : L"删除该书签？",
                        L"书签管理器", MB_OKCANCEL | MB_ICONQUESTION) == IDOK) {
            AppCore::inst().delBookmark(b.id);
            BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
        }
    }
    else if (r == 160 || r == 161) {
        for (auto& x : AppCore::inst().listBookmarks())
            if (x.parentId == b.id && !x.isFolder) CreateTab(u8to16(x.url), x.platform, x.id, true);
        SetConsoleMode(false);
    }
    else if (r == 140) BmmEditDialog(nullptr, g_bmmFolder);
    else if (r == 141) {   // 新建文件夹
        BmDlgCtx rr = ShowBmDlg(g_bmmWnd, L"添加文件夹", L"新建文件夹", L"", g_bmmFolder);
        if (rr.ok) {
            std::wstring nm = TrimWs(rr.name); if (nm.empty()) nm = L"新建文件夹";
            int nid = AppCore::inst().addBookmark(u16to8(nm), "", "", g_bmmFolder);
            (void)nid;
            // addBookmark 建的是普通书签；这里用 parentId + 空 url 视作文件夹（与既有数据模型一致）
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
        g_bmmTree = CW(WC_TREEVIEWW, L"", WS_CHILD | WS_VISIBLE | TVS_HASLINES | TVS_HASBUTTONS | TVS_LINESATROOT | TVS_SHOWSELALWAYS,
                       0, 0, 10, 10, h, (HMENU)(INT_PTR)9002, nullptr, nullptr);
        SendMessageW(g_bmmTree, WM_SETFONT, (WPARAM)fb, TRUE);
        g_bmmList = CW(WC_LISTVIEWW, L"", WS_CHILD | WS_VISIBLE | LVS_REPORT | LVS_SHOWSELALWAYS | LVS_SINGLESEL,
                       0, 0, 10, 10, h, (HMENU)(INT_PTR)9003, nullptr, nullptr);
        SendMessageW(g_bmmList, WM_SETFONT, (WPARAM)fb, TRUE);
        SendMessageW(g_bmmList, LVM_SETEXTENDEDLISTVIEWSTYLE, 0,
                     LVS_EX_FULLROWSELECT | LVS_EX_DOUBLEBUFFER | LVS_EX_HEADERDRAGDROP);
        {
            LVCOLUMNW c1 = {}; c1.mask = LVCF_TEXT | LVCF_WIDTH; c1.pszText = (LPWSTR)L"名称"; c1.cx = D(420);
            SendMessageW(g_bmmList, LVM_INSERTCOLUMNW, 0, (LPARAM)&c1);
            LVCOLUMNW c2 = {}; c2.mask = LVCF_TEXT | LVCF_WIDTH; c2.pszText = (LPWSTR)L"网址"; c2.cx = D(620);
            SendMessageW(g_bmmList, LVM_INSERTCOLUMNW, 1, (LPARAM)&c2);
        }
        BmmFillTree();
        BmmFillList();
        return 0;
    }
    case WM_SIZE: {
        RECT rc; GetClientRect(h, &rc);
        int top = D(56), sbW = D(240);
        if (g_bmmCrumb) MoveWindow(g_bmmCrumb, D(16), D(16), D(520), D(24), TRUE);
        if (g_bmmSearch) MoveWindow(g_bmmSearch, rc.right - D(340), D(14), D(320), D(28), TRUE);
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
        } else if (nh->idFrom == 9003 && nh->code == NM_DBLCLK) {
            BmmOpenSelected();
            return 1;
        } else if (nh->idFrom == 9003 && nh->code == NM_RCLICK) {
            int row = (int)SendMessageW(g_bmmList, LVM_GETNEXTITEM, (WPARAM)-1, LVNI_SELECTED);
            if (row < 0) {   // 点空行：取鼠标所在行
                LVHITTESTINFO ht = {};
                GetCursorPos(&ht.pt);
                ScreenToClient(g_bmmList, &ht.pt);
                row = (int)SendMessageW(g_bmmList, LVM_HITTEST, 0, (LPARAM)&ht);
            }
            BmmListMenu(row);
            return 1;
        }
        break;
    }
    case WM_COMMAND: {
        int id = LOWORD(w);
        if (id == 9001 && HIWORD(w) == EN_CHANGE) {   // 搜索
            wchar_t buf[256] = {};
            GetWindowTextW(g_bmmSearch, buf, 256);
            g_bmmQuery = buf;
            BmmFillList();
            return 0;
        }
        break;
    }
    case WM_KEYDOWN:
        if (w == VK_DELETE) {   // Chrome：列表里按 Delete 删除
            int row = (int)SendMessageW(g_bmmList, LVM_GETNEXTITEM, (WPARAM)-1, LVNI_SELECTED);
            Bookmark b;
            if (BmmRowBookmark(row, b) &&
                MessageBoxW(h, L"删除所选书签？", L"书签管理器", MB_OKCANCEL | MB_ICONQUESTION) == IDOK) {
                AppCore::inst().delBookmark(b.id);
                BmmFillTree(); BmmFillList(); RefreshBookmarkBar(); PushState();
            }
            return 0;
        }
        break;
    case WM_CTLCOLORSTATIC:
    case WM_CTLCOLOREDIT: {
        HDC dc = (HDC)w;
        SetBkColor(dc, g_chromeActive);
        SetTextColor(dc, g_chromeTextOn);
        static HBRUSH bb = nullptr;
        if (!bb) bb = CreateSolidBrush(g_chromeActive);
        return (LRESULT)bb;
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

// 打开书签管理器（单例）
static void ShowBmManager() {
    if (g_bmmWnd && IsWindow(g_bmmWnd)) {
        ShowWindow(g_bmmWnd, SW_SHOW); SetForegroundWindow(g_bmmWnd); return;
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
    int x = mr.left + ((mr.right - mr.left) - w) / 2, y = mr.top + ((mr.bottom - mr.top) - hh) / 2;
    g_bmmWnd = CreateWindowExW(0, L"MEBBmManager", L"书签管理器", WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN,
                               x, y, w, hh, g_hwnd, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (g_bmmWnd) { ShowWindow(g_bmmWnd, SW_SHOW); UpdateWindow(g_bmmWnd); }
}
