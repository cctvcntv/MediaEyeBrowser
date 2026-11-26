# -*- coding: utf-8 -*-
"""多方案浏览：阶段5b — 面板 JS（方案卡渲染、编辑器、站点绑定、自动浏览页改方案选择；移除旧表单逻辑）"""
P = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'


def rep(old, new, tag):
    s = open(P, encoding='utf-8', errors='replace').read()
    n = s.count(old)
    assert n == 1, '%s: 锚点命中 %d 次' % (tag, n)
    open(P, 'w', encoding='utf-8', newline='').write(s.replace(old, new, 1))
    print('ok:', tag)


# 1) TITLES
rep("""  settings:['系统设置','浏览行为 · 存储管理']};""",
    """  plans:['浏览方案','多套拟人节奏 · 站点专属'],
  settings:['系统设置','浏览行为已迁移 · 存储管理']};""", 'TITLES')

# 2) bindBr：旧表单 → 方案选择
s = open(P, encoding='utf-8', errors='replace').read()
i = s.find('function bindBr() {')
j = s.find('\nfunction ', i + 10)
assert i > 0 and j > i, 'bindBr 定位失败'
new_br = '''function bindBr() {
  fillPlanSelect();
  if ($('#brGo')) $('#brGo').onclick = () => call('start_browse');
  if ($('#brStop')) $('#brStop').onclick = () => call('stop_browse');
  if ($('#brToPlans')) $('#brToPlans').onclick = () => switchPage('plans');
  if ($('#brPlanSel')) $('#brPlanSel').onchange = () => call('plan_apply', {id: +$('#brPlanSel').value});
}

'''
s = s[:i] + new_br + s[j + 1:]
open(P, 'w', encoding='utf-8', newline='').write(s)
print('ok: bindBr 改写')

# 3) refreshAll / switchPage 钩子
rep("""  renderAccounts(); renderTasks(); renderStream(); renderAlerts(); renderBookmarks(); renderHistory(); renderAlertManage();""",
    """  renderAccounts(); renderTasks(); renderStream(); renderAlerts(); renderBookmarks(); renderHistory(); renderAlertManage();
  renderPlans(); renderAssign(); fillPlanSelect();""", 'refreshAll 钩子')
rep("""  if (name === 'stream') { bindStreamPage(); reqStream(1); }   // 实时信息：载入第一页""",
    """  if (name === 'stream') { bindStreamPage(); reqStream(1); }   // 实时信息：载入第一页
  if (name === 'plans') { renderPlans(); renderAssign(); }     // 浏览方案：刷新方案卡与站点绑定""", 'switchPage 钩子')

# 4) 删掉已失效的旧设置按钮绑定
rep("""$('#btnSaveBehavior').onclick = () => call('browse_set', {store: $('#setStore').checked ? '1' : '0', anthropo: '1'});\n""",
    "", '移除旧 btnSaveBehavior 绑定')

