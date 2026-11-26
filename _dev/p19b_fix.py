# -*- coding: utf-8 -*-
# p19b 修正 + main 编译修
# 1) main: 补 shlobj include；import 块内 break -> return
m = open(r'D:\AIbrower\MediaEyeBrowser\main.cpp', encoding='utf-8').read()
def rep(old, new, tag, n=1):
    global m
    assert m.count(old) == n, 'main anchor x%d: %s' % (m.count(old), tag)
    m = m.replace(old, new)
    print('ok:', tag)
rep('#include <shellapi.h>', '#include <shellapi.h>\n#include <shlobj.h>', 'include shlobj')
rep('''            ToastMsg("未找到 " + u16to8(who) + " 收藏夹文件（Bookmarks），请先在该浏览器中登录并收藏过网站");
            break;''', '''            ToastMsg("未找到 " + u16to8(who) + " 收藏夹文件（Bookmarks），请先在该浏览器中登录并收藏过网站");
            return;''', 'break1')
rep('''        if (txt.empty()) { ToastMsg("收藏夹文件为空，无法导入"); break; }''',
    '''        if (txt.empty()) { ToastMsg("收藏夹文件为空，无法导入"); return; }''', 'break2')
rep('''        if (!roots) { ToastMsg("收藏夹文件解析失败（roots 缺失）"); break; }''',
    '''        if (!roots) { ToastMsg("收藏夹文件解析失败（roots 缺失）"); return; }''', 'break3')
open(r'D:\AIbrower\MediaEyeBrowser\main.cpp', 'w', encoding='utf-8', newline='').write(m)

# 2) panel: 导入按钮绑定改挂在 btnBmAdd 绑定行后
p = open(r'D:\AIbrower\MediaEyeBrowser\panel\panel.html', encoding='utf-8').read()
old = "$('#btnBmAdd').onclick = ()=>{ const url=prompt('网址（https://…）'); if(url==null||!url.trim())return; const name=prompt('名称', url.trim()); if(name==null)return; call('bm_add',{name:name.trim(), url:url.trim(), platform:'', parentId:bmCurFolder}); };"
assert p.count(old) == 1, 'bmadd anchor'
new = old + """
(function () {
  const mk = (sel, src) => {
    const b = $(sel);
    if (!b || b.dataset.b) return;
    b.dataset.b = '1';
    b.onclick = () => {
      const o = b.textContent;
      b.disabled = true; b.textContent = '导入中…';
      call('import_bm', {src});
      setTimeout(() => { b.disabled = false; b.textContent = o; }, 2500);
    };
  };
  mk('#btnImpChrome', 'chrome');
  mk('#btnImpYandex', 'yandex');
})();"""
p = p.replace(old, new)
open(p, 'w', encoding='utf-8', newline='').write(p)
print('ok: import bind after btnBmAdd')
print('p19b ALL OK')
