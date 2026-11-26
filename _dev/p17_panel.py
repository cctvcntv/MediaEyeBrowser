# -*- coding: utf-8 -*-
# p17: 账号中心 — 伪装警示条/未登录提示 + 实时状态徽章 + 刷新按钮 + 进页自动刷新
p = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
h = open(p, encoding='utf-8').read()
def rep(old, new, tag):
    global h
    assert h.count(old) == 1, 'anchor x%d: %s' % (h.count(old), tag)
    h = h.replace(old, new)
    print('ok:', tag)

# 1) 账号列表卡：h3 右侧刷新按钮 + 卡顶警示条
rep('''    <div class="card"><h3><span class="dot"></span>账号列表</h3>
      <table><thead><tr><th>平台</th><th>手机号</th><th>昵称</th><th>状态</th><th>操作</th></tr></thead>''',
    '''    <div class="card"><h3><span class="dot"></span>账号列表 <button type="button" class="ghost sm" id="btnAccRefresh" style="margin-left:auto">🔄 刷新状态</button></h3>
      <div id="accTip" style="display:none;margin:0 0 10px;padding:8px 11px;border-radius:8px;font-size:12px"></div>
      <table><thead><tr><th>平台</th><th>手机号</th><th>昵称</th><th>状态</th><th>操作</th></tr></thead>''',
    '1 account card')

# 2) renderAccounts：状态徽章（已登录/未登录）+ 警示条逻辑
old_ra = '''function renderAccounts() {
  const rows = P.accounts || [];
  $('#accBody').innerHTML = '';
  $('#accEmpty').style.display = rows.length ? 'none' : '';
  rows.forEach(a => {
    const tr = document.createElement('tr');
    const m = pfMeta(a.platform);
    tr.innerHTML = `<td><span class="pill" style="background:${m.c}22;color:${m.c}">${m.n}</span></td><td>${a.phone||'—'}</td><td>${a.nickname||'—'}</td>
      <td><span class="badge bd-${a.status==='正常'?'ok':a.status==='限流'?'warn':'err'}">${a.status||'未知'}</span></td>
      <td><button class="sm ghost" onclick="call('del_account',{id:${a.id}})">删除</button></td>`;
    $('#accBody').appendChild(tr);
  });
}'''
new_ra = '''function accBadge(s) {
  if (s === '已登录' || s === '正常') return 'ok';
  if (s === '限流') return 'warn';
  if (s === '未登录') return 'err';
  return 'dim';
}
function renderAccounts() {
  const rows = P.accounts || [];
  $('#accBody').innerHTML = '';
  $('#accEmpty').style.display = rows.length ? 'none' : '';
  rows.forEach(a => {
    const tr = document.createElement('tr');
    const m = pfMeta(a.platform);
    const bd = a.status === '未登录'
      ? '<span class="badge bd-err" title="未检测到登录态：打开平台登录后自动更新">未登录</span>'
      : `<span class="badge bd-${accBadge(a.status)}">${a.status||'未知'}</span>`;
    tr.innerHTML = `<td><span class="pill" style="background:${m.c}22;color:${m.c}">${m.n}</span></td><td>${a.phone||'—'}</td><td>${a.nickname||'—'}</td>
      <td>${bd}</td>
      <td><button class="sm ghost" onclick="call('del_account',{id:${a.id}})">删除</button></td>`;
    $('#accBody').appendChild(tr);
  });
  const tip = $('#accTip');
  if (!tip) return;
  const sp = parseInt(P.spoof) || 0;
  if (sp > 0) {
    tip.style.display = 'block';
    tip.style.background = 'rgba(251,191,36,.12)';
    tip.style.border = '1px solid rgba(251,191,36,.4)';
    tip.style.color = 'var(--warn)';
    tip.innerHTML = '⚠ 浏览器伪装已开启：当前以「' + (SPOOF_NAMES[sp] || sp) + '」身份访问，登录态按身份隔离 —— 如平台提示未登录，请在该伪装身份下重新登录一次（登录后状态自动更新为「已登录」）';
  } else if (rows.some(a => a.status === '未登录')) {
    tip.style.display = 'block';
    tip.style.background = 'rgba(248,113,113,.08)';
    tip.style.border = '1px solid var(--line)';
    tip.style.color = 'var(--dim)';
    tip.innerHTML = '部分平台未检测到登录态（标记为「未登录」）：打开平台页面登录后会自动检测更新，也可点右上「🔄 刷新状态」手动刷新';
  } else {
    tip.style.display = 'none';
  }
}'''
rep(old_ra, new_ra, '2 renderAccounts')

# 3) 进入账号中心自动刷新一次登录态
rep('''  if (name === 'analysis') { drawAnalysis(); call('judge_log_list'); }
  if (name === 'monitor') call('kw_list');''',
    '''  if (name === 'analysis') { drawAnalysis(); call('judge_log_list'); }
  if (name === 'monitor') call('kw_list');
  if (name === 'accounts') call('acc_state');  // 进入账号中心：实时刷新各平台登录状态''',
    '3 switchPage')

# 4) 刷新按钮绑定（随 btnChromeSync 区）
rep('''$('#btnChromeSync').onclick''',
    '''const accRef = $('#btnAccRefresh');
if (accRef && !accRef.dataset.b) {
  accRef.dataset.b = '1';
  accRef.onclick = () => {
    const o = accRef.textContent;
    accRef.disabled = true; accRef.textContent = '检测中…';
    call('acc_state');
    setTimeout(() => { accRef.disabled = false; accRef.textContent = o; }, 1200);
  };
}
$('#btnChromeSync').onclick''',
    '4 refresh bind')

open(p, 'w', encoding='utf-8', newline='').write(h)
print('p17 ALL OK')
