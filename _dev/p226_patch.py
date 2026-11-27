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

# ① Tooltip：黑底白字 → Chrome 风格浅底 + 细边框 + 圆角（暗色主题自动反色）
old_tip = '''    if (m == WM_PAINT) {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        HBRUSH bg = CreateSolidBrush(RGB(46, 46, 48));
        FillRect(dc, &rc, bg);
        DeleteObject(bg);
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, RGB(240, 240, 240));
        HFONT f = (HFONT)UiFont();
        HFONT of = (HFONT)SelectObject(dc, f);
        RECT tr = { 8, 4, rc.right - 6, rc.bottom - 4 };
        DrawTextW(dc, g_tipText.c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_END_ELLIPSIS | DT_NOPREFIX);
        SelectObject(dc, of);
        EndPaint(h, &ps);
        return 0;
    }'''

new_tip = '''    if (m == WM_PAINT) {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        // Chrome 风格提示气泡：浅底 + 1px 细边框 + 圆角；暗色主题自动反色
        auto lum = [](COLORREF c) {
            auto f = [](double x) { x /= 255.0; return x <= 0.03928 ? x / 12.92 : pow((x + 0.055) / 1.055, 2.4); };
            return 0.2126 * f((double)(c & 0xFF)) + 0.7152 * f((double)((c >> 8) & 0xFF)) + 0.0722 * f((double)((c >> 16) & 0xFF));
        };
        const bool darkTheme = lum(g_chromeActive) < 0.45;
        COLORREF tipBg = darkTheme ? RGB(60, 64, 67) : RGB(255, 255, 255);
        COLORREF tipFg = darkTheme ? RGB(232, 234, 237) : RGB(32, 33, 36);
        COLORREF tipBd = darkTheme ? RGB(95, 99, 104) : RGB(218, 220, 224);
        HRGN body = CreateRoundRectRgn(0, 0, rc.right + 1, rc.bottom + 1, D(6), D(6));
        HBRUSH bg = CreateSolidBrush(tipBg);
        FillRgn(dc, body, bg);
        DeleteObject(bg);
        DeleteObject(body);
        HPEN pen = CreatePen(PS_SOLID, 1, tipBd);
        HPEN op = (HPEN)SelectObject(dc, pen);
        HBRUSH ob = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
        RoundRect(dc, 0, 0, rc.right, rc.bottom, D(6), D(6));
        SelectObject(dc, ob);
        SelectObject(dc, op);
        DeleteObject(pen);
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, tipFg);
        HFONT f = (HFONT)UiFont();
        HFONT of = (HFONT)SelectObject(dc, f);
        RECT tr = { D(8), 0, rc.right - D(8), rc.bottom };
        DrawTextW(dc, g_tipText.c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_END_ELLIPSIS | DT_NOPREFIX);
        SelectObject(dc, of);
        EndPaint(h, &ps);
        return 0;
    }'''

rep(old_tip, new_tip, 'Tooltip 改浅底细边框')

# ② 标签拖拽落点指示线：拖动时在标签栏画 2px 竖线，并随指针刷新
rep('''        if (g_tabDragging) return 0;                          // 拖拽期间不触发按钮自身 hover 逻辑''',
'''        if (g_tabDragging) {                                  // 拖拽中：刷新标签栏落点指示线
            RECT lr = { 0, 0, D(4000), D(30) };
            InvalidateRect(g_hwnd, &lr, FALSE);
            return 0;
        }''', '拖拽刷新指示线')

rep('''        // 收藏栏拖拽排序：插入指示线（深灰细线，仿 Chrome）''',
'''        // 标签拖拽落点指示线（Chrome：2px 主色竖线贴在插入位置）
        if (g_tabDragging) {
            POINT mp; GetCursorPos(&mp); ScreenToClient(hwnd, &mp);
            int lineX = -1;
            for (int i = 0; i < (int)g_tabs.size(); ++i) {
                HWND tb = GetDlgItem(g_hwnd, 3000 + i);
                if (!tb) continue;
                RECT br; GetWindowRect(tb, &br);
                POINT a = { br.left, br.top }, b = { br.right, br.bottom };
                ScreenToClient(hwnd, &a); ScreenToClient(hwnd, &b);
                if (mp.x < (a.x + b.x) / 2) { lineX = a.x; break; }
                lineX = b.x;
            }
            if (lineX > 0) {
                HPEN lp = CreatePen(PS_SOLID, max(2, D(2)), g_chromeAcc);
                HPEN olp = (HPEN)SelectObject(dc, lp);
                MoveToEx(dc, lineX, D(5), nullptr);
                LineTo(dc, lineX, D(28));
                SelectObject(dc, olp);
                DeleteObject(lp);
            }
        }
        // 收藏栏拖拽排序：插入指示线（深灰细线，仿 Chrome）''', '标签拖拽落点线绘制')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('done')
