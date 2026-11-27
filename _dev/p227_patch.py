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

# ① 落点指示条：改用独立 TOPMOST 细条窗口（子按钮会盖住父窗口绘制的线）
rep('static int   g_tabDragFrom = -1;      // 拖拽源索引',
    '''static HWND  g_tabCue = nullptr;      // 标签拖拽落点指示条（独立 TOPMOST 细窗，避免被标签按钮盖住）
static int   g_tabDragFrom = -1;      // 拖拽源索引''', '指示条窗口句柄')

rep('''static void MoveTabOrder(int from, int to) {''',
'''// 显示/隐藏标签落点指示条（屏幕坐标 x）
static void TabCueShow(int screenX, int topY, int height) {
    if (!g_tabCue) {
        g_tabCue = CreateWindowExW(WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TRANSPARENT,
                                   L"STATIC", L"", WS_POPUP, 0, 0, D(3), D(22), g_hwnd, nullptr, nullptr, nullptr);
    }
    if (!g_tabCue) return;
    SetWindowPos(g_tabCue, HWND_TOPMOST, screenX - D(1), topY, max(2, D(3)), height, SWP_NOACTIVATE | SWP_SHOWWINDOW);
    RedrawWindow(g_tabCue, nullptr, nullptr, RDW_INVALIDATE | RDW_UPDATENOW);
}
static void TabCueHide() {
    if (g_tabCue) ShowWindow(g_tabCue, SW_HIDE);
}

static void MoveTabOrder(int from, int to) {''', '指示条显示/隐藏')

# ② 拖动时更新指示条位置（在 TabBtnProc 的 mousemove 分支里）
rep('''        if (g_tabDragging) {                                  // 拖拽中：刷新标签栏落点指示线
            RECT lr = { 0, 0, D(4000), D(30) };
            InvalidateRect(g_hwnd, &lr, FALSE);
            return 0;
        }''',
'''        if (g_tabDragging) {                                  // 拖拽中：更新落点指示条
            int lineX = -1, topY = 0, hgt = D(22);
            for (int i = 0; i < (int)g_tabs.size(); ++i) {
                HWND tb = GetDlgItem(g_hwnd, 3000 + i);
                if (!tb) continue;
                RECT br; GetWindowRect(tb, &br);
                if (i == 0) { topY = br.top + D(4); hgt = (br.bottom - br.top) - D(8); }
                if (pt.x < (br.left + br.right) / 2) { lineX = br.left; break; }
                lineX = br.right;
            }
            if (lineX > 0) TabCueShow(lineX, topY, hgt);
            return 0;
        }''', '拖动中更新指示条')

# ③ 拖拽结束/取消时隐藏
rep('''        if (GetCapture() == h) ReleaseCapture();
        if (dragged) {''',
'''        if (GetCapture() == h) ReleaseCapture();
        TabCueHide();
        if (dragged) {''', '拖拽结束隐藏指示条')

# ④ 去掉父窗口里那条画在子按钮下面的线（留着也没用，反而费一次遍历）
rep('''        // 标签拖拽落点指示线（Chrome：2px 主色竖线贴在插入位置）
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
''', '', '移除父窗口内的指示线绘制')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('done')
