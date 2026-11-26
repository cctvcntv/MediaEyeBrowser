# -*- coding: utf-8 -*-
"""F4b：把校验提示从模态 MessageBox 换成应用自带 ToastMsg（非阻塞、可自动化、体验一致）"""
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()
old = '''            if (nm.empty()) {                       // 名称必填（避免无名条目）
                MessageBoxW(h, isFolderDlg ? L"请输入文件夹名称。" : L"请输入名称。",
                            L"收藏", MB_OK | MB_ICONINFORMATION);
                SetFocus(g_bmDlg.edName);
                return 0;                           // 不关闭对话框，保留用户已填内容
            }
            if (!isFolderDlg && ur.empty()) {       // 收藏项必须有网址（文件夹地址栏默认为空）
                MessageBoxW(h, L"请输入要收藏的网址。", L"添加收藏", MB_OK | MB_ICONINFORMATION);
                SetFocus(g_bmDlg.edUrl);
                return 0;
            }'''
new = '''            if (nm.empty()) {                       // 名称必填（避免无名条目）
                ToastMsg(isFolderDlg ? "请输入文件夹名称" : "请输入名称");
                SetFocus(g_bmDlg.edName);
                return 0;                           // 不关闭对话框，保留用户已填内容
            }
            if (!isFolderDlg && ur.empty()) {       // 收藏项必须有网址（文件夹地址栏默认为空）
                ToastMsg("请输入要收藏的网址");
                SetFocus(g_bmDlg.edUrl);
                return 0;
            }'''
assert s.count(old) == 1
open(f, 'w', encoding='utf-8', newline='').write(s.replace(old, new))
print('ok: 校验提示改为 ToastMsg')
