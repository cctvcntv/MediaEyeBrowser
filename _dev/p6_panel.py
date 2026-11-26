# -*- coding: utf-8 -*-
# p6: panel.html — B: keyword rule chips (platform/sev/enabled), sensitive add form selects, push settings card
p = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
h = open(p, encoding='utf-8').read()
def rep(old, new, tag):
    global h
    assert h.count(old) == 1, 'anchor x%s not unique/missing: %s' % (h.count(old), tag)
    h = h.replace(old, new)
    print('ok:', tag)

# --- sensitive form: platform + level selects ---
rep('''      <form id="kwSForm" style="display:flex;gap:8px;flex-wrap:wrap">
        <input id="kwSInput" placeholder="输入敏感词（如：事故、暴雷、违规）" style="min-width:280px">
        <button type="submit" class="ghost">＋ 添加</button>
      </form>''',
    '''      <form id="kwSForm" style="display:flex;gap:8px;flex-wrap:wrap">
        <input id="kwSInput" placeholder="输入敏感词（如：事故、暴雷、违规）" style="min-width:220px">
        <select id="kwSPlat" title="生效平台（默认全部平台）" style="min-width:96px"><option value="">全部平台</option></select>
        <select id="kwSSev" title="命中后预警等级"><option value="1">Lv1</option><option value="2">Lv2</option><option value="3" selected>Lv3 默认</option><option value="4">Lv4</option><option value="5">Lv5</option></select>
        <button type="submit" class="ghost">＋ 添加</button>
      </form>
      <div class="dim" style="font-size:11px;margin-top:6px">💡 同词可为不同平台建多条规则（如「事故」抖音 Lv5 / 全平台 Lv3）；停用词不再命中；分平台只对该平台浏览采集生效。</div>''',
    'sensitive form selects')

# --- push settings card before 运行指标 ---
rep('''    <div class="card"><h3><span class="dot"></span>运行指标</h3>''',
    '''    <div class="card"><h3><span class="dot" style="background:#f59e0b"></span>预警推送 <span class="dim" style="font-size:11px">— 新预警入库时经系统托盘气泡 + 提示音提醒（1 秒内多条自动聚合为一条）</span></h3>
      <form id="pushForm" style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:4px">
        <label style="display:flex;align-items:center;gap:6px"><input type="checkbox" id="pushOn" style="accent-color:#f59e0b"> 开启预警推送</label>
        <label style="display:flex;align-items:center;gap:6px">最低推送等级
          <select id="pushMin" style="font-size:12px"><option value="1">Lv1 及以上</option><option value="2">Lv2 及以上</option><option value="3" selected>Lv3 及以上（默认）</option><option value="4">Lv4 及以上</option><option value="5">仅 Lv5</option></select></label>
        <button type="submit" class="ghost sm">保存</button>
        <span class="dim" style="font-size:11px">手动添加默认 3 级；分平台敏感词的命中等级见词条 Lv 标记。</span>
      </form>
    </div>
    <div class="card"><h3><span class="dot"></span>运行指标</h3>''',
    'push card')

