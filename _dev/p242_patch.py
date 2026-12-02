# -*- coding: utf-8 -*-
"""p242: ① 弹窗右键菜单动作修复（新标签页走 OpenBmById）② 「打开书签管理器」→「打开我的收藏」"""
import io
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, encoding='utf-8', newline='').read()
n = 0

# A) OpenPanelCollect
a = 'static void OpenBmById(int bid) {'
b = r'''// 打开工作台并切到「我的收藏」栏目
static void OpenPanelCollect() {
    SetConsoleMode(true);
    if (!g_panelWebview) return;
    const wchar_t* js =
        L"(function(){var t='\u6211\u7684\u6536\u85cf';"
        L"var all=document.querySelectorAll('*');"
        L"for(var i=0;i<all.length;i++){var el=all[i];"
        L"if(el.children.length===0&&(el.textContent||'').trim()===t){"
        L"var p=el;for(var k=0;k<3&&p;k++){p.click();p=p.parentElement;}return 'ok';}}"
        L"return 'nf';})()";
    g_panelWebview->ExecuteScript(js, nullptr);
    MobileDebug("panel: goto collect");
}
static void OpenBmById(int bid) {'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] 新增 OpenPanelCollect')
else:
    print('[FAIL] OpenBmById 锚点 %d' % s.count(a))

# B) 菜单文案
old_txt = 'AppendMenuW(m, MF_STRING, 14, L"打开书签管理器");'
new_txt = 'AppendMenuW(m, MF_STRING, 14, L"打开我的收藏");'
c = s.count(old_txt)
s = s.replace(old_txt, new_txt)
print('[ok] 菜单文案替换 %d 处' % c); n += c

# C) 动作
a2 = '''        } else if (r == 14) {                                   // 打开书签管理器
            ShowBmManager();'''
b2 = '''        } else if (r == 14) {                                   // 打开我的收藏（工作台栏目）
            OpenPanelCollect();'''
if s.count(a2) == 1:
    s = s.replace(a2, b2, 1); n += 1; print('[ok] r==14 动作改为打开我的收藏')
else:
    print('[FAIL] r==14 锚点 %d' % s.count(a2))

# D) 弹窗右键「在新标签页中打开」
a3 = '''        } else if (cmd == 2) {
            if (b.isFolder) {
                auto all2 = AppCore::inst().listBookmarks();
                for (auto& x : all2) if (x.parentId == b.id && !x.isFolder)
                    CreateTab(u8to16(x.url), x.platform, x.id, true);
            } else {
                CreateTab(u8to16(b.url), b.platform, b.id);
            }
            SetConsoleMode(false);'''
b3 = '''        } else if (cmd == 2) {                     // 在新标签页中打开（复用 OpenBmById 已验证路径）
            if (b.isFolder) {
                auto all2 = AppCore::inst().listBookmarks();
                for (auto& x : all2) if (x.parentId == b.id && !x.isFolder) OpenBmById(x.id);
            } else {
                OpenBmById(b.id);
            }'''
if s.count(a3) == 1:
    s = s.replace(a3, b3, 1); n += 1; print('[ok] 在新标签页中打开改走 OpenBmById')
else:
    print('[FAIL] cmd==2 锚点 %d' % s.count(a3))

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('共 %d 处' % n)
