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

# 标题栏状态
rep('static bool g_bmmTreeReg = false;',
    'static bool g_bmmTreeReg = false;\n'
    'static int  g_bmmWinHot = -1;                      // 窗口按钮悬停（0=最小 1=最大 2=关闭）\n'
    'static int  BmmTitleH() { return D(40); }          // 自绘标题栏高度',
    '标题栏状态')

old_size = '''    case WM_SIZE: {
        RECT rc; GetClientRect(h, &rc);
        int top = D(56), sbW = D(240);
        if (g_bmmCrumb) MoveWindow(g_bmmCrumb, D(16), D(18), D(560), D(26), TRUE);
        if (g_bmmSearch) MoveWindow(g_bmmSearch, rc.right - D(400), D(14), D(340), D(28), TRUE);
        if (g_bmmMore) MoveWindow(g_bmmMore, rc.right - D(52), D(12), D(36), D(30), TRUE);
        if (g_bmmTree) MoveWindow(g_bmmTree, 0, top, sbW, rc.bottom - top, TRUE);
        if (g_bmmList) MoveWindow(g_bmmList, sbW + D(1), top, rc.right - sbW - D(1), rc.bottom - top, TRUE);
        return 0;
    }'''

new_size = '''    case WM_SIZE: {
        RECT rc; GetClientRect(h, &rc);
        int th = BmmTitleH();
        int top = th + D(52), sbW = D(240);
        if (g_bmmCrumb) MoveWindow(g_bmmCrumb, D(16), th + D(14), D(560), D(26), TRUE);
        if (g_bmmSearch) MoveWindow(g_bmmSearch, rc.right - D(400), th + D(12), D(340), D(28), TRUE);
        if (g_bmmMore) MoveWindow(g_bmmMore, rc.right - D(52), th + D(10), D(36), D(30), TRUE);
        if (g_bmmTree) MoveWindow(g_bmmTree, 0, top, sbW, rc.bottom - top, TRUE);
        if (g_bmmList) MoveWindow(g_bmmList, sbW + D(1), top, rc.right - sbW - D(1), rc.bottom - top, TRUE);
        InvalidateRect(h, nullptr, FALSE);
        return 0;
    }
    case WM_NCCALCSIZE:
        if (w) return 0;                    // 去掉系统非客户区（保留 WS_THICKFRAME 缩放）
        break;
    case WM_NCHITTEST: {
        POINT pt = { GET_X_LPARAM(l), GET_Y_LPARAM(l) };
        ScreenToClient(h, &pt);
        RECT rc; GetClientRect(h, &rc);
        const int E = D(7), th = BmmTitleH();
        bool l2 = pt.x < E, r2 = pt.x >= rc.right - E, t2 = pt.y < E, b2 = pt.y >= rc.bottom - E;
        if (t2 && l2) return HTTOPLEFT;
        if (t2 && r2) return HTTOPRIGHT;
        if (b2 && l2) return HTBOTTOMLEFT;
        if (b2 && r2) return HTBOTTOMRIGHT;
        if (l2) return HTLEFT;
        if (r2) return HTRIGHT;
        if (t2) return HTTOP;
        if (b2) return HTBOTTOM;
        if (pt.y < th && pt.x < rc.right - 3 * D(46)) return HTCAPTION;
        return HTCLIENT;
    }
    case WM_MOUSEMOVE: {
        POINT pt = { GET_X_LPARAM(l), GET_Y_LPARAM(l) };
        RECT rc; GetClientRect(h, &rc);
        int old = g_bmmWinHot;
        g_bmmWinHot = -1;
        if (pt.y < BmmTitleH() && pt.x >= rc.right - 3 * D(46)) {
            int i = (pt.x - (rc.right - 3 * D(46))) / D(46);
            if (i >= 0 && i < 3) g_bmmWinHot = i;
        }
        if (old != g_bmmWinHot) {
            RECT inv = { rc.right - 3 * D(46), 0, rc.right, BmmTitleH() };
            InvalidateRect(h, &inv, FALSE);
        }
        break;
    }
    case WM_LBUTTONDOWN: {
        POINT pt = { GET_X_LPARAM(l), GET_Y_LPARAM(l) };
        RECT rc; GetClientRect(h, &rc);
        if (pt.y < BmmTitleH() && pt.x >= rc.right - 3 * D(46)) {
            int i = (pt.x - (rc.right - 3 * D(46))) / D(46);
            if (i == 0) ShowWindow(h, SW_MINIMIZE);
            else if (i == 1) ShowWindow(h, IsZoomed(h) ? SW_RESTORE : SW_MAXIMIZE);
            else if (i == 2) PostMessageW(h, WM_CLOSE, 0, 0);
            return 0;
        }
        break;
    }
    case WM_PAINT: {   // 自绘标题栏 + 树/列表分割线
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        HBRUSH bg = CreateSolidBrush(g_chromeActive);
        FillRect(dc, &rc, bg);
        DeleteObject(bg);
        int th = BmmTitleH();
        COLORREF barCol = BlendCol(g_chromeActive, g_chromeTextOn, 3);
        RECT trc = { 0, 0, rc.right, th };
        HBRUSH tb = CreateSolidBrush(barCol);
        FillRect(dc, &trc, tb);
        DeleteObject(tb);
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, g_chromeTextOn);
        HFONT of = (HFONT)SelectObject(dc, GetFontAddr());
        RECT tt = { D(16), 0, rc.right - 3 * D(46) - D(12), th };
        DrawTextW(dc, L"书签管理器", -1, &tt, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
        SelectObject(dc, of);
        const int bw = D(46);
        for (int i = 0; i < 3; i++) {
            RECT br = { rc.right - 3 * bw + i * bw, 0, rc.right - 3 * bw + (i + 1) * bw, th };
            bool hov = (g_bmmWinHot == i);
            COLORREF btnBg = hov ? (i == 2 ? RGB(232, 17, 35) : BlendCol(barCol, g_chromeTextOn, 14)) : barCol;
            HBRUSH bb = CreateSolidBrush(btnBg);
            FillRect(dc, &br, bb);
            DeleteObject(bb);
            COLORREF glyph = (hov && i == 2) ? RGB(255, 255, 255) : RGB(32, 33, 36);
            int cx = (br.left + br.right) / 2, cy = th / 2;
            if (i == 0) {
                HPEN p = CreatePen(PS_SOLID, max(1, D(1)), glyph);
                HPEN op = (HPEN)SelectObject(dc, p);
                MoveToEx(dc, cx - D(5), cy, nullptr);
                LineTo(dc, cx + D(5), cy);
                SelectObject(dc, op);
                DeleteObject(p);
            } else if (i == 1) {
                HPEN p = CreatePen(PS_SOLID, max(1, D(1)), glyph);
                HPEN op = (HPEN)SelectObject(dc, p);
                HBRUSH ob = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
                RECT mr = { cx - D(5), cy - D(5), cx + D(5), cy + D(5) };
                Rectangle(dc, mr.left, mr.top, mr.right, mr.bottom);
                SelectObject(dc, ob);
                SelectObject(dc, op);
                DeleteObject(p);
            } else {
                DrawX(dc, cx, cy, 5, glyph);
            }
        }
        int sbW = D(240);
        if (rc.right > sbW + D(4)) {
            HBRUSH sep = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 10));
            RECT sr = { sbW, th + D(52), sbW + 1, rc.bottom };
            FillRect(dc, &sr, sep);
            DeleteObject(sep);
        }
        EndPaint(h, &ps);
        return 0;
    }'''

rep(old_size, new_size, '无边框 + 自绘标题栏 + 分割线')

rep('    g_bmmWnd = CreateWindowExW(0, L"MEBBmManager", L"书签管理器", WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN,',
    '    g_bmmWnd = CreateWindowExW(0, L"MEBBmManager", L"书签管理器",\n'
    '                               WS_POPUP | WS_THICKFRAME | WS_MINIMIZEBOX | WS_MAXIMIZEBOX | WS_CLIPCHILDREN,',
    '无边框窗口样式')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('done')
