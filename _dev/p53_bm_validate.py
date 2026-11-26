# -*- coding: utf-8 -*-
"""F4 修复（真实缺陷）：收藏/文件夹对话框缺少入参校验 —— 空网址也能入库（生成无法打开的收藏）。
   按用户 SOP：入参校验 + 用户可见提示 + 对话框不关闭（不静默丢弃）。
   注意同一对话框过程也用于「新建/重命名文件夹」（网址本就为空）→ 按标题区分。"""
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()
old = '''            wchar_t nb[2048] = {}, ub[2048] = {};
            GetWindowTextW(g_bmDlg.edName, nb, 2048);
            GetWindowTextW(g_bmDlg.edUrl, ub, 2048);
            g_bmDlg.name = nb;
            g_bmDlg.url = ub;'''
new = '''            wchar_t nb[2048] = {}, ub[2048] = {};
            GetWindowTextW(g_bmDlg.edName, nb, 2048);
            GetWindowTextW(g_bmDlg.edUrl, ub, 2048);
            std::wstring nm = TrimWs(nb), ur = TrimWs(ub);
            wchar_t tb[64] = {};
            GetWindowTextW(h, tb, 64);
            bool isFolderDlg = (wcsstr(tb, L"文件夹") != nullptr);
            if (nm.empty()) {                       // 名称必填（避免无名条目）
                MessageBoxW(h, isFolderDlg ? L"请输入文件夹名称。" : L"请输入名称。",
                            L"收藏", MB_OK | MB_ICONINFORMATION);
                SetFocus(g_bmDlg.edName);
                return 0;                           // 不关闭对话框，保留用户已填内容
            }
            if (!isFolderDlg && ur.empty()) {       // 收藏项必须有网址（文件夹地址栏默认为空）
                MessageBoxW(h, L"请输入要收藏的网址。", L"添加收藏", MB_OK | MB_ICONINFORMATION);
                SetFocus(g_bmDlg.edUrl);
                return 0;
            }
            g_bmDlg.name = nm;
            g_bmDlg.url = ur;'''
assert s.count(old) == 1
open(f, 'w', encoding='utf-8', newline='').write(s.replace(old, new))
print('ok: 收藏对话框入参校验（名称必填 / 收藏项网址必填 / 文件夹对话框豁免）')

# 清掉测试残留的空网址收藏
import sqlite3
c = sqlite3.connect(r'D:\AIbrower\MediaEyeBrowser\mediaeye.db', timeout=8)
n = c.execute("DELETE FROM bookmarks WHERE url='' AND is_folder=0 AND name LIKE '%测试%'").rowcount
c.commit()
c.close()
print('清理测试残留行数:', n)
