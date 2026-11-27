// ---------------- 自绘树（Chrome 文件夹树：旋转箭头 + 文件夹图标 + 淡灰选中条） ----------------
struct BmmNode {
    int id = 0;
    std::wstring name;
    int depth = 0;
    bool hasChildren = false;
    bool expanded = true;
};
static std::vector<BmmNode> g_bmmNodes;
static std::map<int, bool> g_bmmExpanded;      // folderId → 是否展开（默认展开）
static int  g_bmmTreeSel = 0;                  // 选中文件夹 id（0=书签栏）
static int  g_bmmTreeHover = -1;               // 悬停行
static int  g_bmmTreeScroll = 0;
static bool g_bmmTreeReg = false;

static int BmmTreeRowH() { return D(32); }

// 重建可见节点（按展开状态展开）
static void BmmTreeRebuild() {
    g_bmmNodes.clear();
    auto all = AppCore::inst().listBookmarks();
    // 根
    bool rootHasChild = false;
    for (auto& b : all) if (b.isFolder && b.parentId == 0) { rootHasChild = true; break; }
    BmmNode root;
    root.id = 0;
    root.name = L"书签栏";
    root.depth = 0;
    root.hasChildren = rootHasChild;
    root.expanded = true;                       // 根始终展开
    g_bmmNodes.push_back(root);

    std::function<void(int, int)> walk = [&](int pid, int depth) {
        if (depth > 8) return;
        for (auto& b : all) {
            if (!b.isFolder || b.parentId != pid) continue;
            bool kid = false;
            for (auto& c : all) if (c.isFolder && c.parentId == b.id) { kid = true; break; }
            BmmNode n;
            n.id = b.id;
            n.name = u8to16(b.name);
            n.depth = depth;
            n.hasChildren = kid;
            auto it = g_bmmExpanded.find(b.id);
            n.expanded = (it == g_bmmExpanded.end()) ? true : it->second;
            g_bmmNodes.push_back(n);
            if (kid && n.expanded) walk(b.id, depth + 1);
        }
    };
    walk(0, 1);
}

static int BmmTreeRowAt(HWND h, int x, int y) {
    int idx = (y + g_bmmTreeScroll) / BmmTreeRowH();
    if (idx < 0 || idx >= (int)g_bmmNodes.size()) return -1;
    (void)h; (void)x;
    return idx;
}

// 展开箭头命中区（行首缩进后 D(0..20)）
static bool BmmTreeArrowHit(int x, int depth) {
    int base = D(10) + depth * D(16);
    return x >= base && x < base + D(20);
}

static void BmmTreeDrawRow(HDC dc, HWND h, int i, const RECT& rr) {
    const BmmNode& n = g_bmmNodes[i];
    bool sel = (n.id == g_bmmTreeSel);
    bool hot = (i == g_bmmTreeHover);
    if (sel || hot) {
        COLORREF bg = sel ? BlendCol(g_chromeActive, g_chromeTextOn, 8) : BlendCol(g_chromeActive, g_chromeTextOn, 4);
        HBRUSH b = CreateSolidBrush(bg);
        RECT ir = { rr.left + D(6), rr.top + D(2), rr.right - D(6), rr.bottom - D(2) };
        HRGN rg = CreateRoundRectRgn(ir.left, ir.top, ir.right, ir.bottom, D(8), D(8));
        FillRgn(dc, rg, b);
        DeleteObject(rg);
        DeleteObject(b);
    }
    int x = rr.left + D(10) + n.depth * D(16);
    int cy = (rr.top + rr.bottom) / 2;
    // 展开箭头（Chrome：小三角，展开时朝下）
    if (n.hasChildren) {
        int s = D(4);
        POINT tri[3];
        if (n.expanded) { tri[0].x = x - s; tri[0].y = cy - s / 2; tri[1].x = x + s; tri[1].y = cy - s / 2; tri[2].x = x; tri[2].y = cy + s; }
        else { tri[0].x = x - s / 2; tri[0].y = cy - s; tri[1].x = x + s / 2; tri[1].y = cy + s; tri[2].x = x - s / 2; tri[2].y = cy + s; }
        HBRUSH ab = CreateSolidBrush(g_chromeTextOff);
        HGDIOBJ oa = SelectObject(dc, ab);
        Polygon(dc, tri, 3);
        SelectObject(dc, oa);
        DeleteObject(ab);
    }
    // 文件夹图标
    int ix = x + D(14);
    DrawFolderIcon(dc, ix, cy - D(7), 14, RGB(236, 190, 84), RGB(198, 145, 40));
    // 名称
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, sel ? g_chromeTextOn : g_chromeTextOff);
    HFONT of = (HFONT)SelectObject(dc, GetFontBm());
    RECT tr = { ix + D(20), rr.top, rr.right - D(8), rr.bottom };
    DrawTextW(dc, n.name.c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS | DT_NOPREFIX);
    SelectObject(dc, of);
}