# --- KWS declaration + renderKw rewrite ---
rep('''/* ---------- 词库管理（监控设置页） ---------- */
function renderKw() {
  const fl = $('#kwFList'), sl = $('#kwSList');
  if (!fl || !sl) return;
  fl.innerHTML = sl.innerHTML = '';
  if (!KWS.length) { fl.innerHTML = '<span class="dim" style="font-size:11px">暂无过滤词/广告特征</span>'; sl.innerHTML = '<span class="dim" style="font-size:11px">暂无敏感词</span>'; return; }
  const mk = (k, host) => {
    const el = document.createElement('span');
    const base = k.type === 'filter'
      ? 'background:rgba(148,163,184,.16);border:1px solid rgba(148,163,184,.34)'
      : 'background:rgba(248,113,113,.15);border:1px solid rgba(248,113,113,.38)';
    el.style.cssText = base + ';border-radius:12px;padding:3px 10px;font-size:12px';
    el.innerHTML = k.word + '<b style="cursor:pointer;margin-left:7px;opacity:.6" title="删除该词">✕</b>';
    el.querySelector('b').onclick = () => { call('kw_del', {id: k.id}); setTimeout(() => call('kw_list'), 130); };
    $(host).appendChild(el);
  };
  KWS.forEach(k => { if (k.type === 'filter') mk(k, '#kwFList'); else mk(k, '#kwSList'); });
}''',
    '''/* ---------- 词库管理（监控设置页） ---------- */
let KWS = [];  // 词库全量（kw_list 消息填充）
function renderKw() {
  const fl = $('#kwFList'), sl = $('#kwSList');
  if (!fl || !sl) return;
  fl.innerHTML = sl.innerHTML = '';
  if (!KWS.length) { fl.innerHTML = '<span class="dim" style="font-size:11px">暂无过滤词/广告特征</span>'; sl.innerHTML = '<span class="dim" style="font-size:11px">暂无敏感词</span>'; return; }
  const mkF = k => {
    const el = document.createElement('span');
    el.style.cssText = 'background:rgba(148,163,184,.16);border:1px solid rgba(148,163,184,.34);border-radius:12px;padding:3px 10px;font-size:12px;display:inline-flex;align-items:center;gap:7px';
    el.innerHTML = '<span>' + esc(k.word) + '</span><b data-op="dl" style="cursor:pointer;opacity:.6" title="删除该词">✕</b>';
    el.querySelector('[data-op="dl"]').onclick = () => { call('kw_del', {id: k.id}); setTimeout(() => call('kw_list'), 130); };
    $('#kwFList').appendChild(el);
  };
  const mkS = k => {
    const on = k.enabled !== 0 && k.enabled !== false;
    const kp = k.platform || '';
    const m = pfMeta(kp);
    const pm = kp ? (m.n || kp) : '全平台';
    const pmc = kp ? m.c : '#8b96ad';
    const lv = Math.min(Math.max(parseInt(k.sev) || 3, 1), 5);
    const el = document.createElement('span');
    el.style.cssText = 'background:rgba(248,113,113,.15);border:1px solid ' + (on ? 'rgba(248,113,113,.38)' : 'rgba(148,163,184,.28)')
      + ';border-radius:12px;padding:3px 8px;font-size:12px;display:inline-flex;align-items:center;gap:6px;opacity:' + (on ? '1' : '.55');
    el.innerHTML = '<span>' + esc(k.word) + '</span>' +
      '<span style="background:' + pmc + '22;color:' + pmc + ';border-radius:7px;padding:0 6px;font-size:10px">' + esc(pm) + '</span>' +
      '<span style="background:' + sevCol(lv) + ';color:#fff;border-radius:7px;padding:0 6px;font-size:10px">Lv' + lv + '</span>' +
      '<button data-op="tg" class="sm ' + (on ? 'ghost' : '') + '" style="font-size:10px;padding:0 6px">' + (on ? '停用' : '启用') + '</button>' +
      '<b data-op="ed" style="cursor:pointer;opacity:.7" title="修改平台/等级">✎</b>' +
      '<b data-op="dl" style="cursor:pointer;opacity:.7" title="删除该词">✕</b>';
    el.querySelector('[data-op="tg"]').onclick = () => { call('kw_update', {id: k.id, enabled: on ? '0' : '1'}); setTimeout(() => call('kw_list'), 130); };
    el.querySelector('[data-op="ed"]').onclick = () => {
      const pl = prompt('生效平台（留空 = 全部平台；可填 douyin / xiaohongshu / weibo / bilibili / kuaishou / zhihu / toutiao / baidu / tieba / netease 或其它域名）', kp);
      if (pl === null) return;
      const sv = prompt('命中后预警等级（1-5；留空不变）', String(lv));
      if (sv === null) return;
      const p2 = {id: k.id, platform: pl};
      const nv = parseInt(sv);
      if (!isNaN(nv) && nv >= 1 && nv <= 5) p2.sev = nv;
      call('kw_update', p2);
      setTimeout(() => call('kw_list'), 130);
    };
    el.querySelector('[data-op="dl"]').onclick = () => { call('kw_del', {id: k.id}); setTimeout(() => call('kw_list'), 130); };
    $('#kwSList').appendChild(el);
  };
  KWS.forEach(k => { if (k.type === 'filter') mkF(k); else mkS(k); });
}''',
    'renderKw rewrite')

# --- bindKwSForm (platform select fill + submit) ; replace old sensitive bind call ---
rep('''bindKwForm('#kwFForm', '#kwFInput', 'filter');
bindKwForm('#kwSForm', '#kwSInput', 'sensitive');''',
    '''bindKwForm('#kwFForm', '#kwFInput', 'filter');
function fillKwPlatSel() {
  const sel = $('#kwSPlat');
  if (!sel || sel.childElementCount > 1) return;
  PLATS.forEach(x => { const o = document.createElement('option'); o.value = x.p; o.textContent = x.n; sel.appendChild(o); });
}
function bindKwSForm() {
  const f = $('#kwSForm'); if (!f || f.dataset.b) return;
  f.dataset.b = '1';
  fillKwPlatSel();
  f.onsubmit = e => {
    e.preventDefault();
    const v = $('#kwSInput').value.trim();
    if (!v) return;
    call('kw_add', {word: v, type: 'sensitive', platform: $('#kwSPlat').value, sev: parseInt($('#kwSSev').value) || 3});
    $('#kwSInput').value = '';
    setTimeout(() => call('kw_list'), 160);
  };
}''',
    'bindKwSForm')

# --- push form bind + refreshAll sync ---
rep('''function renderDefTab() {''',
    '''function bindPushForm() {
  const f = $('#pushForm'); if (!f || f.dataset.b) return;
  f.dataset.b = '1';
  f.onsubmit = e => {
    e.preventDefault();
    call('notify_set', {on: $('#pushOn').checked ? '1' : '0', min: parseInt($('#pushMin').value) || 3});
  };
}
function renderDefTab() {''',
    'bindPushForm def')

rep('''  renderGateBar();
  fillPlatSelect($('#accPlatform')); fillPlatSelect($('#taskPlatform')); fillPlatSelect($('#alPlatform'));
  renderDefTab();''',
    '''  renderGateBar();
  if (P.notifyOn !== undefined && $('#pushOn')) { $('#pushOn').checked = !!P.notifyOn; $('#pushMin').value = String(P.notifyMin || 3); }
  fillPlatSelect($('#accPlatform')); fillPlatSelect($('#taskPlatform')); fillPlatSelect($('#alPlatform'));
  renderDefTab();''',
    'refreshAll push sync')

rep('''renderPf();
call('init', {});''',
    '''renderPf();
bindPushForm();
bindKwSForm();
call('init', {});''',
    'bottom binds')

open(p, 'w', encoding='utf-8', newline='').write(h)
print('panel.html B ALL OK')
