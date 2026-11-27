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

# 回归根因：按下就 SetCapture，并在 mouseup 时先 ReleaseCapture 再转发给按钮，
# 导致按钮收到 WM_CAPTURECHANGED 丢失按下状态 → 不产生 BN_CLICKED → 点标签不切换。
# 修法：只有真正进入拖拽才捕获；普通点击完全走按钮原逻辑，捕获在转发之后释放。
old = '''    // ---- 左键拖拽换位 ----
    if (m == WM_LBUTTONDOWN && idx >= 0 && idx < (int)g_tabs.size()) {
        g_tabDragFrom = idx;
        g_tabDragging = false;
        GetCursorPos(&g_tabDragStart);
        SetCapture(h);
        LRESULT r = g_tabBtnOrigProc ? CallWindowProcW(g_tabBtnOrigProc, h, m, w, l) : DefWindowProcW(h, m, w, l);
        return r;
    }
    if (m == WM_MOUSEMOVE && g_tabDragFrom >= 0 && GetCapture() == h) {
        POINT pt; GetCursorPos(&pt);
        if (!g_tabDragging && (abs(pt.x - g_tabDragStart.x) > D(6) || abs(pt.y - g_tabDragStart.y) > D(6))) {
            g_tabDragging = true;
            SetCursor(LoadCursorW(nullptr, IDC_SIZEWE));      // 拖拽光标（Chrome 同款手感）
        }
        if (g_tabDragging) {                                  // 拖拽中：更新落点指示条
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
        }
    }
    if (m == WM_LBUTTONUP && g_tabDragFrom >= 0) {
        int from = g_tabDragFrom;
        bool dragged = g_tabDragging;
        g_tabDragFrom = -1;
        g_tabDragging = false;
        if (GetCapture() == h) ReleaseCapture();
        TabCueHide();
        if (dragged) {
            POINT pt; GetCursorPos(&pt);
            int to = TabIndexAtScreen(pt);
            if (to >= 0 && to != from) MoveTabOrder(from, to);
            return 0;                                          // 吞掉点击，避免换位后又激活
        }
    }'''

new = '''    // ---- 左键拖拽换位（只有真正拖起来才捕获鼠标，普通点击不干扰按钮激活）----
    if (m == WM_LBUTTONDOWN && idx >= 0 && idx < (int)g_tabs.size()) {
        g_tabDragFrom = idx;
        g_tabDragging = false;
        GetCursorPos(&g_tabDragStart);
        LRESULT r = g_tabBtnOrigProc ? CallWindowProcW(g_tabBtnOrigProc, h, m, w, l) : DefWindowProcW(h, m, w, l);
        return r;
    }
    if (m == WM_MOUSEMOVE && g_tabDragFrom >= 0) {
        POINT pt; GetCursorPos(&pt);
        if (!g_tabDragging && (abs(pt.x - g_tabDragStart.x) > D(6) || abs(pt.y - g_tabDragStart.y) > D(6))) {
            g_tabDragging = true;
            SetCapture(h);                                    // 进入拖拽才捕获，避免抢走按钮的点击
            SetCursor(LoadCursorW(nullptr, IDC_SIZEWE));
        }
        if (g_tabDragging) {                                  // 拖拽中：更新落点指示条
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
        }
    }
    if (m == WM_LBUTTONUP && g_tabDragFrom >= 0) {
        int from = g_tabDragFrom;
        bool dragged = g_tabDragging;
        g_tabDragFrom = -1;
        g_tabDragging = false;
        TabCueHide();
        if (dragged) {
            if (GetCapture() == h) ReleaseCapture();
            POINT pt; GetCursorPos(&pt);
            int to = TabIndexAtScreen(pt);
            if (to >= 0 && to != from) MoveTabOrder(from, to);
            return 0;                                          // 吞掉点击，避免换位后又激活
        }
        // 普通点击：先交给按钮自身处理（激活标签），之后才释放捕获
        LRESULT r = g_tabBtnOrigProc ? CallWindowProcW(g_tabBtnOrigProc, h, m, w, l) : DefWindowProcW(h, m, w, l);
        if (GetCapture() == h) ReleaseCapture();
        return r;
    }'''

rep(old, new, '标签点击恢复：拖拽才捕获 + 先转发后释放')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('done')
