# -*- coding: utf-8 -*-
"""F2 修复：地址栏在“空输入”时也必须刷新（否则点收藏/启动后地址栏始终空白，
   用户看不到当前网址）。仍保留“用户正在输入时不覆盖”的原意。"""
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()
old = '''            t->url = uri;  // 总是同步标签 URL
            if (GetFocus() != g_addrEdit) SetWindowTextW(g_addrEdit, uri);  // 用户输入中不覆盖'''
new = '''            t->url = uri;  // 总是同步标签 URL
            // 用户正在输入（有焦点且已有内容）时不覆盖；输入框为空时必须刷新，
            // 否则点收藏项/新建标签后地址栏会一直空白（用户看不到当前网址）
            bool typing = (GetFocus() == g_addrEdit) && (GetWindowTextLengthW(g_addrEdit) > 0);
            if (!typing) SetWindowTextW(g_addrEdit, uri);'''
assert s.count(old) == 1
open(f, 'w', encoding='utf-8', newline='').write(s.replace(old, new))
print('ok: 地址栏空输入时刷新')
