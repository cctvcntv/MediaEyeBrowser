# -*- coding: utf-8 -*-
"""p240: 三处修正
  ① 收藏夹弹窗锚点改为「文件夹按钮正下方」（原来按全量列表取下标 → 取错按钮，退回鼠标位置）
  ② 收藏栏 » 溢出面板改用同一套自绘弹窗（BmPop 列表模式）
  ③ 右键菜单统一改为自绘（MEBMenu）：标签右键 / 收藏栏条目右键 / 弹窗条目右键 / »
     做法：仍用原 CreatePopupMenu 组菜单（业务代码零改动），只把「显示」换成自绘菜单读取 HMENU 项。
"""
import io, sys
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, encoding='utf-8', newline='').read()
n = 0

# ---------------------------------------------------------------- 1) 自绘菜单 MEBMenu
MENU = r'''
// ==================== 自绘右键菜单（MEBMenu） ====================
// 复用原有 CreatePopupMenu 组好的项（业务逻辑零改动），只把「显示」换成自绘：
// 圆角卡片 + hover 药丸 + 分隔线 + 灰化项，与工作台/收藏夹弹窗同一套视觉。
struct MeMenuItem { std::wstring text; int id; bool enabled; bool sep; };
static std::vector<MeMenuItem> g_meItems;
static int  g_meHot = -1, g_meResult = 0;
static bool g_meDone = false;
static HWND g_meWnd = nullptr;
static RECT g_meRc = { 0, 0, 0, 0 };
static const int MEMENU_ROWH = 28, MEMENU_PAD = 6;

static void MeMenuFromHMENU(HMENU m, std::vector<MeMenuItem>& out) {
    out.clear();
    int cnt = GetMenuItemCount(m);
    for (int i = 0; i < cnt; i++) {
        UINT st = GetMenuState(m, i, MF_BYPOSITION);
        if (st == (UINT)-1) continue;
        MeMenuItem it{};
        if (st & MF_SEPARATOR) { it.sep = true; it.id = 0; it.enabled = false; out.push_back(it); continue; }
        wchar_t buf[256] = {};
        GetMenuStringW(m, i, buf, 255, MF_BYPOSITION);
        it.text = buf;
        it.id = (int)GetMenuItemID(m, i);
        it.enabled = (st & (MF_GRAYED | MF_DISABLED)) == 0;
        out.push_back(it);
    }
}

static LRESULT CALLBACK MeMenuProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_ERASEBKGND: return 1;
    case WM_PAINT: {
        PAINTSTRUCT ps2;
        HDC dc0 = BeginPaint(h, &ps2);
        RECT rc; GetClientRect(h, &rc);
        ChromeBuf cb; cb.begin(dc0, rc);
        HDC dc = cb.mem;
        {   HRGN rr = CreateRoundRectRgn(0, 0, rc.right + 1, rc.bottom + 1, D(18), D(18));
            HBRUSH bb = CreateSolidBrush(g_chromeActive);
            FillRgn(dc, rr, bb); DeleteObject(bb); DeleteObject(rr);
            HPEN pen = CreatePen(PS_SOLID, max(1, D(1)), g_themeSep);
            HPEN op = (HPEN)SelectObject(dc, pen);
            HBRUSH ob = (HBRUSH)SelectObject(dc, GetStockObject(NULL_BRUSH));
            RoundRect(dc, 0, 0, rc.right - 1, rc.bottom - 1, D(18), D(18));
            SelectObject(dc, op); SelectObject(dc, ob); DeleteObject(pen);
        }
        SetBkMode(dc, TRANSPARENT);
        int y = D(MEMENU_PAD), rowH = D(MEMENU_ROWH);
        HFONT of = (HFONT)SelectObject(dc, GetFontBm());
        for (int i = 0; i < (int)g_meItems.size(); i++) {
            const MeMenuItem& it = g_meItems[i];
            if (it.sep) {
                HPEN sp = CreatePen(PS_SOLID, max(1, D(1)), g_themeSep);
                HPEN op = (HPEN)SelectObject(dc, sp);
                MoveToEx(dc, D(MEMENU_PAD) + D(6), y + D(4), nullptr);
                LineTo(dc, rc.right - D(MEMENU_PAD) - D(6), y + D(4));
                SelectObject(dc, op); DeleteObject(sp);
                y += D(9);
                continue;
            }
            RECT r = { D(MEMENU_PAD), y, rc.right - D(MEMENU_PAD), y + rowH };
            if (i == g_meHot && it.enabled) {
                HRGN hr = CreateRoundRectRgn(r.left, r.top + D(1), r.right, r.bottom - D(1), D(10), D(10));
                HBRUSH hb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 8));
                FillRgn(dc, hr, hb); DeleteObject(hb); DeleteObject(hr);
            }
            SetTextColor(dc, it.enabled ? g_chromeTextOn : BlendCol(g_chromeTextOn, g_chromeActive, 55));
            RECT tr = r; tr.left += D(12);
            DrawTextW(dc, it.text.c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE);
            y += rowH;
        }
        SelectObject(dc, of);
        cb.end();
        EndPaint(h, &ps2);
        return 0;
    }
    case WM_MOUSEMOVE: {
        int y = GET_Y_LPARAM(l);
        int rowH = D(MEMENU_ROWH), pad = D(MEMENU_PAD);
        int hot = -1, cur = pad;
        for (int i = 0; i < (int)g_meItems.size(); i++) {
            int hh = g_meItems[i].sep ? D(9) : rowH;
            if (y >= cur && y < cur + hh) { hot = g_meItems[i].sep ? -1 : i; break; }
            cur += hh;
        }
        if (hot != g_meHot) { g_meHot = hot; InvalidateRect(h, nullptr, FALSE); }
        return 0;
    }
    case WM_LBUTTONUP: {
        int idx = -1, cur = D(MEMENU_PAD), y = GET_Y_LPARAM(l);
        for (int i = 0; i < (int)g_meItems.size(); i++) {
            int hh = g_meItems[i].sep ? D(9) : D(MEMENU_ROWH);
            if (y >= cur && y < cur + hh) { idx = i; break; }
            cur += hh;
        }
        if (idx >= 0 && !g_meItems[idx].sep && g_meItems[idx].enabled) {
            g_meResult = g_meItems[idx].id;
            g_meDone = true;
        } else if (idx < 0) {
            g_meResult = 0; g_meDone = true;
        }
        return 0;
    }
    case WM_RBUTTONUP: g_meResult = 0; g_meDone = true; return 0;
    case WM_KEYDOWN:
        if (w == VK_ESCAPE) { g_meResult = 0; g_meDone = true; }
        else if (w == VK_DOWN || w == VK_UP) {
            int dir = (w == VK_DOWN) ? 1 : -1;
            int i = g_meHot;
            for (int k = 0; k < (int)g_meItems.size(); k++) {
                i += dir;
                if (i < 0) i = (int)g_meItems.size() - 1;
                if (i >= (int)g_meItems.size()) i = 0;
                if (!g_meItems[i].sep && g_meItems[i].enabled) break;
            }
            g_meHot = i; InvalidateRect(h, nullptr, FALSE);
        } else if (w == VK_RETURN) {
            if (g_meHot >= 0 && g_meHot < (int)g_meItems.size() && g_meItems[g_meHot].enabled) {
                g_meResult = g_meItems[g_meHot].id; g_meDone = true;
            }
        }
        return 0;
    case WM_ACTIVATE:
        if (LOWORD(w) == WA_INACTIVE) { g_meResult = 0; g_meDone = true; }
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

// 显示自绘菜单并返回选中 id（0=取消）。pt 为屏幕坐标锚点（菜单左上角附近）
static int MeMenuRun(std::vector<MeMenuItem> items, POINT pt) {
    if (items.empty()) return 0;
    static bool clsReg = false;
    if (!clsReg) {
        WNDCLASSEXW wc = { sizeof(wc) };
        wc.lpfnWndProc = MeMenuProc;
        wc.hInstance = GetModuleHandleW(nullptr);
        wc.lpszClassName = L"MEBMenu";
        wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
        RegisterClassExW(&wc);
        clsReg = true;
    }
    g_meItems = items; g_meHot = -1; g_meResult = 0; g_meDone = false;
    // 尺寸
    HDC sdc = GetDC(g_hwnd);
    HFONT of = (HFONT)SelectObject(sdc, GetFontBm());
    int maxW = D(120), rows = 0, seps = 0;
    for (auto& it : items) {
        if (it.sep) { seps++; continue; }
        rows++;
        SIZE sz = {};
        GetTextExtentPoint32W(sdc, it.text.c_str(), (int)it.text.size(), &sz);
        if (sz.cx + D(38) > maxW) maxW = sz.cx + D(38);
    }
    SelectObject(sdc, of);
    ReleaseDC(g_hwnd, sdc);
    int w = min(maxW, D(420));
    int h = D(MEMENU_PAD * 2) + rows * D(MEMENU_ROWH) + seps * D(9) + D(2);
    MONITORINFO mi = { sizeof(mi) };
    GetMonitorInfoW(MonitorFromPoint(pt, MONITOR_DEFAULTTONEAREST), &mi);
    int x = pt.x, y = pt.y;
    if (x + w > mi.rcWork.right) x = mi.rcWork.right - w - D(4);
    if (y + h > mi.rcWork.bottom) y = pt.y - h;
    if (y < mi.rcWork.top) y = mi.rcWork.top + D(4);
    if (x < mi.rcWork.left) x = mi.rcWork.left + D(4);
    g_meWnd = CreateWindowExW(WS_EX_TOOLWINDOW | WS_EX_TOPMOST, L"MEBMenu", L"", WS_POPUP,
                              x, y, w, h, g_hwnd, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (!g_meWnd) return 0;
    HRGN rg = CreateRoundRectRgn(0, 0, w + 1, h + 1, D(18), D(18));
    SetWindowRgn(g_meWnd, rg, TRUE);
    ShowWindow(g_meWnd, SW_SHOWNA);
    InvalidateRect(g_meWnd, nullptr, FALSE);
    UpdateWindow(g_meWnd);
    SetCapture(g_meWnd);
    SetFocus(g_meWnd);
    MSG msg;
    while (!g_meDone && GetMessageW(&msg, nullptr, 0, 0)) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    if (GetCapture() == g_meWnd) ReleaseCapture();
    DestroyWindow(g_meWnd);
    g_meWnd = nullptr;
    return g_meResult;
}
// 由 HMENU 直接弹出（业务代码仍用 CreatePopupMenu，视觉已自绘）
static int MeMenuRunFrom(HMENU m, POINT pt) {
    std::vector<MeMenuItem> items;
    MeMenuFromHMENU(m, items);
    return MeMenuRun(items, pt);
}

'''
anchor = '// ==================== 收藏夹子文件夹下拉（自绘 Material 弹窗） ===================='
if s.count(anchor) == 1:
    s = s.replace(anchor, MENU + anchor, 1); n += 1; print('[ok] 插入自绘菜单 MEBMenu')
