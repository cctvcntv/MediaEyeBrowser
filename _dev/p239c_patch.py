# -*- coding: utf-8 -*-
"""p239c: 弹窗内条目右键菜单（自建原生菜单，直接用 bookmark id 执行动作）
   原实现把 bookmark id 当 ID_BM_BASE+index 传给 WM_APP_BM_MENU，索引越界 → 菜单不出现。"""
import io, sys
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, encoding='utf-8', newline='').read()

old = '''    case WM_RBUTTONUP: {                        // 条目右键：Chrome 同款书签菜单
        int idx = g_bmPopHot;
        if (idx >= 0 && idx < (int)g_bmPopItems.size()) {
            int bmId = g_bmPopItems[idx].id;
            BmPopHide();
            PostMessageW(g_hwnd, WM_APP_BM_MENU, (WPARAM)bmId, 0);
        } else {
            BmPopHide();
        }
        return 0;
    }'''
new = '''    case WM_RBUTTONUP: {                        // 条目右键：书签操作菜单（自建，按 id 执行）
        int idx = g_bmPopHot;
        if (idx < 0 || idx >= (int)g_bmPopItems.size()) { BmPopHide(); return 0; }
        Bookmark b = g_bmPopItems[idx];
        POINT pt; GetCursorPos(&pt);
        HMENU m = CreatePopupMenu();
        AppendMenuW(m, MF_STRING, 1, L"打开");
        AppendMenuW(m, MF_STRING, 2, L"在新标签页中打开");
        if (!b.isFolder && !b.url.empty()) AppendMenuW(m, MF_STRING, 3, L"复制网址");
        else AppendMenuW(m, MF_STRING | MF_GRAYED, 3, L"复制网址");
        AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
        AppendMenuW(m, MF_STRING, 4, L"修改…");
        AppendMenuW(m, MF_STRING, 5, L"删除");
        if (b.isFolder) {
            AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
            AppendMenuW(m, MF_STRING, 6, L"在此文件夹新建书签…");
            AppendMenuW(m, MF_STRING, 7, L"在此文件夹新建子文件夹…");
        }
        int cmd = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, g_hwnd, nullptr);
        DestroyMenu(m);
        BmPopHide();
        if (cmd == 1) {
            OpenBmById(b.id);
        } else if (cmd == 2) {
            if (b.isFolder) {
                auto all2 = AppCore::inst().listBookmarks();
                for (auto& x : all2) if (x.parentId == b.id && !x.isFolder)
                    CreateTab(u8to16(x.url), x.platform, x.id, true);
            } else {
                CreateTab(u8to16(b.url), b.platform, b.id);
            }
            SetConsoleMode(false);
        } else if (cmd == 3) {
            std::wstring wu = u8to16(b.url);
            if (!wu.empty() && OpenClipboard(g_hwnd)) {
                EmptyClipboard();
                size_t by = (wu.size() + 1) * sizeof(wchar_t);
                HGLOBAL hm = GlobalAlloc(GMEM_MOVEABLE, by);
                if (hm) {
                    void* d = GlobalLock(hm);
                    if (d) { memcpy(d, wu.c_str(), by); GlobalUnlock(hm); SetClipboardData(CF_UNICODETEXT, hm); }
                    else GlobalFree(hm);
                }
                CloseClipboard();
                ToastMsg("网址已复制");
            }
        } else if (cmd == 4) {
            BmmEditDialog(&b, b.parentId);
            RefreshBookmarkBar();
        } else if (cmd == 5) {
            AppCore::inst().delBookmark(b.id);
            RefreshBookmarkBar();
            PushState();
            ToastMsg("已删除书签");
        } else if (cmd == 6) {
            BmmEditDialog(nullptr, b.id);
            RefreshBookmarkBar();
        } else if (cmd == 7) {
            Bookmark nf{}; nf.isFolder = true; nf.parentId = b.id;
            BmmEditDialog(nullptr, b.id);
            RefreshBookmarkBar();
        }
        return 0;
    }'''
if s.count(old) != 1:
    print('FAIL 锚点 count=%d' % s.count(old)); sys.exit(1)
s = s.replace(old, new, 1)
io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('[ok] 弹窗条目右键菜单改为按 id 执行')