# 5) 追加方案相关函数（放在脚本尾部初始化调用之前）
rep("""fillPlatSelect($('#accPlatform')); fillPlatSelect($('#taskPlatform')); fillPlatSelect($('#alPlatform'));""",
'''/* ---------- 浏览方案（多方案 + 站点专属） ---------- */
let peCur = 0;                                   // 正在编辑的方案 id（0=新建）
function planById(id) { return (P.plans || []).find(x => x.id === Number(id)); }
function hostOf(u) { try { return new URL(u).host.replace(/^www\\./, ''); } catch { return u || ''; } }
function planSummary(pl) {
  const spd = ['从容', '标准', '敏捷'][pl.speed == null ? 1 : pl.speed] || '标准';
  return `节奏 <b>${spd}</b> · 翻屏 <b>${pl.scrollMin}–${pl.scrollMax}%</b> · 停读 <b>${pl.readSec}s</b> + 停留 ${pl.dwellMax}s<br>`
    + `点读 <b>${pl.clickPct}%</b> · 回看 <b>${pl.backPct}%</b> · 回顶 <b>${pl.topPct}%</b> · 深读 ${pl.deepMin}–${pl.deepMax}s<br>`
    + `键盘翻页 <b>${pl.keyPct}%</b> · 鼠标 <b>${pl.mouseSpeed}/10</b> · 采集每 <b>${pl.extractSec}s</b>${pl.store ? ' · 入库' : ''}`
    + `${pl.site ? '<br>专属域名 <b>' + esc(pl.site) + '</b>' : ''}`;
}
function renderPlans() {
  const box = $('#planList'); if (!box) return;
  const list = P.plans || [];
  const activeId = (P.bp && P.bp.planId) || 0;
  box.innerHTML = list.map(pl => `
    <div class="plan${pl.id === activeId ? ' on' : ''}">
      <h4>${esc(pl.name)}
        ${pl.isDefault ? '<span class="pbadge def">默认</span>' : ''}
        ${pl.builtin ? '<span class="pbadge bi">内置</span>' : ''}
        ${pl.id === activeId ? '<span class="pbadge">当前</span>' : ''}
      </h4>
      <div class="psum">${planSummary(pl)}</div>
      <div class="pact">
        <button class="sm" data-pa="apply" data-id="${pl.id}">应用</button>
        <button class="sm ghost" data-pa="edit" data-id="${pl.id}">编辑</button>
        <button class="sm ghost" data-pa="dup" data-id="${pl.id}">复制</button>
        ${pl.isDefault ? '' : `<button class="sm ghost" data-pa="def" data-id="${pl.id}">设为默认</button>`}
        ${(pl.builtin || pl.isDefault) ? '' : `<button class="sm ghost" data-pa="del" data-id="${pl.id}">删除</button>`}
      </div>
    </div>`).join('') || '<div class="dim" style="font-size:12.5px">暂无方案</div>';
}
function fillPlanSelect() {
  const sel = $('#brPlanSel'); if (!sel) return;
  const cur = (P.bp && P.bp.planId) || 0;
  sel.innerHTML = (P.plans || []).map(pl =>
    `<option value="${pl.id}"${pl.id === cur ? ' selected' : ''}>${esc(pl.name)}${pl.isDefault ? '（默认）' : ''}${pl.site ? ' · ' + esc(pl.site) : ''}</option>`).join('');
  const hint = $('#brPlanHint');
  if (hint) {
    const curPl = planById(cur);
    hint.textContent = curPl
      ? `当前方案：${curPl.name}${curPl.isDefault ? '（默认）' : ''} · 打开已绑定专属方案的网站后点开始会自动套用该网站方案`
      : '打开已绑定专属方案的网站后点开始，会自动套用该网站的方案';
  }
}
function renderAssign() {
  const tb = $('#assignBody'); if (!tb) return;
  const kw = (($('#assignFilter') && $('#assignFilter').value) || '').trim().toLowerCase();
  const bms = (P.bookmarks || []).filter(b => !b.isFolder && b.url);
  const list = kw ? bms.filter(b => (b.name || '').toLowerCase().includes(kw) || (b.url || '').toLowerCase().includes(kw)) : bms;
  const opts = id => (P.plans || []).map(pl =>
    `<option value="${pl.id}"${pl.id === id ? ' selected' : ''}>${esc(pl.name)}${pl.isDefault ? '（默认）' : ''}</option>`).join('');
  tb.innerHTML = list.map(b => `
    <tr>
      <td>${esc(b.name || '未命名')}</td>
      <td class="assign-def">${esc(hostOf(b.url))}</td>
      <td><select data-bm="${b.id}"><option value="0"${!b.planId ? ' selected' : ''}>跟随默认方案</option>${opts(b.planId)}</select></td>
    </tr>`).join('') || '<tr><td colspan="3" class="dim">没有匹配的收藏网站</td></tr>';
  if ($('#assignCount')) $('#assignCount').textContent = `${list.length} / ${bms.length} 个网站`;
}
function peVal(k) {
  const el = document.querySelector('#planEditor [data-k="' + k + '"]');
  if (!el) return 0;
  return el.type === 'checkbox' ? (el.checked ? 1 : 0) : (+el.value || 0);
}
function peSync() {
  if (!$('#planEditor')) return;
  $('#peScrollOut').textContent = `${peVal('scrollMin')} – ${peVal('scrollMax')} %`;
  $('#peReadOut').textContent = `${peVal('readSec')} 秒`;
  $('#peDwellOut').textContent = `0 – ${peVal('dwellMax')} 秒`;
  $('#peClickOut').textContent = `${peVal('clickPct')} %`;
  $('#peBackOut').textContent = `${peVal('backPct')} %`;
  $('#peTopOut').textContent = `${peVal('topPct')} %`;
  $('#peMsOut').textContent = `${peVal('mouseSpeed')} / 10`;
  $('#peKeyOut').textContent = `${peVal('keyPct')} %`;
  $('#peExtractOut').textContent = `${peVal('extractSec')} 秒`;
  $('#peScrollPct').textContent = Math.max(10, 100 - peVal('backPct') - (peVal('clickLinks') ? peVal('clickPct') : 0) - peVal('topPct')) + ' %';
}
function openPlanEditor(id, fromId) {
  const box = $('#planEditor'); if (!box) return;
  const pl = id ? planById(id) : (fromId ? planById(fromId) : null);
  peCur = id || 0;
  box.style.display = '';
  $('#peTitle').textContent = id ? ('编辑方案 · ' + (pl ? pl.name : '')) : (fromId ? '复制为新方案' : '新建方案');
  const d = pl || {
    name: '', site: '', speed: 1, maxMin: 5, readSec: 4, dwellMax: 3, scrollMin: 45, scrollMax: 95,
    scrollSmooth: 1, backMin: 4, backMax: 16, backPct: 19, clickPct: 18, topPct: 8, deepMin: 9,
    deepMax: 16, mouseSpeed: 6, keyPct: 0, extractSec: 4, mouseMove: 1, clickLinks: 1, store: 1, anthropo: 1
  };
  $('#peName').value = id && pl ? pl.name : (fromId && pl ? pl.name + ' 副本' : '新方案');
  $('#peSite').value = (pl && pl.site) || '';
  box.querySelectorAll('[data-k]').forEach(el => {
    const k = el.dataset.k, v = d[k];
    if (el.type === 'checkbox') el.checked = !(v === 0 || v === false);
    else if (v != null && v !== '') el.value = v;
  });
  peSync();
  box.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}
function savePlanForm() {
  const name = ($('#peName').value || '').trim();
  if (!name) { showToast('请填写方案名', 1); return; }
  const params = { id: peCur, name, site: ($('#peSite').value || '').trim() };
  document.querySelectorAll('#planEditor [data-k]').forEach(el => {
    params[el.dataset.k] = el.type === 'checkbox' ? (el.checked ? '1' : '0') : String(el.value);
  });
  if (+params.scrollMax < +params.scrollMin) params.scrollMax = params.scrollMin;
  if (+params.backMax < +params.backMin) params.backMax = params.backMin;
  if (+params.deepMax < +params.deepMin) params.deepMax = params.deepMin;
  call('plan_save', params);
  $('#planEditor').style.display = 'none';
  showToast('方案已保存');
}
(function bindPlanUI() {
  const box = $('#planList');
  if (box) box.addEventListener('click', ev => {
    const b = ev.target.closest('button[data-pa]'); if (!b) return;
    const id = +b.dataset.id, act = b.dataset.pa;
    if (act === 'apply') call('plan_apply', { id });
    else if (act === 'edit') openPlanEditor(id);
    else if (act === 'dup') openPlanEditor(0, id);
    else if (act === 'def') call('plan_default', { id });
    else if (act === 'del') { if (confirm('删除该方案？已绑定它的网站会回到默认方案')) call('plan_del', { id }); }
  });
  if ($('#btnPlanNew')) $('#btnPlanNew').onclick = () => {
    const list = P.plans || [];
    const src = (list.find(x => x.isDefault) || list[0] || {}).id || 0;
    openPlanEditor(0, src);
  };
  if ($('#peSave')) $('#peSave').onclick = savePlanForm;
  if ($('#peCancel')) $('#peCancel').onclick = () => { $('#planEditor').style.display = 'none'; };
  document.querySelectorAll('#planEditor [data-k]').forEach(el => {
    el.addEventListener('input', peSync);
    el.addEventListener('change', peSync);
  });
  const ab = $('#assignBody');
  if (ab) ab.addEventListener('change', ev => {
    const s = ev.target.closest('select[data-bm]'); if (!s) return;
    call('plan_assign', { bmId: +s.dataset.bm, planId: +s.value });
    showToast('已保存该网站的浏览方案');
  });
  if ($('#assignFilter')) $('#assignFilter').oninput = () => renderAssign();
})();

fillPlatSelect($('#accPlatform')); fillPlatSelect($('#taskPlatform')); fillPlatSelect($('#alPlatform'));''', '方案 JS 追加')

print('阶段5b 面板 JS 完成')
