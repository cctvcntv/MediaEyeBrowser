# -*- coding: utf-8 -*-
"""p247: 收藏对话框三模式统一
   ① 文件夹模式（添加/新建/重命名文件夹）不再显示「网址」行，窗口相应变矮
   ② 三模式共用同一套布局/间距/按钮/文件夹下拉（名称在上、文件夹在下、按钮右对齐）
   ③ 「添加网页…」菜单项改为专用 id=21 直接调 AddCurrentToBookmarks（原来复用 r==6 分支导致串到文件夹弹窗）
"""
import io, sys
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, encoding='utf-8', newline='').read()
n = 0

# ---- 1) BmDlgCtx 加 folderMode ----
a = '''    std::wstring name, url;
    int folderId = 0;  // 选择的父文件夹（0=根"收藏夹"）'''
b = '''    std::wstring name, url;
    bool folderMode = false;   // true=文件夹模式（不显示网址行）
    int folderId = 0;  // 选择的父文件夹（0=根"收藏夹"）'''
if s.count(a) == 1: s = s.replace(a, b, 1); n += 1; print('[ok] BmDlgCtx.folderMode')
else: print('[FAIL] BmDlgCtx 锚点 %d' % s.count(a))

# ---- 2) WM_CREATE：网址行条件创建 + 文件夹/按钮随模式上移 ----
a = '''        HWND lu = CW(L"STATIC", L"网址：", WS_CHILD | WS_VISIBLE, 16, 62, 58, 22, h, (HMENU)202, nullptr, nullptr);
        SendMessageW(lu, WM_SETFONT, (WPARAM)f, TRUE);
        g_bmDlg.edUrl = CW(L"EDIT", L"", WS_CHILD | WS_VISIBLE | WS_BORDER | WS_TABSTOP | ES_AUTOHSCROLL,
                                      84, 59, 304, 25, h, (HMENU)203, nullptr, nullptr);
        SendMessageW(g_bmDlg.edUrl, WM_SETFONT, (WPARAM)f, TRUE);
        // 文件夹：下拉选择父文件夹（0 = 根"收藏夹"）
        HWND lf = CW(L"STATIC", L"文件夹：", WS_CHILD | WS_VISIBLE, 16, 100, 58, 22, h, (HMENU)204, nullptr, nullptr);
        SendMessageW(lf, WM_SETFONT, (WPARAM)f, TRUE);
        g_bmDlg.edFolder = CW(L"COMBOBOX", L"", WS_CHILD | WS_VISIBLE | WS_TABSTOP | CBS_DROPDOWNLIST | WS_VSCROLL,
                                         84, 97, 304, 160, h, (HMENU)205, nullptr, nullptr);'''
b = '''        // 文件夹模式下不创建「网址」行（文件夹没有网址）
        const bool fm = g_bmDlg.folderMode;
        const int yFolder = fm ? 62 : 100;     // 文件夹行的 y
        if (!fm) {
            HWND lu = CW(L"STATIC", L"网址：", WS_CHILD | WS_VISIBLE, 16, 62, 58, 22, h, (HMENU)202, nullptr, nullptr);
            SendMessageW(lu, WM_SETFONT, (WPARAM)f, TRUE);
            g_bmDlg.edUrl = CW(L"EDIT", L"", WS_CHILD | WS_VISIBLE | WS_BORDER | WS_TABSTOP | ES_AUTOHSCROLL,
                                          84, 59, 304, 25, h, (HMENU)203, nullptr, nullptr);
            SendMessageW(g_bmDlg.edUrl, WM_SETFONT, (WPARAM)f, TRUE);
        }
        // 文件夹：下拉选择父文件夹（0 = 根"收藏夹"）
        HWND lf = CW(L"STATIC", L"文件夹：", WS_CHILD | WS_VISIBLE, 16, yFolder, 58, 22, h, (HMENU)204, nullptr, nullptr);
        SendMessageW(lf, WM_SETFONT, (WPARAM)f, TRUE);
        g_bmDlg.edFolder = CW(L"COMBOBOX", L"", WS_CHILD | WS_VISIBLE | WS_TABSTOP | CBS_DROPDOWNLIST | WS_VSCROLL,
                                         84, yFolder - 3, 304, 160, h, (HMENU)205, nullptr, nullptr);'''
if s.count(a) == 1: s = s.replace(a, b, 1); n += 1; print('[ok] WM_CREATE 条件创建网址行')
else: print('[FAIL] WM_CREATE 锚点 %d' % s.count(a))

a = '''        HWND ok = CW(L"BUTTON", L"确定", WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_DEFPUSHBUTTON,
                                190, 148, 88, 30, h, (HMENU)IDOK, nullptr, nullptr);
        HWND cancel = CW(L"BUTTON", L"取消", WS_CHILD | WS_VISIBLE | WS_TABSTOP,
                                    288, 148, 88, 30, h, (HMENU)IDCANCEL, nullptr, nullptr);'''
