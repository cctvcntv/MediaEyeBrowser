# -*- coding: utf-8 -*-
"""阶段2 续：标签绘制分支（唯一锚点）+ 信息流圆形图标 + 收藏栏让位"""
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()


def rep(old, new, tag, cnt=1):
    global s
    c = s.count(old)
    assert c == cnt, '%s: %d' % (tag, c)
    s = s.replace(old, new)
    open(f, 'w', encoding='utf-8', newline='').write(s)
    print('ok:', tag)


LABEL_BRANCH = '''    if (id == ID_STREAM_LABEL || id == ID_ALERT_LABEL) {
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
    if (id == ID_BM_MANAGE) {
        // 信息流开关（图标+文字）：右栏展开 → » 收缩；右栏收起 → « 展开'''

rep('''    if (id == ID_BM_MANAGE) {
        // 信息流开关（图标+文字）：右栏展开 → » 收缩；右栏收起 → « 展开''', LABEL_BRANCH, 'label draw branch')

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
print('stage2b done')
