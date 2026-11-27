import io
p = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(p, encoding='utf-8', newline='').read()

def rep(a, b, tag, cnt=1):
    global s
    if s.count(a) != cnt:
        print('[FAIL]', tag, s.count(a))
        return False
    s = s.replace(a, b, cnt)
    print('[ok]', tag)
    return True

# ① 收藏栏开关（Chrome「显示书签栏」）
rep('static int  g_bmClipId = 0;',
    'static bool g_bmBarShown = true;   // 书签栏是否显示（Chrome：显示书签栏）\n'
    'static int  g_bmClipId = 0;',
    '书签栏开关变量')

# ② 收藏项 hover 胶囊：更 Chrome（半径 8、内缩 3/4、悬停 9%、按下 14%、键盘焦点环）
old_pill = '''                COLORREF bgb = BlendCol(g_chromeActive, g_chromeTextOn, 7 * hoverProg / 100);
                HRGN hr = CreateRoundRectRgn(r.left + D(2), r.top + D(3), r.right - D(2), r.bottom - D(3), D(6), D(6));'''
new_pill = '''                bool pressed = (ds->itemState & ODS_SELECTED) != 0;
                COLORREF bgb = pressed ? BlendCol(g_chromeActive, g_chromeTextOn, 14)
                                       : BlendCol(g_chromeActive, g_chromeTextOn, 9 * hoverProg / 100);
                HRGN hr = CreateRoundRectRgn(r.left + D(3), r.top + D(4), r.right - D(3), r.bottom - D(4), D(8), D(8));'''
rep(old_pill, new_pill, '收藏项 hover 胶囊 Chrome 化')

# ③ 空区域右键菜单消息
rep('#define WM_APP_BM_FOLDER_DROP (WM_APP + 38) // 文件夹单击 → Chrome 风格下拉（wp=收藏 id）',
    '#define WM_APP_BM_FOLDER_DROP (WM_APP + 38) // 文件夹单击 → Chrome 风格下拉（wp=收藏 id）\n'
    '#define WM_APP_BM_EMPTY_MENU (WM_APP + 39) // 收藏栏空白处右键（Chrome：添加网页/文件夹/管理器/显示书签栏）',
    '空区域菜单消息')

# ④ 主窗口 WM_RBUTTONUP：收藏栏空白 → 弹菜单
rep('''    case WM_MOUSEMOVE: {             // 窗口控制按钮 hover 高亮（Chrome：关闭键红底白叉）''',
    '''    case WM_RBUTTONUP: {             // 收藏栏空白处右键 → Chrome 同款菜单
        POINT pt = { GET_X_LPARAM(lp), GET_Y_LPARAM(lp) };
        if (pt.y >= D(60) && pt.y < D(90)) {
            PostMessageW(hwnd, WM_APP_BM_EMPTY_MENU, 0, 0);
            return 0;
        }
        break;
    }
    case WM_APP_BM_EMPTY_MENU: {
        HMENU m = CreatePopupMenu();
        AppendMenuW(m, MF_STRING, 1, L"添加网页…");
        AppendMenuW(m, MF_STRING, 2, L"添加文件夹…");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendMenuW(m, MF_STRING, 3, L"打开书签管理器");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendMenuW(m, MF_STRING | (g_bmBarShown ? MF_CHECKED : 0), 4, L"显示书签栏");
        POINT pt; GetCursorPos(&pt);
        int r = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, hwnd, nullptr);
        DestroyMenu(m);
        if (r == 1) AddCurrentToBookmarks();
        else if (r == 2) {
            BmDlgCtx rf = ShowBmDlg(hwnd, L"添加文件夹", L"新建文件夹", L"", 0);
            if (rf.ok) {
                std::wstring nm = TrimWs(rf.name);
                if (nm.empty()) nm = L"新建文件夹";
                AppCore::inst().addFolder(u16to8(nm), rf.folderId);
                RefreshBookmarkBar();
                PushState();
            }
        } else if (r == 3) ShowBmManager();
        else if (r == 4) {
            g_bmBarShown = !g_bmBarShown;
            IniSetLine("bm_bar", g_bmBarShown ? "1" : "0");
            RefreshBookmarkBar();
            SetLayout();
            InvalidateRect(hwnd, nullptr, TRUE);
        }
        return 0;
    }
    case WM_MOUSEMOVE: {             // 窗口控制按钮 hover 高亮（Chrome：关闭键红底白叉）''',
    '空区域右键菜单')

# ⑤ 布局：隐藏书签栏时 top 从 90 → 60
rep('    const int top = 90;   // 标签栏 30 + 工具栏 30 + 收藏栏 30',
    '    const int top = g_bmBarShown ? 90 : 60;   // 标签栏 30 + 工具栏 30 (+ 收藏栏 30)',
    '布局 top 跟随开关')

# ⑥ 绘制：隐藏时不画收藏栏底色与分隔线
rep('''        // 工具栏/收藏栏区 36-106：激活标签同色（视觉连通成一片）
        RECT mid = { 0, D(30), rc.right, D(90) };
        HBRUSH bm = CreateSolidBrush(g_chromeActive);
        FillRect(dc, &mid, bm);
        DeleteObject(bm);
        // 收藏栏与网页浏览区分隔线（设计 y=89 处 1px，随主题）
        HBRUSH sep0 = CreateSolidBrush(g_themeSep);
        RECT sr = { 0, D(89), rc.right, D(90) };
        FillRect(dc, &sr, sep0);
        DeleteObject(sep0);''',
    '''        // 工具栏(+收藏栏)区：激活标签同色（视觉连通成一片）
        int midBottom = g_bmBarShown ? D(90) : D(60);
        RECT mid = { 0, D(30), rc.right, midBottom };
        HBRUSH bm = CreateSolidBrush(g_chromeActive);
        FillRect(dc, &mid, bm);
        DeleteObject(bm);
        // 与网页浏览区分隔线（1px，随主题）
        HBRUSH sep0 = CreateSolidBrush(g_themeSep);
        RECT sr = { 0, midBottom - D(1), rc.right, midBottom };
        FillRect(dc, &sr, sep0);
        DeleteObject(sep0);''',
    '绘制跟随开关')

# ⑦ RefreshBookmarkBar：隐藏时清空并返回
rep('''static void RefreshBookmarkBar() {
    // 销毁收藏项/工作台图标（5000-5100）—— 5110/5111 截图保存已移至工具栏行，不属于收藏栏
    std::vector<HWND> toKill;''',
    '''static void RefreshBookmarkBar() {
    // 销毁收藏项/工作台图标（5000-5100）—— 5110/5111 截图保存已移至工具栏行，不属于收藏栏
    std::vector<HWND> toKill;
    if (!g_bmBarShown) {                 // 隐藏态：清空收藏栏控件，不再布局
        for (HWND h = GetWindow(g_hwnd, GW_CHILD); h; h = GetWindow(h, GW_HWNDNEXT)) {
            int id = GetDlgCtrlID(h);
            if ((id >= ID_BM_BASE && id <= ID_BTN_WORKBENCH && id != ID_BM_STREAM_EN) || id == ID_BM_MORE)
                toKill.push_back(h);
        }
        for (HWND h : toKill) DestroyWindow(h);
        return;
    }''',
    'RefreshBookmarkBar 隐藏态')

# ⑧ 启动时读取开关
rep('''            std::string v = IniGetLine("tab_sleep_min");''',
    '''            { std::string v = IniGetLine("bm_bar"); if (v == "0") g_bmBarShown = false; }
            std::string v = IniGetLine("tab_sleep_min");''',
    '启动读取 bm_bar')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('done')
