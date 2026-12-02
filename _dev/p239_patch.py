# -*- coding: utf-8 -*-
"""p239: 收藏夹子文件夹下拉改为自绘 Material 弹窗
     —— 支持条目右键菜单 + 弹窗内拖动排序（写回 bookmarks.sort）
替换原先的 TrackPopupMenu 原生菜单（丑、无右键、不能拖）。"""
import io, sys
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, encoding='utf-8', newline='').read()
n = 0

BLOCK = r'''
// ==================== 收藏夹子文件夹下拉（自绘 Material 弹窗） ====================
// 替代原生的 TrackPopupMenu：圆角卡片 + hover 药丸 + favicon + 子文件夹箭头，
// 支持条目右键菜单与弹窗内拖动排序（写回 bookmarks.sort）。
// 说明：Chrome 是"多层子菜单并列"，此处用「单窗 + 返回行」的等价交互，实现更稳。
static HWND g_bmPopWnd = nullptr;
static int  g_bmPopFolder = 0;                       // 当前展示的文件夹 id（0=顶级收藏栏根）
static std::vector<Bookmark> g_bmPopItems;           // 当前层子项（按 sort 排好）
static int  g_bmPopHot = -1;                         // hover / 键盘选中行（-1 无）
static int  g_bmPopDragFrom = -1, g_bmPopDropAt = -1;// 拖动源 / 插入位置
static bool g_bmPopDragging = false;
static POINT g_bmPopDownPt = { 0, 0 };
static RECT g_bmPopRc = { 0, 0, 0, 0 };
static int  g_bmPopTop = 0;                          // 内容区首个条目在客户区的 y

static const int BMPOP_ROWH = 30;      // 行高（设计像素）
static const int BMPOP_PAD  = 6;       // 内边距
static bool BmPopIsTop() { return g_bmPopFolder == 0; }
static int  BmPopHeadRows() { return BmPopIsTop() ? 0 : 1; }   // 非顶级多一行「返回上级」

static void BmPopLoad() {
    g_bmPopItems.clear();
    auto all = AppCore::inst().listBookmarks();
    for (auto& b : all) if (b.parentId == g_bmPopFolder) g_bmPopItems.push_back(b);
    std::sort(g_bmPopItems.begin(), g_bmPopItems.end(), [](const Bookmark& a, const Bookmark& b) {
        if (a.sort != b.sort) return a.sort < b.sort;
        return a.id < b.id;
    });
    for (auto& b : g_bmPopItems) if (!b.isFolder) EnsureIcon(b.id);   // 只读本地缓存
}

static void BmPopHide();

static void BmPopSize(POINT anchor) {
    HDC sdc = GetDC(g_hwnd);
    HFONT of = (HFONT)SelectObject(sdc, GetFontBm());
    int maxW = D(160);
    for (auto& b : g_bmPopItems) {
        SIZE sz = {};
        std::wstring nm = u8to16(b.name);
        GetTextExtentPoint32W(sdc, nm.c_str(), (int)nm.size(), &sz);
        if (sz.cx + D(26 + 18 + 34) > maxW) maxW = sz.cx + D(26 + 18 + 34);
    }
    SelectObject(sdc, of);
    ReleaseDC(g_hwnd, sdc);
    int w = min(maxW, D(420));
    int rows = (int)g_bmPopItems.size();
    int h = D(BMPOP_PAD * 2) + rows * D(BMPOP_ROWH) + D(2);
    if (!BmPopIsTop()) h += D(BMPOP_ROWH);            // 返回行
    if (rows == 0) h = D(BMPOP_PAD * 2 + BMPOP_ROWH);
    MONITORINFO mi = { sizeof(mi) };
    HMONITOR mon = MonitorFromPoint(anchor, MONITOR_DEFAULTTONEAREST);
    GetMonitorInfoW(mon, &mi);
    int x = anchor.x, y = anchor.y;
    if (x + w > mi.rcWork.right) x = mi.rcWork.right - w - D(4);
    if (y + h > mi.rcWork.bottom) y = anchor.y - h - D(28);   // 放不下就翻到上方
    if (y < mi.rcWork.top) y = mi.rcWork.top + D(4);
    if (x < mi.rcWork.left) x = mi.rcWork.left + D(4);
    SetWindowPos(g_bmPopWnd, HWND_TOPMOST, x, y, w, h, SWP_NOACTIVATE);
    GetWindowRect(g_bmPopWnd, &g_bmPopRc);
}

static LRESULT CALLBACK BmPopProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_ERASEBKGND: return 1;                     // 全自绘，禁擦背景
    case WM_PAINT: {
        PAINTSTRUCT ps2;
        HDC dc0 = BeginPaint(h, &ps2);
        RECT rc; GetClientRect(h, &rc);
        ChromeBuf cb; cb.begin(dc0, rc);
        HDC dc = cb.mem;
        {   // 卡片底 + 1px 边框（圆角）
            HRGN rr = CreateRoundRectRgn(0, 0, rc.right + 1, rc.bottom + 1, D(20), D(20));
            HBRUSH bb = CreateSolidBrush(g_chromeActive);
            FillRgn(dc, rr, bb);
            DeleteObject(bb);
            DeleteObject(rr);
            HPEN pen = CreatePen(PS_SOLID, max(1, D(1)), g_themeSep);
            HPEN op = (HPEN)SelectObject(dc, pen);
            HBRUSH ob = (HBRUSH)SelectObject(dc, GetStockObject(NULL_BRUSH));
            RoundRect(dc, 0, 0, rc.right - 1, rc.bottom - 1, D(20), D(20));
            SelectObject(dc, op); SelectObject(dc, ob);
            DeleteObject(pen);
        }
        SetBkMode(dc, TRANSPARENT);
        int rowH = D(BMPOP_ROWH);
        int y = D(BMPOP_PAD);
        // 返回行（非顶级）
        if (!BmPopIsTop()) {
            RECT r = { D(BMPOP_PAD), y, rc.right - D(BMPOP_PAD), y + rowH };
            bool hot = (g_bmPopHot == -2);
            if (hot) {
                HRGN hr = CreateRoundRectRgn(r.left, r.top + D(1), r.right, r.bottom - D(1), D(12), D(12));
                HBRUSH hb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 8));
                FillRgn(dc, hr, hb); DeleteObject(hb); DeleteObject(hr);
            }
            SetTextColor(dc, g_chromeTextOff);
            HFONT of = (HFONT)SelectObject(dc, GetFontBm());
            RECT tr = r; tr.left += D(12);
            DrawTextW(dc, L"\u25C2  返回上级", -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE);
            SelectObject(dc, of);
            y += rowH;
        }
        g_bmPopTop = y;
        // 条目
        if (g_bmPopItems.empty()) {
            RECT r = { D(BMPOP_PAD), y, rc.right - D(BMPOP_PAD), y + rowH };
            SetTextColor(dc, g_chromeTextOff);
            HFONT of = (HFONT)SelectObject(dc, GetFontBm());
            RECT tr = r; tr.left += D(12);
            DrawTextW(dc, L"（空文件夹）", -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE);
            SelectObject(dc, of);
        }
        for (int i = 0; i < (int)g_bmPopItems.size(); i++) {
            const Bookmark& b = g_bmPopItems[i];
            RECT r = { D(BMPOP_PAD), y, rc.right - D(BMPOP_PAD), y + rowH };
            bool hot = (g_bmPopHot == i) && !g_bmPopDragging;
            if (hot) {
                HRGN hr = CreateRoundRectRgn(r.left, r.top + D(1), r.right, r.bottom - D(1), D(12), D(12));
                HBRUSH hb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 8));
                FillRgn(dc, hr, hb); DeleteObject(hb); DeleteObject(hr);
            }
            if (g_bmPopDragging && g_bmPopDropAt == i) {   // 插入位置指示线
                HPEN ip = CreatePen(PS_SOLID, max(2, D(2)), g_chromeAcc);
                HPEN op = (HPEN)SelectObject(dc, ip);
                MoveToEx(dc, r.left + D(8), r.top, nullptr);
                LineTo(dc, r.right - D(8), r.top);
                SelectObject(dc, op); DeleteObject(ip);
            }
            int icX = r.left + D(10), icY = r.top + (rowH - D(16)) / 2;
            if (b.isFolder) {
                DrawFolderIcon(dc, icX, icY, 16, RGB(236, 190, 84), RGB(198, 145, 40));
            } else {
                Gdiplus::Image* ic = nullptr;
                auto it = g_iconCache.find(b.id);
                if (it != g_iconCache.end()) ic = it->second;
                if (ic) {
                    Gdiplus::Graphics g(dc);
                    g.SetInterpolationMode(Gdiplus::InterpolationModeHighQuality);
                    g.DrawImage(ic, (INT)icX, (INT)icY, D(16), D(16));
                }
            }
            HFONT of = (HFONT)SelectObject(dc, GetFontBm());
            SetTextColor(dc, g_chromeTextOn);
            RECT tr = { r.left + D(32), r.top, r.right - D(20), r.bottom };
            DrawTextW(dc, u8to16(b.name).c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
            SelectObject(dc, of);
            if (b.isFolder) {                              // 子文件夹箭头
                SetTextColor(dc, g_chromeTextOff);
                HFONT of2 = (HFONT)SelectObject(dc, GetFontBm());
                RECT ar = { r.right - D(20), r.top, r.right - D(6), r.bottom };
                DrawTextW(dc, L"\u25B8", -1, &ar, DT_RIGHT | DT_VCENTER | DT_SINGLELINE);
                SelectObject(dc, of2);
            }
            y += rowH;
        }
        cb.end();
        EndPaint(h, &ps2);
        return 0;
    }
    case WM_MOUSEMOVE: {
        int y = GET_Y_LPARAM(l), x = GET_X_LPARAM(l);
        POINT pt = { x, y };
        int rowH = D(BMPOP_ROWH);
        int idx = -1;
        if (!BmPopIsTop() && pt.y >= D(BMPOP_PAD) && pt.y < D(BMPOP_PAD) + rowH) idx = -2;
        else if (pt.y >= g_bmPopTop) {
            int i = (pt.y - g_bmPopTop) / rowH;
            if (i >= 0 && i < (int)g_bmPopItems.size()) idx = i;
        }
        if (g_bmPopHot != idx) { g_bmPopHot = idx; InvalidateRect(h, nullptr, FALSE); }
        if ((w & MK_LBUTTON) && g_bmPopDragFrom >= 0 && !g_bmPopDragging) {
            if (abs(x - g_bmPopDownPt.x) > D(6) || abs(y - g_bmPopDownPt.y) > D(6))
                g_bmPopDragging = true;
        }
        if (g_bmPopDragging) {
            int at = (int)g_bmPopItems.size();
            if (pt.y >= g_bmPopTop) {
                int i = (pt.y - g_bmPopTop) / rowH;
                at = (i < 0) ? 0 : (i > (int)g_bmPopItems.size() ? (int)g_bmPopItems.size() : i);
            } else at = 0;
            if (g_bmPopDropAt != at) { g_bmPopDropAt = at; InvalidateRect(h, nullptr, FALSE); }
            SetCursor(LoadCursorW(nullptr, IDC_SIZEALL));
        }
        return 0;
    }
    case WM_LBUTTONDOWN:
        SetCapture(h);
        g_bmPopDownPt.x = GET_X_LPARAM(l); g_bmPopDownPt.y = GET_Y_LPARAM(l);
        g_bmPopDragFrom = (g_bmPopHot >= 0) ? g_bmPopHot : -1;
        g_bmPopDragging = false; g_bmPopDropAt = -1;
        return 0;
    case WM_LBUTTONUP: {
        ReleaseCapture();
        bool wasDrag = g_bmPopDragging;
        int from = g_bmPopDragFrom, to = g_bmPopDropAt;
        g_bmPopDragging = false; g_bmPopDragFrom = -1; g_bmPopDropAt = -1;
        if (wasDrag && from >= 0 && to >= 0 && from < (int)g_bmPopItems.size()) {
            // 弹窗内排序：重排 sort 并写库
            if (to > from) to--;
            if (to >= 0 && to != from) {
                Bookmark mv = g_bmPopItems[from];
                std::vector<Bookmark> re2 = g_bmPopItems;
                re2.erase(re2.begin() + from);
                if (to > (int)re2.size()) to = (int)re2.size();
                re2.insert(re2.begin() + to, mv);
                for (int i2 = 0; i2 < (int)re2.size(); i2++)
                    AppCore::inst().moveBookmark(re2[i2].id, i2, g_bmPopFolder);
                BmPopLoad();
                RefreshBookmarkBar();
                PushState();
                MobileDebug("bm-pop: reordered");
            }
            InvalidateRect(h, nullptr, FALSE);
            return 0;
        }
        int idx = g_bmPopHot;
        if (idx == -2) {                        // 返回上级
            g_bmPopFolder = 0;
            BmPopLoad();
            POINT anchor = { g_bmPopRc.left, g_bmPopRc.top };
            BmPopSize(anchor);
            InvalidateRect(h, nullptr, FALSE);
            return 0;
        }
        if (idx >= 0 && idx < (int)g_bmPopItems.size()) {
            Bookmark b = g_bmPopItems[idx];
            if (b.isFolder) {                   // 进入子文件夹
                g_bmPopFolder = b.id;
                BmPopLoad();
                POINT anchor = { g_bmPopRc.left, g_bmPopRc.top };
                BmPopSize(anchor);
                InvalidateRect(h, nullptr, FALSE);
                return 0;
            }
            BmPopHide();
            OpenBmById(b.id);
            return 0;
        }
        // 点在卡片空白处 → 关闭
        BmPopHide();
        return 0;
    }
    case WM_RBUTTONUP: {                        // 条目右键：Chrome 同款书签菜单
        int idx = g_bmPopHot;
        if (idx >= 0 && idx < (int)g_bmPopItems.size()) {
            int bmId = g_bmPopItems[idx].id;
            BmPopHide();
            PostMessageW(g_hwnd, WM_APP_BM_MENU, (WPARAM)bmId, 0);
        } else {
            BmPopHide();
        }
        return 0;
    }
    case WM_KEYDOWN:
        if (w == VK_ESCAPE) { BmPopHide(); return 0; }
        if (w == VK_DOWN) {
            int nRows = (int)g_bmPopItems.size() + (BmPopIsTop() ? 0 : 1);
            if (nRows > 0) {
                int cur = (g_bmPopHot == -2) ? -2 : g_bmPopHot;
                int nxt = (cur < 0) ? (BmPopIsTop() ? 0 : -2) : cur + 1;
                if (BmPopIsTop() && nxt >= (int)g_bmPopItems.size()) nxt = (int)g_bmPopItems.size() - 1;
                if (!BmPopIsTop() && nxt >= (int)g_bmPopItems.size()) nxt = (int)g_bmPopItems.size() - 1;
                if (nxt < -2) nxt = -2;
                g_bmPopHot = nxt;
                InvalidateRect(h, nullptr, FALSE);
            }
            return 0;
        }
        if (w == VK_UP) { g_bmPopHot = BmPopIsTop() ? 0 : -2; InvalidateRect(h, nullptr, FALSE); return 0; }
        if (w == VK_RETURN) {
            int idx = g_bmPopHot;
            if (idx >= 0 && idx < (int)g_bmPopItems.size()) {
                Bookmark b = g_bmPopItems[idx];
                if (b.isFolder) { g_bmPopFolder = b.id; BmPopLoad(); POINT a = { g_bmPopRc.left, g_bmPopRc.top }; BmPopSize(a); InvalidateRect(h, nullptr, FALSE); }
                else { BmPopHide(); OpenBmById(b.id); }
            }
            return 0;
        }
        return 0;
    case WM_LBUTTONDBLCLK:
        return 0;
    case WM_ACTIVATE:
        if (LOWORD(w) == WA_INACTIVE) BmPopHide();
        return 0;
    case WM_KILLFOCUS:
        BmPopHide();
        return 0;
    case WM_DESTROY:
        if (g_bmPopWnd == h) g_bmPopWnd = nullptr;
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

static void BmPopHide() {
    if (!g_bmPopWnd) return;
    if (GetCapture() == g_bmPopWnd) ReleaseCapture();
    DestroyWindow(g_bmPopWnd);
    g_bmPopWnd = nullptr;
    g_bmPopHot = -1; g_bmPopDragging = false;
    g_bmPopDragFrom = -1; g_bmPopDropAt = -1;
}

static void BmPopShow(int folderId, POINT anchor) {
    BmPopHide();
    WNDCLASSEXW wc = { sizeof(wc) };
    wc.lpfnWndProc = BmPopProc;
    wc.hInstance = GetModuleHandleW(nullptr);
    wc.lpszClassName = L"MEBBmPop";
    wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
    RegisterClassExW(&wc);                       // 重复注册返回 0，无妨
    g_bmPopFolder = folderId;
    BmPopLoad();
    g_bmPopHot = -1;
    g_bmPopWnd = CreateWindowExW(WS_EX_TOOLWINDOW | WS_EX_TOPMOST, L"MEBBmPop", L"",
                                 WS_POPUP, 0, 0, 10, 10, g_hwnd, nullptr,
                                 GetModuleHandleW(nullptr), nullptr);
    if (!g_bmPopWnd) return;
    BmPopSize(anchor);
    ShowWindow(g_bmPopWnd, SW_SHOWNA);
    InvalidateRect(g_bmPopWnd, nullptr, FALSE);
    UpdateWindow(g_bmPopWnd);
    SetCapture(g_bmPopWnd);
    SetFocus(g_bmPopWnd);          // 键盘 ↑↓/Enter/Esc 可用
    MobileDebug(("bm-pop: show folder=" + std::to_string(folderId) +
                 " items=" + std::to_string(g_bmPopItems.size())).c_str());
}

'''

