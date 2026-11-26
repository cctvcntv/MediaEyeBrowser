# -*- coding: utf-8 -*-
# p30: 自绘元素 DPI 缩放（标签栏/收藏栏图标与文字、窗口按钮字形、勾选框、面板图标）
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()
def rep(old, new, tag, n=None):
    global s
    c = s.count(old)
    assert c >= 1, 'anchor x0: %s' % tag
    s = s.replace(old, new)
    print('ok: %s x%d' % (tag, c))

# ---- A) 矢量字形函数：把 s 及线宽按 DPI 放大（所有调用点自动受益）----
rep('''static void DrawX(HDC dc, int cx, int cy, int s, COLORREF col) {
    HPEN p = CreatePen(PS_SOLID, 1, col);''',
    '''static void DrawX(HDC dc, int cx, int cy, int s, COLORREF col) {
    s = D(s);
    HPEN p = CreatePen(PS_SOLID, max(1, D(1)), col);''', 'DrawX')
rep('''static void DrawPlus(HDC dc, int cx, int cy, int s, COLORREF col) {
    HPEN p = CreatePen(PS_SOLID, 1, col);''',
    '''static void DrawPlus(HDC dc, int cx, int cy, int s, COLORREF col) {
    s = D(s);
    HPEN p = CreatePen(PS_SOLID, max(1, D(1)), col);''', 'DrawPlus')
rep('''static void DrawFolderIcon(HDC dc, int x, int y, int s, COLORREF fill, COLORREF line) {
    HRGN lab''',
    '''static void DrawFolderIcon(HDC dc, int x, int y, int s, COLORREF fill, COLORREF line) {
    s = D(s);
    HRGN lab''', 'DrawFolderIcon')
rep('''    HPEN lp = CreatePen(PS_SOLID, 1, line);
    HPEN olp = (HPEN)SelectObject(dc, lp);
    HBRUSH ob = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
    RoundRect(dc, x + (int)(s * 0.08f), y + (int)(s * 0.2f), x + (int)(s * 0.94f), y + s, s / 4, s / 4);''',
    '''    HPEN lp = CreatePen(PS_SOLID, max(1, D(1)), line);
    HPEN olp = (HPEN)SelectObject(dc, lp);
    HBRUSH ob = (HBRUSH)SelectObject(dc, (HBRUSH)GetStockObject(NULL_BRUSH));
    RoundRect(dc, x + (int)(s * 0.08f), y + (int)(s * 0.2f), x + (int)(s * 0.94f), y + s, s / 4, s / 4);''', 'folder pen')
rep('''static void DrawChevR2(HDC dc, int cx, int cy, int s, COLORREF col) {
    HPEN p = CreatePen(PS_SOLID, 2, col);''',
    '''static void DrawChevR2(HDC dc, int cx, int cy, int s, COLORREF col) {
    s = D(s);
    HPEN p = CreatePen(PS_SOLID, max(1, D(2)), col);''', 'DrawChevR2')
rep('''static void DrawHomeIcon(HDC dc, int cx, int cy, int s, COLORREF col) {
    // 精致办公桌（线性）：显示器空心屏 + 底座 + 桌面 + 桌腿 + 键盘
    HPEN p = CreatePen(PS_SOLID, 1, col);''',
    '''static void DrawHomeIcon(HDC dc, int cx, int cy, int s, COLORREF col) {
    // 精致办公桌（线性）：显示器空心屏 + 底座 + 桌面 + 桌腿 + 键盘
    s = D(s);
    HPEN p = CreatePen(PS_SOLID, max(1, D(1)), col);''', 'DrawHomeIcon')

# ---- B) 标签绘制（DrawChromeTab）：内部偏移全部 DPI 化 ----
rep('        HRGN rg = CreateRoundRectRgn(r.left, r.top - 2, r.right + 1, r.bottom + 8, 8, 8);',
    '        HRGN rg = CreateRoundRectRgn(r.left, r.top - D(2), r.right + 1, r.bottom + D(8), D(8), D(8));', 'tab rgn')
rep('        RECT bt = { r.left, r.bottom - 4, r.right, r.bottom };',
    '        RECT bt = { r.left, r.bottom - D(4), r.right, r.bottom };', 'tab bottom fill', n=3)
rep('    int textL = r.left + 10;', '    int textL = r.left + D(10);', 'tab textL')
rep('    int icCx = r.left + 18, icCy = (r.top + r.bottom) / 2;  // 图标中心',
    '    int icCx = r.left + D(18), icCy = (r.top + r.bottom) / 2;  // 图标中心', 'tab icon center')
rep('        HPEN p = CreatePen(PS_SOLID, 2, g_chromeIcon);',
    '        HPEN p = CreatePen(PS_SOLID, max(1, D(2)), g_chromeIcon);', 'tab arc pen')
rep('        int rad = fav ? 8 : 5;', '        int rad = fav ? D(8) : D(5);', 'tab arc radius')
rep('            g.DrawImage(fav, (INT)icCx - 6, (INT)icCy - 6, 12, 12);',
    '            g.DrawImage(fav, (INT)icCx - D(6), (INT)icCy - D(6), D(12), D(12));', 'tab fav small')
rep('        g.DrawImage(fav, (INT)r.left + 10, (INT)icCy - 8, 16, 16);',
    '        g.DrawImage(fav, (INT)r.left + D(10), (INT)icCy - D(8), D(16), D(16));', 'tab fav')
rep('    if (hasIconArea) textL = r.left + 30;  // 图标(10~26)与标题间留 4px 空隙',
    '    if (hasIconArea) textL = r.left + D(30);  // 图标(10~26)与标题间留 4px 空隙', 'tab textL icon')
