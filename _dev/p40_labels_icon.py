# -*- coding: utf-8 -*-
"""阶段2：标签改为自绘（含 ⓘ 图标）+ 信息流开关改圆形信息图标"""
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()


def rep(old, new, tag, cnt=1):
    global s
    c = s.count(old)
    assert c == cnt, '%s: %d' % (tag, c)
    s = s.replace(old, new)
    open(f, 'w', encoding='utf-8', newline='').write(s)
    print('ok:', tag)


INFO_FN = '''// 信息图案 (i)（圆圈 + i）：rPx 为物理半径；filled=true 时以 fillCol 实心填充、以 col 画 i
static void DrawInfoIcon(HDC dc, int cx, int cy, int rPx, COLORREF col, bool filled = false, COLORREF fillCol = 0) {
    int r = rPx;
    if (r < 6) r = 6;
    if (filled) {
        HBRUSH fb = CreateSolidBrush(fillCol);
        HPEN fp = CreatePen(PS_SOLID, 1, fillCol);
        HGDIOBJ ob = SelectObject(dc, fb);
        HGDIOBJ op = SelectObject(dc, fp);
        Ellipse(dc, cx - r, cy - r, cx + r, cy + r);
        SelectObject(dc, ob);
        SelectObject(dc, op);
        DeleteObject(fb);
        DeleteObject(fp);
    } else {
        HPEN p = CreatePen(PS_SOLID, max(1, D(2)), col);
        HPEN op = (HPEN)SelectObject(dc, p);
        HBRUSH ob = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
        Ellipse(dc, cx - r, cy - r, cx + r, cy + r);
        SelectObject(dc, ob);
        SelectObject(dc, op);
        DeleteObject(p);
    }
    HBRUSH ib = CreateSolidBrush(col);
    HGDIOBJ ob2 = SelectObject(dc, ib);
    int dot = (std::max)(2, D(2));
    int dotY = cy - r + D(3);
    Ellipse(dc, cx - dot / 2, dotY, cx - dot / 2 + dot + 1, dotY + dot + 1);
    RECT st = { cx - (std::max)(1, D(1)), cy, cx + (std::max)(1, D(1)) + 1, cy + r - D(3) };
    FillRect(dc, &st, ib);
    SelectObject(dc, ob2);
    DeleteObject(ib);
}

'''

rep('// 精美工作台图标：主色圆角方块 + 2×2 镂空格子（现代 dashboard 观感，任意 DPI 清晰）',
    INFO_FN + '// 精美工作台图标：主色圆角方块 + 2×2 镂空格子（现代 dashboard 观感，任意 DPI 清晰）', 'DrawInfoIcon')

rep('''            HWND l1 = CW(L"STATIC", L"实时信息", WS_CHILD | WS_VISIBLE | SS_RIGHT | SS_CENTERIMAGE,
                         158, 34, 138, 26, g_rightHost, (HMENU)(INT_PTR)ID_STREAM_LABEL, nullptr, nullptr);
            SendMessageW(l1, WM_SETFONT, (WPARAM)UiFont(), TRUE);
            HWND l2 = CW(L"STATIC", L"预警信息", WS_CHILD | WS_VISIBLE | SS_RIGHT | SS_CENTERIMAGE,
                         200, 368, 96, 24, g_rightHost, (HMENU)(INT_PTR)ID_ALERT_LABEL, nullptr, nullptr);
            SendMessageW(l2, WM_SETFONT, (WPARAM)UiFont(), TRUE);''',
    '''            HWND l1 = CW(L"BUTTON", L"实时信息", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                         158, 34, 138, 26, g_rightHost, (HMENU)(INT_PTR)ID_STREAM_LABEL, nullptr, nullptr);
            SendMessageW(l1, WM_SETFONT, (WPARAM)UiFont(), TRUE);
            HWND l2 = CW(L"BUTTON", L"预警信息", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                         200, 368, 96, 24, g_rightHost, (HMENU)(INT_PTR)ID_ALERT_LABEL, nullptr, nullptr);
            SendMessageW(l2, WM_SETFONT, (WPARAM)UiFont(), TRUE);''', 'labels ownerdraw')