# 1) 插入自绘弹窗整块（放在主窗口 WndProc 之前，即 BmPopShow 依赖的助手都已定义之后）
anchor = 'void HandlePanelMessage(const std::string& msg) {'
if s.count(anchor) == 1:
    # 放在 HandlePanelMessage 之前会早于 ChromeBuf？ChromeBuf 定义在 ChromeDrawItem 前（更早），OK
    s = s.replace(anchor, BLOCK + anchor, 1); n += 1; print('[ok] 插入自绘弹窗实现')
else:
    print('[FAIL] 插入锚点 count=%d' % s.count(anchor))

# 2) 替换文件夹单击处理：改用自绘弹窗
old = '''    case WM_APP_BM_FOLDER_DROP: {     // 文件夹单击：Chrome 风格下拉
        int folderId = (int)wp;
        auto all = AppCore::inst().listBookmarks();
        Bookmark self{};
        bool found = false;
        for (auto& b : all) if (b.id == folderId) { self = b; found = true; break; }
        if (!found) return 0;
        POINT pt; GetCursorPos(&pt);
        HMENU m = CreatePopupMenu();
        AppendMenuW(m, MF_STRING, 7, L"打开全部书签（新标签页）");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        BuildBmMenu(m, folderId);
        if (GetMenuItemCount(m) <= 2) AppendMenuW(m, MF_STRING | MF_GRAYED, 0, L"（空文件夹）");
        int r = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_hwnd, nullptr);
        DestroyMenu(m);
        if (r == 7) {
            for (auto& x : all) if (x.parentId == folderId && !x.isFolder)
                CreateTab(u8to16(x.url), x.platform, x.id, true);
            SetConsoleMode(false);
        } else if (r >= BM_MENU_ID) {
            OpenBmById(r - BM_MENU_ID);
        }
        return 0;
    }'''
new = '''    case WM_APP_BM_FOLDER_DROP: {     // 文件夹单击：自绘 Material 下拉（支持条目右键 + 拖动排序）
        int folderId = (int)wp;
        auto all = AppCore::inst().listBookmarks();
        bool found = false;
        for (auto& b : all) if (b.id == folderId) { found = true; break; }
        if (!found) return 0;
        // 锚点：该文件夹按钮的左下角
        POINT anchor = { 0, 0 };
        GetCursorPos(&anchor);
        for (int i = 0; i < (int)all.size(); i++) {
            if (all[i].id != folderId) continue;
            if (HWND fb = GetDlgItem(g_hwnd, ID_BM_BASE + i)) {
                RECT fr; GetWindowRect(fb, &fr);
                anchor.x = fr.left; anchor.y = fr.bottom + D(2);
            }
            break;
        }
        BmPopShow(folderId, anchor);
        return 0;
    }'''
if s.count(old) == 1:
    s = s.replace(old, new, 1); n += 1; print('[ok] 文件夹单击改走自绘弹窗')
else:
    print('[FAIL] FOLDER_DROP 锚点 count=%d' % s.count(old))

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('共 %d 处' % n)
sys.exit(0 if n == 2 else 1)
