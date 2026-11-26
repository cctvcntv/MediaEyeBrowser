# -*- coding: utf-8 -*-
"""新需求：① 点击右栏「预警信息」标签 → 工作台切到预警信息栏目
            ② 「AI过滤」右侧新增「清空列表」按钮 → 清空实时信息列表"""
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()


def rep(old, new, tag, cnt=1):
    global s
    n = s.count(old)
    assert n == cnt, '%s: %d' % (tag, n)
    s = s.replace(old, new)
    open(f, 'w', encoding='utf-8', newline='').write(s)
    print('ok:', tag)


# ① 控件 id
rep('#define ID_ALERT_LABEL 6095    // 右栏小节标签「预警信息」（靠右，纯文本）',
    '''#define ID_ALERT_LABEL 6095    // 右栏小节标签「预警信息」（靠右，纯文本；可点击 → 工作台预警信息栏目）
#define ID_BTN_STREAM_CLEAR 6096 // 实时信息标题行「清空列表」按钮（清空实时信息列表）''', '控件 id')

# ② 创建「清空列表」按钮（紧跟 AI过滤 之后）
rep('''        g_streamList = CreateWindowExW(0, WC_LISTVIEWW, L"",''',
    '''        // 「清空列表」按钮：清空实时信息列表（AI过滤 右侧；底色/hover 与相邻勾选框一致）
        HWND clrR = CW(L"BUTTON", L"清空列表", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                  158, 34, 62, 26, hwnd, (HMENU)(INT_PTR)ID_BTN_STREAM_CLEAR, nullptr, nullptr);
        SendMessageW(clrR, WM_SETFONT, (WPARAM)UiFont(), TRUE);
        EnableHover(clrR);
        g_streamList = CreateWindowExW(0, WC_LISTVIEWW, L"",''', '创建清空列表按钮')

# ③ 两个小节标签改为可点击（hover 反馈）
rep('''            HWND l1 = CW(L"BUTTON", L"实时信息", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,''',
    '''            HWND l1 = CW(L"BUTTON", L"实时信息", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,''', 'noop')
rep('''            SendMessageW(l2, WM_SETFONT, (WPARAM)UiFont(), TRUE);''',
    '''            SendMessageW(l2, WM_SETFONT, (WPARAM)UiFont(), TRUE);
            EnableHover(l1);   // 小节标签可点击（预警信息 → 工作台栏目），加 hover 反馈
            EnableHover(l2);''', '标签 EnableHover')

# ④ 标签绘制：hover 微亮（提示可点击）
rep('''        HBRUSH b = CreateSolidBrush(g_chromeActive);
        FillRect(dc, &r, b);
        DeleteObject(b);
        std::wstring lt = (id == ID_STREAM_LABEL) ? L"实时信息" : L"预警信息";''',
    '''        int hov = 0;
        {
            auto ha = g_hoverAnim.find(ds->hwndItem);
            if (ha != g_hoverAnim.end()) hov = ha->second;
        }
        HBRUSH b = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 6 * hov / 100));
        FillRect(dc, &r, b);
        DeleteObject(b);
        std::wstring lt = (id == ID_STREAM_LABEL) ? L"实时信息" : L"预警信息";''', '标签 hover 反馈')

# ⑤ 布局：展开时显示清空按钮并把「实时信息」标签右移让位；收起时隐藏
rep('''        HWND lb1 = GetDlgItem(g_rightHost, ID_STREAM_LABEL);
        if (lb1) { ShowWindow(lb1, SW_SHOW); MW(lb1, 158, 34, rightW - 162, 26, TRUE); }''',
    '''        HWND clrB = GetDlgItem(g_hwnd, ID_BTN_STREAM_CLEAR);
        if (clrB) { ShowWindow(clrB, SW_SHOW); MW(clrB, midW + 158, top + 34, 62, 26, TRUE); }
        HWND lb1 = GetDlgItem(g_rightHost, ID_STREAM_LABEL);
        if (lb1) { ShowWindow(lb1, SW_SHOW); MW(lb1, 224, 34, rightW - 228, 26, TRUE); }''',
    '布局：清空按钮 + 标签让位')
rep('''        HWND aifB = GetDlgItem(g_hwnd, ID_STREAM_AIFILTER);
        if (aifB) ShowWindow(aifB, SW_HIDE);
        if (g_alertJudge) ShowWindow(g_alertJudge, SW_HIDE);''',
    '''        HWND aifB = GetDlgItem(g_hwnd, ID_STREAM_AIFILTER);
        if (aifB) ShowWindow(aifB, SW_HIDE);
        if (HWND clrB2 = GetDlgItem(g_hwnd, ID_BTN_STREAM_CLEAR)) ShowWindow(clrB2, SW_HIDE);
        if (g_alertJudge) ShowWindow(g_alertJudge, SW_HIDE);''', '布局：收起时隐藏清空按钮')

# ⑥ 命令处理：清空列表 + 预警信息标签跳转
rep('''        if (id == ID_BTN_ADDBM) { AddCurrentToBookmarks(); return 0; }  // 地址栏 ⭐ 收藏当前页''',
    '''        if (id == ID_BTN_STREAM_CLEAR) {
            // 清空实时信息列表：仅清内存流缓冲与列表视图（DB 已入库数据不受影响）
            AppCore::inst().streamBuf.clear();
            RefreshStreamList();
            SendPanel("posts", Json::makeArr());
            PushState();
            ToastMsg("已清空实时信息列表");
            return 0;
        }
        if (id == ID_ALERT_LABEL) {
            // 点击右栏「预警信息」小节标签 → 工作台切到「预警信息」栏目
            g_workbenchTab = true;
            SetConsoleMode(true);
            if (g_panelWebview) g_panelWebview->ExecuteScript(L"switchPage('alerts')", nullptr);
            RefreshTabBar();
            ToastMsg("已打开工作台 · 预警信息");
            return 0;
        }
        if (id == ID_BTN_ADDBM) { AddCurrentToBookmarks(); return 0; }  // 地址栏 ⭐ 收藏当前页''',
    '命令：清空 + 跳转')

# ⑦ 悬停提示
rep('''    else if (id == ID_BM_STREAM_EN) return L"启用信息流获取（取消勾选后不再采集信息流信息）";''',
    '''    else if (id == ID_BM_STREAM_EN) return L"启用信息流获取（取消勾选后不再采集信息流信息）";
    else if (id == ID_BTN_STREAM_CLEAR) return L"清空实时信息列表（不影响已入库数据）";
    else if (id == ID_ALERT_LABEL) return L"打开工作台的「预警信息」栏目";''', '悬停提示')
print('新需求实现完成')
