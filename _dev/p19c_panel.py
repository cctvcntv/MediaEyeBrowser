# -*- coding: utf-8 -*-
f = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
h = open(f, encoding='utf-8').read()
old = "$('#btnBmAdd').onclick = ()=>{ const url=prompt('网址（https://…）'); if(url==null||!url.trim())return; const name=prompt('名称', url.trim()); if(name==null)return; call('bm_add',{name:name.trim(), url:url.trim(), platform:'', parentId:bmCurFolder}); };"
assert h.count(old) == 1, 'bmadd anchor x%d' % h.count(old)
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
h = h.replace(old, new)
open(f, 'w', encoding='utf-8', newline='').write(h)
print('p19c OK: import bind inserted')