rep('    RECT tr = { textL, r.top, r.right - 8, r.bottom };',
    '    RECT tr = { textL, r.top, r.right - D(8), r.bottom };', 'tab text rect')

# ---- C) 按钮 hover 底、勾选框、图标位置 ----
rep('HRGN hr = CreateRoundRectRgn(r.left + 2, r.top + 3, r.right - 2, r.bottom - 3, 6, 6);',
    'HRGN hr = CreateRoundRectRgn(r.left + D(2), r.top + D(3), r.right - D(2), r.bottom - D(3), D(6), D(6));',
    'hover rgn', n=6)
rep('RECT fr = { r.left - 1, r.top, r.right + 1, r.bottom };',
    'RECT fr = { r.left - D(1), r.top, r.right + D(1), r.bottom };', 'close fr', n=2)
rep('            int icX = r.left + 6;\n            int icY = r.top + (r.bottom - r.top - 16) / 2;',
    '            int icX = r.left + D(6);\n            int icY = r.top + (r.bottom - r.top - D(16)) / 2;', 'bm icon pos')
rep('                    g.DrawImage(ic, (INT)icX, (INT)icY, 16, 16);',
    '                    g.DrawImage(ic, (INT)icX, (INT)icY, D(16), D(16));', 'bm favicon')
rep('            RECT tr = { r.left + 26, r.top + 1, r.right - 3, r.bottom - 1 };',
    '            RECT tr = { r.left + D(26), r.top + D(1), r.right - D(3), r.bottom - D(1) };', 'bm text rect')
rep('        int cb = 14, cy = (r.top + r.bottom) / 2 - cb / 2, cx = r.left + 9;',
    '        int cb = D(14), cy = (r.top + r.bottom) / 2 - cb / 2, cx = r.left + D(9);', 'checkbox geom', n=2)
rep('        RoundRect(dc, cx, cy, cx + cb, cy + cb, 4, 4);',
    '        RoundRect(dc, cx, cy, cx + cb, cy + cb, D(4), D(4));', 'checkbox round', n=2)
rep('            HPEN gp = CreatePen(PS_SOLID, 2, RGB(80, 170, 100));',
    '            HPEN gp = CreatePen(PS_SOLID, max(1, D(2)), RGB(80, 170, 100));', 'check pen', n=2)
rep('            POINT pts[3] = { { cx + 3, cy + 7 }, { cx + 6, cy + 10 }, { cx + 11, cy + 3 } };',
    '            POINT pts[3] = { { cx + D(3), cy + D(7) }, { cx + D(6), cy + D(10) }, { cx + D(11), cy + D(3) } };',
    'check pts', n=2)
rep('        RECT tr = { r.left + 29, r.top + 1, r.right - 4, r.bottom - 1 };',
    '        RECT tr = { r.left + D(29), r.top + D(1), r.right - D(4), r.bottom - D(1) };', 'check text rect', n=2)
rep('        RECT tr = { r.left + 4, r.top + 1, r.right - 4, r.bottom - 1 };',
    '        RECT tr = { r.left + D(4), r.top + D(1), r.right - D(4), r.bottom - D(1) };', 'manage text rect')
rep('        DrawHomeIcon(dc, r.left + 12, cy + 1, 7, g_chromeTextOn);  // 房子',
    '        DrawHomeIcon(dc, r.left + D(12), cy + D(1), 7, g_chromeTextOn);  // 房子', 'home icon pos')
rep('        RECT tr = { r.left + 23, r.top + 1, r.right - 2, r.bottom - 1 };',
    '        RECT tr = { r.left + D(23), r.top + D(1), r.right - D(2), r.bottom - D(1) };', 'workbench text rect')
rep('''        HPEN p = CreatePen(PS_SOLID, 1, RGB(80, 82, 88));''',
    '''        HPEN p = CreatePen(PS_SOLID, max(1, D(1)), RGB(80, 82, 88));''', 'win btn pen', n=2)
rep('            MoveToEx(dc, cx - 6, cy, nullptr); LineTo(dc, cx + 6, cy);',
    '            MoveToEx(dc, cx - D(6), cy, nullptr); LineTo(dc, cx + D(6), cy);', 'min glyph')
rep('            RECT mr = { cx - 6, cy - 5, cx + 6, cy + 5 };',
    '            RECT mr = { cx - D(6), cy - D(5), cx + D(6), cy + D(5) };', 'max glyph')
rep('            if (IsZoomed(g_hwnd)) { RECT mr2 = { cx - 4, cy - 3, cx + 8, cy + 7 }; Rectangle(dc, mr2.left, mr2.top, mr2.right, mr2.bottom); }',
    '            if (IsZoomed(g_hwnd)) { RECT mr2 = { cx - D(4), cy - D(3), cx + D(8), cy + D(7) }; Rectangle(dc, mr2.left, mr2.top, mr2.right, mr2.bottom); }',
    'restore glyph')
rep('        RECT tr = { r.left + 3, r.top, r.right - 3, r.bottom };',
    '        RECT tr = { r.left + D(3), r.top, r.right - D(3), r.bottom };', 'fallback text rect')

# ---- D) 收藏面板弹层内的文件夹图标位置 ----
rep('                DrawFolderIcon(dc, ir.left + 5, cy - 9, 18, RGB(236, 190, 84), RGB(198, 145, 40));',
    '                DrawFolderIcon(dc, ir.left + D(5), cy - D(9), 18, RGB(236, 190, 84), RGB(198, 145, 40));',
    'panel folder icon')

open(f, 'w', encoding='utf-8', newline='').write(s)
print('p30 OK')
