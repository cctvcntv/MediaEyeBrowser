# -*- coding: utf-8 -*-
"""修复：添加收藏对话框坐标被二次 DPI 缩放 → 跑到屏幕外（用户看不到、且父窗模态 → 点页面响提示音）"""
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()

old = '''    const int DW = 406, DH = 250;  // 加高，容纳文件夹行与按钮
    HWND d = CreateWindowExW(WS_EX_DLGMODALFRAME, L"MEBmDlgClass", title.c_str(),
                             WS_POPUP | WS_CAPTION | WS_SYSMENU,
                             0, 0, D(DW), D(DH), parent, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (!d) { g_bmDlg.ok = false; return g_bmDlg; }
    RECT pr;
    GetWindowRect(parent, &pr);
    int px = pr.left + (pr.right - pr.left - DW) / 2;
    int py = pr.top + (pr.bottom - pr.top - DH) / 2;
    SWPD(d, nullptr, px, py, 0, 0, SWP_NOSIZE | SWP_NOZORDER);
    ShowWindow(d, SW_SHOW);'''

new = '''    const int DW = 406, DH = 250;  // 设计像素
    const int dw = D(DW), dh = D(DH);   // 物理尺寸（对话框真实大小）
    HWND d = CreateWindowExW(WS_EX_DLGMODALFRAME, L"MEBmDlgClass", title.c_str(),
                             WS_POPUP | WS_CAPTION | WS_SYSMENU,
                             0, 0, dw, dh, parent, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (!d) { g_bmDlg.ok = false; return g_bmDlg; }
    RECT pr;
    GetWindowRect(parent, &pr);
    // 注意：此处必须用物理坐标直接 SetWindowPos —— 之前先把物理坐标算好又交给 SWPD()，
    // 被 D() 二次缩放（250% 下 ×2.5）→ 对话框跑到屏幕外（表现为"点了没反应"+父窗模态点页面响提示音）
    int px = pr.left + (pr.right - pr.left - dw) / 2;
    int py = pr.top + (pr.bottom - pr.top - dh) / 2;
    HMONITOR mon = MonitorFromWindow(parent, MONITOR_DEFAULTTONEAREST);   // 兜底：夹到当前显示器工作区内
    MONITORINFO mi = { sizeof(mi) };
    if (GetMonitorInfoW(mon, &mi)) {
        if (px < mi.rcWork.left) px = mi.rcWork.left;
        if (py < mi.rcWork.top) py = mi.rcWork.top;
        if (px + dw > mi.rcWork.right) px = mi.rcWork.right - dw;
        if (py + dh > mi.rcWork.bottom) py = mi.rcWork.bottom - dh;
        if (px < mi.rcWork.left) px = mi.rcWork.left;
        if (py < mi.rcWork.top) py = mi.rcWork.top;
    }
    ::SetWindowPos(d, HWND_TOP, px, py, dw, dh, SWP_SHOWWINDOW);   // 物理坐标 + 置顶（确保盖在 WebView2 之上）
    SetForegroundWindow(d);'''

assert s.count(old) == 1, s.count(old)
open(f, 'w', encoding='utf-8', newline='').write(s.replace(old, new))
print('ok: 对话框定位修复（物理坐标 + 置顶 + 工作区夹取）')