rep('    if (id == ID_BM_MANAGE) {',
    '''    if (id == ID_STREAM_LABEL || id == ID_ALERT_LABEL) {
        // 右栏小节标签：靠右「(i) 文字」（信息图标 + 标题）；底色 = 面板底色
        HBRUSH b = CreateSolidBrush(g_chromeActive);
        FillRect(dc, &r, b);
        DeleteObject(b);
        std::wstring lt = (id == ID_STREAM_LABEL) ? L"实时信息" : L"预警信息";
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, g_chromeTextOff);
        HFONT lf = (HFONT)SendMessageW(ds->hwndItem, WM_GETFONT, 0, 0);
        if (!lf) lf = GetFontBm();
        HFONT of = (HFONT)SelectObject(dc, lf);
        SIZE ts = {};
        GetTextExtentPoint32W(dc, lt.c_str(), (int)lt.size(), &ts);
        int textRight = r.right - D(6), textLeft = textRight - ts.cx;
        int iconR = D(5), iconCx = textLeft - D(4) - iconR;
        int cy = (r.top + r.bottom) / 2;
        DrawInfoIcon(dc, iconCx, cy, iconR, g_chromeTextOff);
        RECT tr = { textLeft, r.top, textRight, r.bottom };
        DrawTextW(dc, lt.c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE);
        SelectObject(dc, of);
        return true;
    }
    if (id == ID_BM_MANAGE) {''', 'label draw branch')

rep('''        {  // 圆角填充：透明态=父背景色，hover 渐变，按下主色
            COLORREF bg = pressed ? BlendCol(g_chromeActive, g_chromeAcc, 16)
                                   : BlendCol(g_chromeActive, g_chromeTextOn, 7 * hoverProg / 100);
            HRGN hr = CreateRoundRectRgn(r.left + D(2), r.top + D(3), r.right - D(2), r.bottom - D(3), D(6), D(6));
            HBRUSH bb = CreateSolidBrush(bg);
            FillRgn(dc, hr, bb);
            DeleteObject(bb);
            DeleteObject(hr);
        }
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, open ? g_chromeIcon : g_chromeAcc);
        HFONT of = (HFONT)SelectObject(dc, GetFontBm());
        RECT tr = { r.left + D(4), r.top + D(1), r.right - D(4), r.bottom - D(1) };
        DrawTextW(dc, open ? L"» 信息流" : L"« 信息流", -1, &tr,
                  DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        SelectObject(dc, of);
        return true;''',
    '''        {
            HBRUSH bg = CreateSolidBrush(g_chromeActive);   // 底色融入收藏栏，不出现方框
            FillRect(dc, &r, bg);
            DeleteObject(bg);
        }
        int ccx = (r.left + r.right) / 2, ccy = (r.top + r.bottom) / 2;
        int rad = (r.bottom - r.top) / 2 - D(1);
        COLORREF ring = open ? g_chromeAcc
                             : BlendCol(g_chromeIcon, g_chromeAcc, pressed ? 45 : 40 * hoverProg / 100);
        DrawInfoIcon(dc, ccx, ccy, rad, open ? g_chromeActive : ring, open, g_chromeAcc);
        return true;''', 'toggle circle icon')

rep('    int limitFull = rc.right - 82 - 4;', '    int limitFull = rc.right - 32 - 4;', 'limitFull')
rep('    int rightLimit = needMore ? (rc.right - 82 - 4 - 34) : limitFull;',
    '    int rightLimit = needMore ? (rc.right - 32 - 4 - 34) : limitFull;', 'rightLimit')
rep('                                rc.right - 82 - 4 - 34, 63, 34, 24, g_hwnd, (HMENU)(INT_PTR)ID_BM_MORE, nullptr, nullptr);',
    '                                rc.right - 32 - 4 - 34, 63, 34, 24, g_hwnd, (HMENU)(INT_PTR)ID_BM_MORE, nullptr, nullptr);', 'more x')
rep('                            rc.right - 82, 63, 78, 24, g_hwnd, (HMENU)(INT_PTR)ID_BM_MANAGE, nullptr, nullptr);',
    '                            rc.right - 32, 63, 24, 24, g_hwnd, (HMENU)(INT_PTR)ID_BM_MANAGE, nullptr, nullptr);', 'manage create')
rep('    if (mg) MW(mg, rc.right - 82, 63, 78, 24, TRUE);',
    '    if (mg) MW(mg, rc.right - 32, 63, 24, 24, TRUE);   // 圆形信息图标（24x24）', 'manage layout')
print('stage2 done')
