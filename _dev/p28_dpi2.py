# -*- coding: utf-8 -*-
# p28: SetLayout 边界/列宽物理化；CreateWindowExW 尺寸换算；g_dpi 初始化；WM_DPICHANGED 处理
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()
def rep(old, new, tag, n=1):
    global s
    assert s.count(old) == n, 'anchor x%d: %s' % (s.count(old), tag)
    s = s.replace(old, new)
    print('ok:', tag)

# a) SetLayout：WebView2 边界与 ListView 列宽 → 物理像素
rep('        if (g_panelController) g_panelController->put_Bounds(RECT{0, 0, midW, h});',
    '        if (g_panelController) g_panelController->put_Bounds(RECT{0, 0, D(midW), D(h)});', 'a1')
rep('        if (g_panelController) g_panelController->put_Bounds(RECT{0, 0, 0, h});',
    '        if (g_panelController) g_panelController->put_Bounds(RECT{0, 0, 0, D(h)});', 'a2')
rep('''            t->controller->put_IsVisible(TRUE);
            t->controller->put_Bounds(RECT{0, 0, midW, h});''',
    '''            t->controller->put_IsVisible(TRUE);
            t->controller->put_Bounds(RECT{0, 0, D(midW), D(h)});''', 'a3')
rep('        col.cx = rightW > 200 ? 90 : 0;', '        col.cx = rightW > 200 ? D(90) : 0;', 'a4')
rep('        col.cx = rightW > 200 ? (rightW - 150) : 0;', '        col.cx = rightW > 200 ? D(rightW - 150) : 0;', 'a5')
rep('        col.cx = rightW > 200 ? 50 : 0;', '        col.cx = rightW > 200 ? D(50) : 0;', 'a6')

# b) CreateWindowExW 尺寸换算
rep('0, 0, DW, DH, parent, nullptr, GetModuleHandleW(nullptr), nullptr);',
    '0, 0, D(DW), D(DH), parent, nullptr, GetModuleHandleW(nullptr), nullptr);', 'b1 dialog')
rep('anchor.left, anchor.bottom, kPnlW, 100, g_hwnd, nullptr, GetModuleHandleW(nullptr), nullptr);',
    'anchor.left, anchor.bottom, D(kPnlW), D(100), g_hwnd, nullptr, GetModuleHandleW(nullptr), nullptr);', 'b2 panel')
rep('''WS_POPUP, 0, 0, 10, 10, g_hwnd, nullptr, nullptr, nullptr);''',
    '''WS_POPUP, 0, 0, D(10), D(10), g_hwnd, nullptr, nullptr, nullptr);''', 'b3 tip')
rep('4, 64, 292, 300, g_rightHost, (HMENU)(INT_PTR)ID_STREAM_LIST',
    'D(4), D(64), D(292), D(300), g_rightHost, (HMENU)(INT_PTR)ID_STREAM_LIST', 'b4 lv1')
rep('4, 400, 292, 200, g_rightHost, (HMENU)(INT_PTR)ID_ALERT_LIST',
    'D(4), D(400), D(292), D(200), g_rightHost, (HMENU)(INT_PTR)ID_ALERT_LIST', 'b5 lv2')

# c) g_dpi 初始化（必须在创建主窗之前——WM_CREATE 里就要用 D() 创建子控件）
rep('''    g_hwnd = CreateWindowExW(WS_EX_APPWINDOW, L"MediaEyeBrowserClass", kAppTitle,''',
    '''    g_dpi = GetDpiForSystem();          // 感知进程：系统/主监视器 DPI（240 = 250%）
    if (g_dpi < 96) g_dpi = 96;

    g_hwnd = CreateWindowExW(WS_EX_APPWINDOW, L"MediaEyeBrowserClass", kAppTitle,''', 'c1 dpi init')

# d) WM_DPICHANGED：更新 dpi、重建字体、重排
rep('''        if (wp == ID_TASK_TIMER) {''',
    '''        if (wp == WM_DPICHANGED) {
            // 跨显示器 / 缩放变化：更新 DPI、重建原生字体、刷新 WebView 光栅化并按新比例重排
            int ndpi = HIWORD(wp);
            if (ndpi >= 96 && ndpi != g_dpi) {
                g_dpi = ndpi;
                if (g_uiFont) { DeleteObject(g_uiFont); g_uiFont = nullptr; }
                EnumChildWindows(g_hwnd, [](HWND c, LPARAM) -> BOOL {
                    SendMessageW(c, WM_SETFONT, (WPARAM)UiFont(), TRUE);
                    return TRUE;
                }, 0);
                ApplyRasterScale(g_panelController.Get());
                for (auto& t : g_tabs) ApplyRasterScale(t.controller.Get());
                SetLayout();
                RedrawWindow(g_hwnd, nullptr, nullptr, RDW_INVALIDATE | RDW_ALLCHILDREN);
            }
            return 0;
        }
        if (wp == ID_TASK_TIMER) {''', 'd dpi change')

open(f, 'w', encoding='utf-8', newline='').write(s)
print('p28 OK')