b = '''        const int yBtn = fm ? 104 : 148;       // 按钮行随模式上移，布局统一
        HWND ok = CW(L"BUTTON", L"确定", WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_DEFPUSHBUTTON,
                                190, yBtn, 88, 30, h, (HMENU)IDOK, nullptr, nullptr);
        HWND cancel = CW(L"BUTTON", L"取消", WS_CHILD | WS_VISIBLE | WS_TABSTOP,
                                    288, yBtn, 88, 30, h, (HMENU)IDCANCEL, nullptr, nullptr);'''
if s.count(a) == 1: s = s.replace(a, b, 1); n += 1; print('[ok] 按钮行随模式定位')
else: print('[FAIL] 按钮锚点 %d' % s.count(a))

a = '''        SetWindowTextW(g_bmDlg.edName, g_bmDlg.name.c_str());
        SetWindowTextW(g_bmDlg.edUrl, g_bmDlg.url.c_str());'''
b = '''        SetWindowTextW(g_bmDlg.edName, g_bmDlg.name.c_str());
        if (g_bmDlg.edUrl) SetWindowTextW(g_bmDlg.edUrl, g_bmDlg.url.c_str());'''
if s.count(a) == 1: s = s.replace(a, b, 1); n += 1; print('[ok] 网址字段空指针保护')
else: print('[FAIL] SetWindowText 锚点 %d' % s.count(a))

# ---- 3) WM_COMMAND：用模式判定替代标题嗅探 ----
a = '''            GetWindowTextW(g_bmDlg.edUrl, ub, 2048);
            std::wstring nm = TrimWs(nb), ur = TrimWs(ub);
            wchar_t tb[64] = {};
            GetWindowTextW(h, tb, 64);
            bool isFolderDlg = (wcsstr(tb, L"文件夹") != nullptr);'''
b = '''            if (g_bmDlg.edUrl) GetWindowTextW(g_bmDlg.edUrl, ub, 2048);
            std::wstring nm = TrimWs(nb), ur = TrimWs(ub);
            bool isFolderDlg = g_bmDlg.folderMode;   // 用模式而不是标题猜（标题一变就误判）'''
if s.count(a) == 1: s = s.replace(a, b, 1); n += 1; print('[ok] 模式判定替代标题嗅探')
else: print('[FAIL] WM_COMMAND 锚点 %d' % s.count(a))

# ---- 4) ShowBmDlg：推导 folderMode + 高度随模式 ----
a = '''    g_bmDlg = BmDlgCtx();
    g_bmDlg.name = name;
    g_bmDlg.url = url;
    g_bmDlg.folderId = curFolderId;'''
b = '''    g_bmDlg = BmDlgCtx();
    g_bmDlg.name = name;
    g_bmDlg.url = url;
    g_bmDlg.folderId = curFolderId;
    // 模式统一：标题含「文件夹」= 文件夹模式（无网址行）——所有调用点自动生效
    g_bmDlg.folderMode = (title.find(L"文件夹") != std::wstring::npos);'''
if s.count(a) == 1: s = s.replace(a, b, 1); n += 1; print('[ok] ShowBmDlg 推导 folderMode')
else: print('[FAIL] ShowBmDlg 锚点 %d' % s.count(a))

a = '''    const int DW = 406, DH = 250;  // 设计像素'''
b = '''    const int DW = 406;
    const int DH = g_bmDlg.folderMode ? 208 : 250;   // 文件夹模式少一行网址 → 窗口更矮'''
if s.count(a) == 1: s = s.replace(a, b, 1); n += 1; print('[ok] 对话框高度随模式')
else: print('[FAIL] DW/DH 锚点 %d' % s.count(a))

# ---- 5) 「添加网页…」用专用 id=21，直接调 AddCurrentToBookmarks ----
c = s.count('AppendOwned(m, 6, L"添加网页…");')
s = s.replace('AppendOwned(m, 6, L"添加网页…");', 'AppendOwned(m, 21, L"添加网页…");')
print('[ok] 添加网页 id 6→21 共 %d 处' % c); n += c

a = '''        } else if (r == 13) {                                   // 添加文件夹
            BmDlgCtx rf = ShowBmDlg(g_hwnd, L"添加文件夹", L"新建文件夹", L"", b.isFolder ? b.id : b.parentId);'''
b = '''        } else if (r == 21) {                                   // 添加网页…：直接走当前页收藏对话框
            AddCurrentToBookmarks();
        } else if (r == 13) {                                   // 添加文件夹
            BmDlgCtx rf = ShowBmDlg(g_hwnd, L"添加文件夹", L"新建文件夹", L"", b.isFolder ? b.id : b.parentId);'''
if s.count(a) == 1: s = s.replace(a, b, 1); n += 1; print('[ok] r==21 分支接 AddCurrentToBookmarks')
else: print('[FAIL] r==13 锚点 %d' % s.count(a))

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('共 %d 处' % n)
