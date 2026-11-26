# -*- coding: utf-8 -*-
# p12: 工作台快捷入口 — 文件夹层级展示 + 更多 → 我的收藏
p = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
h = open(p, encoding='utf-8').read()
def rep(old, new, tag):
    global h
    assert h.count(old) == 1, 'anchor x%d: %s' % (h.count(old), tag)
    h = h.replace(old, new)
    print('ok:', tag)

# A) CSS：文件夹 tile 底色 + 图标尺寸
rep('''.pf .pl{width:34px;height:34px;border-radius:9px;display:flex;align-items:center;justify-content:center;font-size:16px;color:#fff}''',
    '''.pf .pl{width:34px;height:34px;border-radius:9px;display:flex;align-items:center;justify-content:center;font-size:16px;color:#fff}
.pf .pl.fdir{background:linear-gradient(135deg,#f59e0b,#f97316);font-size:20px}
.pf .cnt{font-size:10px;color:var(--dim)}''',
    'A css')

# B) 快捷入口卡 HTML：crumb + 更多按钮
rep('''    <div class="card"><h3><span class="dot"></span>快捷入口 · 我的收藏 <span class="dim" style="font-size:11px">点击打开网站</span></h3>
      <div class="pf-grid" id="pfGrid"></div>
      <div class="empty" id="pfEmpty" style="display:none">收藏夹为空，请先在收藏夹中添加网站</div>''',
    '''    <div class="card"><h3><span class="dot"></span>快捷入口 · 我的收藏 <span class="dim" style="font-size:11px">点站点打开 · 点📁文件夹查看内部链接 · 「更多」进完整收藏夹</span></h3>
      <div id="pfCrumb" style="display:none;align-items:center;gap:8px;font-size:12px;margin:2px 0 10px"></div>
      <div class="pf-grid" id="pfGrid"></div>
      <div class="empty" id="pfEmpty" style="display:none">收藏夹为空，请先在收藏夹中添加网站</div>
      <button type="button" class="ghost" id="btnPfMore" style="margin-top:10px;font-size:12px">更多站点与文件夹 →</button>''',
    'B card html')

# C) renderPf 重写（层级 + 文件夹钻取 + 空态区分）
old_pf = '''function renderPf() {
  // 工作台快捷入口 = 收藏夹（显示真实网站 favicon；无图标回退彩色首字母）
  const bms = P.bookmarks || [];
  if (!P.bmIcons && !P.bmIconsReq) { P.bmIconsReq = 1; call('bm_icons'); }
  $('#pfEmpty').style.display = bms.length ? 'none' : '';
  $('#pfGrid').innerHTML = '';
  bms.forEach(b => {
    const m = pfMeta(b.platform || b.name);
    const d = document.createElement('div');
    d.className = 'pf';
    const ico = (P.bmIcons || {})[b.id];
    let pl;
    if (ico) pl = `<div class="pl pf-ico"><img src="${ico}" alt="" title="${esc(b.name)}"></div>`;
    else pl = `<div class="pl" style="background:${m.c}">${(b.name || '?')[0]}</div>`;
    d.innerHTML = pl + `<span title="${esc(b.name)}">${esc(b.name)}</span>`;
    d.onclick = () => { if (!b.url) return; d.classList.add('busy'); call('bm_open', {url: b.url, platform: b.platform || ''}); };
    $('#pfGrid').appendChild(d);
  });
}'''
new_pf = '''let pfFid = 0;  // 快捷入口当前所在文件夹（0=根/我的收藏）
function pfDesc(id) {  // 递归统计文件夹内含项数（站点+子文件夹）
  const all = P.bookmarks || [];
  let n = 0;
  const walk = fid => { all.forEach(x => { if (x.parentId === fid) { n++; if (x.isFolder) walk(x.id); } }); };
  walk(id);
  return n;
}
function renderPf() {
  // 工作台快捷入口 = 收藏夹层级（根=站点+文件夹；点文件夹进入查看内部链接）
  const all = P.bookmarks || [];
  if (!P.bmIcons && !P.bmIconsReq) { P.bmIconsReq = 1; call('bm_icons'); }
  const cr = $('#pfCrumb');
  if (pfFid === 0) {
    cr.style.display = 'none';
  } else {
    cr.style.display = 'flex';
    let names = [], fid = pfFid;
    while (fid) { const f = all.find(x => x.id === fid); if (!f) break; names.unshift(f.name); fid = f.parentId; }
    cr.innerHTML = '<span class="up" style="cursor:pointer;color:var(--acc)">‹ 上级</span><span style="opacity:.75">📁 ' + esc(names.join(' › ')) + '</span>';
    cr.querySelector('.up').onclick = () => { pfFid = 0; renderPf(); };
  }
  const kids = all.filter(x => x.parentId === pfFid);
  const folders = kids.filter(x => x.isFolder).sort((a, b) => (a.sort || 0) - (b.sort || 0));
  const sites = kids.filter(x => !x.isFolder).sort((a, b) => (a.sort || 0) - (b.sort || 0));
  const emp = $('#pfEmpty');
  if (!all.length) { emp.style.display = ''; emp.innerHTML = '收藏夹为空，请先在收藏夹中添加网站'; }
  else if (!kids.length && pfFid) { emp.style.display = ''; emp.innerHTML = '该文件夹暂无收藏'; }
  else emp.style.display = 'none';
  const grid = $('#pfGrid');
  grid.innerHTML = '';
  folders.concat(sites).forEach(b => {
    const d = document.createElement('div');
    d.className = 'pf';
    if (b.isFolder) {
      const cnt = pfDesc(b.id);
      d.innerHTML = '<div class="pl fdir">📁</div><span title="' + esc(b.name + '（文件夹，含 ' + cnt + ' 项）') + '">' + esc(b.name) + '</span><span class="cnt">' + cnt + ' 项</span>';
      d.onclick = () => { pfFid = b.id; renderPf(); };
    } else {
      const m = pfMeta(b.platform || b.name);
      const ico = (P.bmIcons || {})[b.id];
      let pl;
      if (ico) pl = `<div class="pl pf-ico"><img src="${ico}" alt="" title="${esc(b.name)}"></div>`;
      else pl = `<div class="pl" style="background:${m.c}">${(b.name || '?')[0]}</div>`;
      d.innerHTML = pl + `<span title="${esc(b.name)}">${esc(b.name)}</span>`;
      d.onclick = () => { if (!b.url) return; d.classList.add('busy'); call('bm_open', {url: b.url, platform: b.platform || ''}); };
    }
    grid.appendChild(d);
  });
}'''
rep(old_pf, new_pf, 'C renderPf')

# D) 更多按钮：跳到「我的收藏」并保持当前文件夹上下文
rep('''renderPf();
bindPushForm();''',
    '''renderPf();
(function () {
  const m = $('#btnPfMore');
  if (!m || m.dataset.b) return;
  m.dataset.b = '1';
  m.onclick = () => { bmCurFolder = pfFid; renderBookmarks(); switchPage('bookmarks'); };
})();
bindPushForm();''',
    'D more bind')

open(p, 'w', encoding='utf-8', newline='').write(h)
print('p12 ALL OK')