static LRESULT CALLBACK BmmTreeProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        HBRUSH bg = CreateSolidBrush(g_chromeActive);
        FillRect(dc, &rc, bg);
        DeleteObject(bg);
        int rh = BmmTreeRowH();
        int first = g_bmmTreeScroll / rh;
        int last = (g_bmmTreeScroll + (rc.bottom - rc.top)) / rh + 1;
        for (int i = first; i <= last && i < (int)g_bmmNodes.size(); ++i) {
            if (i < 0) continue;
            RECT rr = { rc.left, i * rh - g_bmmTreeScroll, rc.right, (i + 1) * rh - g_bmmTreeScroll };
            if (rr.bottom < 0 || rr.top > rc.bottom) continue;
            BmmTreeDrawRow(dc, h, i, rr);
        }
        EndPaint(h, &ps);
        return 0;
    }
    case WM_ERASEBKGND:
        return 1;
    case WM_MOUSEMOVE: {
        int i = BmmTreeRowAt(h, GET_X_LPARAM(l), GET_Y_LPARAM(l));
        if (i != g_bmmTreeHover) { g_bmmTreeHover = i; InvalidateRect(h, nullptr, FALSE); }
        TRACKMOUSEEVENT tme = { sizeof(tme), TME_LEAVE, h, 0 };
        TrackMouseEvent(&tme);
        return 0;
    }
    case WM_MOUSELEAVE:
        if (g_bmmTreeHover != -1) { g_bmmTreeHover = -1; InvalidateRect(h, nullptr, FALSE); }
        return 0;
    case WM_LBUTTONDOWN: {
        int x = GET_X_LPARAM(l), y = GET_Y_LPARAM(l);
        int i = BmmTreeRowAt(h, x, y);
        if (i < 0) return 0;
        const BmmNode n = g_bmmNodes[i];
        if (n.hasChildren && BmmTreeArrowHit(x, n.depth)) {     // 点箭头：只展开/折叠
            g_bmmExpanded[n.id] = !n.expanded;
            BmmTreeRebuild();
            InvalidateRect(h, nullptr, FALSE);
            return 0;
        }
        g_bmmTreeSel = n.id;
        g_bmmFolder = n.id;
        g_bmmQuery.clear();
        if (g_bmmSearch) SetWindowTextW(g_bmmSearch, L"");
        BmmFillList();
        InvalidateRect(h, nullptr, FALSE);
        SetFocus(h);
        return 0;
    }
    case WM_LBUTTONDBLCLK: {
        int i = BmmTreeRowAt(h, GET_X_LPARAM(l), GET_Y_LPARAM(l));
        if (i >= 0 && g_bmmNodes[i].hasChildren) {
            g_bmmExpanded[g_bmmNodes[i].id] = !g_bmmNodes[i].expanded;
            BmmTreeRebuild();
            InvalidateRect(h, nullptr, FALSE);
        }
        return 0;
    }
    case WM_MOUSEWHEEL: {
        int delta = GET_WHEEL_DELTA_WPARAM(w);
        RECT rc; GetClientRect(h, &rc);
        int total = (int)g_bmmNodes.size() * BmmTreeRowH();
        int maxS = total > (rc.bottom - rc.top) ? total - (rc.bottom - rc.top) : 0;
        g_bmmTreeScroll -= (delta / WHEEL_DELTA) * BmmTreeRowH() * 3;
        if (g_bmmTreeScroll < 0) g_bmmTreeScroll = 0;
        if (g_bmmTreeScroll > maxS) g_bmmTreeScroll = maxS;
        InvalidateRect(h, nullptr, FALSE);
        return 0;
    }
    case WM_KEYDOWN: {
        int n = (int)g_bmmNodes.size();
        int cur = -1;
        for (int i = 0; i < n; ++i) if (g_bmmNodes[i].id == g_bmmTreeSel) { cur = i; break; }
        if (w == VK_DOWN && cur + 1 < n) {
            g_bmmTreeSel = g_bmmNodes[cur + 1].id; g_bmmFolder = g_bmmTreeSel; BmmFillList(); InvalidateRect(h, nullptr, FALSE);
        } else if (w == VK_UP && cur > 0) {
            g_bmmTreeSel = g_bmmNodes[cur - 1].id; g_bmmFolder = g_bmmTreeSel; BmmFillList(); InvalidateRect(h, nullptr, FALSE);
        } else if (w == VK_LEFT && cur >= 0) {
            if (g_bmmNodes[cur].expanded && g_bmmNodes[cur].hasChildren) {
                g_bmmExpanded[g_bmmNodes[cur].id] = false; BmmTreeRebuild(); InvalidateRect(h, nullptr, FALSE);
            }
        } else if (w == VK_RIGHT && cur >= 0) {
            if (!g_bmmNodes[cur].expanded && g_bmmNodes[cur].hasChildren) {
                g_bmmExpanded[g_bmmNodes[cur].id] = true; BmmTreeRebuild(); InvalidateRect(h, nullptr, FALSE);
            }
        }
        return 0;
    }
    }
    return DefWindowProcW(h, m, w, l);
}
