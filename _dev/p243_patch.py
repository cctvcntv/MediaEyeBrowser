# -*- coding: utf-8 -*-
"""p243: 自绘菜单点击不生效 → 交互改为「轮询」驱动（不依赖捕获/消息路由）
   现象：菜单能弹出但点任何一项都没反应（真实鼠标与合成鼠标都一样）。
   做法：PeekMessage 排空消息 + GetAsyncKeyState/GetCursorPos 判定按下-抬起与命中行，
        捕获/焦点/窗口 region 都不再是命中前提。"""
import io, sys
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, encoding='utf-8', newline='').read()

old = '''    SetCapture(g_meWnd);
    SetFocus(g_meWnd);
    MSG msg;
    while (!g_meDone && GetMessageW(&msg, nullptr, 0, 0)) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    if (GetCapture() == g_meWnd) ReleaseCapture();'''

new = '''    SetCapture(g_meWnd);
    SetFocus(g_meWnd);
    // ---- 轮询驱动：不依赖捕获/消息路由（曾出现「菜单弹出但点不中」）----
    bool prevDown = (GetAsyncKeyState(VK_LBUTTON) & 0x8000) != 0;
    while (!g_meDone) {
        MSG msg;
        while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE)) {
            if (msg.message == WM_QUIT) { g_meResult = 0; g_meDone = true; break; }
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
        if (g_meDone) break;
        if (GetAsyncKeyState(VK_ESCAPE) & 0x8000) { g_meResult = 0; break; }
        POINT cp; GetCursorPos(&cp);
        RECT wr; GetWindowRect(g_meWnd, &wr);
        bool inside = (cp.x >= wr.left && cp.x < wr.right && cp.y >= wr.top && cp.y < wr.bottom);
        int idx = -1;
        if (inside) {
            int yy = cp.y - wr.top, cur = D(MEMENU_PAD);
            for (int i = 0; i < (int)g_meItems.size(); i++) {
                int hh = g_meItems[i].sep ? D(9) : D(MEMENU_ROWH);
                if (yy >= cur && yy < cur + hh) {
                    if (!g_meItems[i].sep && g_meItems[i].enabled) idx = i;
                    break;
                }
                cur += hh;
            }
        }
        if (idx != g_meHot) { g_meHot = idx; InvalidateRect(g_meWnd, nullptr, FALSE); }
        bool down = (GetAsyncKeyState(VK_LBUTTON) & 0x8000) != 0;
        if (down && !prevDown && !inside) { g_meResult = 0; break; }      // 按在外侧 → 取消
        if (!down && prevDown) {                                          // 抬起 → 命中判定
            g_meResult = (inside && idx >= 0) ? g_meItems[idx].id : 0;
            break;
        }
        prevDown = down;
        Sleep(8);
    }
    if (GetCapture() == g_meWnd) ReleaseCapture();'''

if s.count(old) != 1:
    print('FAIL 锚点 count=%d' % s.count(old)); sys.exit(1)
s = s.replace(old, new, 1)
io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('[ok] 自绘菜单交互改为轮询')