else:
    print('[FAIL] MeMenu 锚点 count=%d' % s.count(anchor))

# ---------------------------------------------------------------- 2) 弹窗列表模式（» 溢出复用）
a = '''static std::vector<int> g_bmPopStack;                // 进入子文件夹的导航栈（空=当前即入口文件夹）'''
b = '''static std::vector<int> g_bmPopStack;                // 进入子文件夹的导航栈（空=当前即入口文件夹）
static std::vector<int> g_bmPopListIds;               // 列表模式：显式 id 列表（» 溢出菜单用）
static bool g_bmPopListMode = false;'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] 弹窗加列表模式状态')
else:
    print('[FAIL] 列表模式锚点 count=%d' % s.count(a))

a = '''static void BmPopLoad() {
    g_bmPopItems.clear();
    auto all = AppCore::inst().listBookmarks();
    for (auto& b : all) if (b.parentId == g_bmPopFolder) g_bmPopItems.push_back(b);'''
b = '''static void BmPopLoad() {
    g_bmPopItems.clear();
    auto all = AppCore::inst().listBookmarks();
    if (g_bmPopListMode) {                       // 列表模式：按给定 id 顺序
        for (int id : g_bmPopListIds)
            for (auto& b : all) if (b.id == id) { g_bmPopItems.push_back(b); break; }
        for (auto& b : g_bmPopItems) if (!b.isFolder) EnsureIcon(b.id);
        return;
    }
    for (auto& b : all) if (b.parentId == g_bmPopFolder) g_bmPopItems.push_back(b);'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] BmPopLoad 支持列表模式')
else:
    print('[FAIL] BmPopLoad 锚点 count=%d' % s.count(a))

a = '''    g_bmPopFolder = folderId;
    g_bmPopStack.clear();'''
b = '''    g_bmPopFolder = folderId;
    g_bmPopListMode = false;
    g_bmPopListIds.clear();
    g_bmPopStack.clear();'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] 打开文件夹时退出列表模式')
else:
    print('[FAIL] 清列表模式锚点 count=%d' % s.count(a))

# 列表模式：禁止拖动排序（顺序由调用方决定）
a = '''        if (wasDrag && from >= 0 && to >= 0 && from < (int)g_bmPopItems.size()) {'''
b = '''        if (wasDrag && from >= 0 && to >= 0 && from < (int)g_bmPopItems.size() && !g_bmPopListMode) {'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] 列表模式禁用拖动排序')
else:
    print('[FAIL] 拖动守卫锚点 count=%d' % s.count(a))

# 新增 BmPopShowList（放在 BmPopShow 之后）
a = '''static void BmPopShow(int folderId, POINT anchor) {'''
b = '''// 列表模式：把一组收藏（如 » 溢出的那些）用同一套自绘弹窗展示
static void BmPopShowList(const std::vector<int>& ids, POINT anchor) {
    if (ids.empty()) return;
    BmPopHide();
    WNDCLASSEXW wc = { sizeof(wc) };
    wc.lpfnWndProc = BmPopProc;
    wc.hInstance = GetModuleHandleW(nullptr);
    wc.lpszClassName = L"MEBBmPop";
    wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
    RegisterClassExW(&wc);
    g_bmPopListMode = true;
    g_bmPopListIds = ids;
    g_bmPopFolder = 0;
    g_bmPopStack.clear();
    BmPopLoad();
    g_bmPopHot = -1;
    g_bmPopWnd = CreateWindowExW(WS_EX_TOOLWINDOW | WS_EX_TOPMOST, L"MEBBmPop", L"",
                                 WS_POPUP, 0, 0, 10, 10, g_hwnd, nullptr,
                                 GetModuleHandleW(nullptr), nullptr);
    if (!g_bmPopWnd) return;
    BmPopSize(anchor);
    {   RECT wr; GetWindowRect(g_bmPopWnd, &wr);
        int rad = D(20);
        HRGN rg = CreateRoundRectRgn(0, 0, wr.right - wr.left + 1, wr.bottom - wr.top + 1, rad, rad);
        SetWindowRgn(g_bmPopWnd, rg, TRUE);
    }
    ShowWindow(g_bmPopWnd, SW_SHOWNA);
    InvalidateRect(g_bmPopWnd, nullptr, FALSE);
    UpdateWindow(g_bmPopWnd);
    SetCapture(g_bmPopWnd);
    SetFocus(g_bmPopWnd);
    MobileDebug(("bm-pop: show list items=" + std::to_string(g_bmPopItems.size())).c_str());
}

static void BmPopShow(int folderId, POINT anchor) {'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] 新增 BmPopShowList')
else:
    print('[FAIL] BmPopShow 锚点 count=%d' % s.count(a))

# » 溢出：改走列表模式（BmPanelShowOverflow 定义较早 → 用前置声明）
a = '''static void BmPanelShowOverflow(RECT anchor) {
    std::vector<Bookmark> kids;
    auto all = AppCore::inst().listBookmarks();
    for (int bid : g_bmOverflow)
        for (auto& x : all)
            if (x.id == bid) { kids.push_back(x); break; }
    BmPanelOpen(kids, anchor);
}'''
b = '''static void BmPopShowList(const std::vector<int>& ids, POINT anchor);   // 定义见收藏夹弹窗区块
static void BmPanelShowOverflow(RECT anchor) {
    // » 溢出：与收藏夹文件夹共用同一套自绘弹窗（图标 + hover + 右键）
    POINT pt = { anchor.left, anchor.bottom + D(2) };
    BmPopShowList(g_bmOverflow, pt);
}'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] » 溢出改走自绘弹窗')
else:
    print('[FAIL] 溢出锚点 count=%d' % s.count(a))

# ---------------------------------------------------------------- 3) 锚点修正：按根级列表下标取按钮
a = '''        POINT anchor = { 0, 0 };
        GetCursorPos(&anchor);
        for (int i = 0; i < (int)all.size(); i++) {
            if (all[i].id != folderId) continue;
            if (HWND fb = GetDlgItem(g_hwnd, ID_BM_BASE + i)) {
                RECT fr; GetWindowRect(fb, &fr);
                anchor.x = fr.left; anchor.y = fr.bottom + D(2);
            }
            break;
        }
        BmPopShow(folderId, anchor);'''
b = '''        // 锚点：该文件夹在「根级列表」中的下标 → 对应按钮左下角（原实现按全量列表取下标 → 取错按钮）
        POINT anchor = { 0, 0 };
        GetCursorPos(&anchor);
        std::vector<Bookmark> roots;
        for (auto& b : all) if (b.parentId == 0) roots.push_back(b);
        for (int i = 0; i < (int)roots.size(); i++) {
            if (roots[i].id != folderId) continue;
            if (HWND fb = GetDlgItem(g_hwnd, ID_BM_BASE + i)) {
                RECT fr; GetWindowRect(fb, &fr);
                anchor.x = fr.left;
                anchor.y = fr.bottom + D(2);
            }
            break;
        }
        BmPopShow(folderId, anchor);'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] 弹窗锚点改为按钮正下方')
else:
    print('[FAIL] 锚点修正 count=%d' % s.count(a))

# ---------------------------------------------------------------- 4) 三处右键菜单改用自绘
# (a) 标签右键
a = '''        int r = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_hwnd, nullptr);
        DestroyMenu(m);
        if (r == 1) { if (g_tabs[idx].webview) g_tabs[idx].webview->Reload(); }'''
b = '''        int r = MeMenuRunFrom(m, pt);          // 自绘菜单（同一套视觉）
        DestroyMenu(m);
        if (r == 1) { if (g_tabs[idx].webview) g_tabs[idx].webview->Reload(); }'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] 标签右键菜单改自绘')
else:
    print('[FAIL] 标签右键锚点 count=%d' % s.count(a))

# (b) 收藏栏条目右键（WM_APP_BM_MENU 里的 TrackPopupMenu）
a = '''        int r = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_hwnd, nullptr);
        DestroyMenu(m);
        if (r == 1) { OpenBmById(b.id); }'''
if s.count(a) == 0:
    # 找 WM_APP_BM_MENU 内的调用（其后续判据不同）
    import re
    m2 = re.search(r'int r = \(int\)TrackPopupMenu\(m, TPM_RIGHTBUTTON \| TPM_RETURNCMD, pt\.x, pt\.y, 0, g_hwnd, nullptr\);\s*\n\s*DestroyMenu\(m\);', s)
    if m2:
        seg = s[m2.start():m2.end()]
        s = s[:m2.start()] + seg.replace('(int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_hwnd, nullptr)', 'MeMenuRunFrom(m, pt)') + s[m2.end():]
        n += 1; print('[ok] 收藏栏条目右键菜单改自绘（首个匹配）')
    else:
        print('[FAIL] 未找到 TrackPopupMenu 调用')
else:
    s = s.replace(a, b, 1); n += 1; print('[ok] 收藏栏条目右键菜单改自绘')

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('共 %d 处' % n)
