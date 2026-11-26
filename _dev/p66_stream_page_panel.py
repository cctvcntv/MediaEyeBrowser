# -*- coding: utf-8 -*-
"""需求实现（面板侧）：工作台新增「实时信息」栏目（位于预警信息下方）
   —— 分页列表 + 单条删除 + AI研判加入预警 + 一键清空；点右栏实时信息标签可直达。"""
p = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
s = open(p, encoding='utf-8', errors='replace').read()


def rep(old, new, tag, cnt=1):
    global s
    n = s.count(old)
    assert n == cnt, '%s: %d' % (tag, n)
    s = s.replace(old, new)
    open(p, 'w', encoding='utf-8', newline='').write(s)
    print('ok:', tag)


# ① 导航项：预警信息下方
rep('''  <div class="nav" data-p="accounts">''',
    '''  <div class="nav" data-p="stream"><span class="ico">📰</span>实时信息</div>
  <div class="nav" data-p="accounts">''', '导航项')

# ② 栏目标题
rep('''  bookmarks:['我的收藏','收藏夹 · 文件夹 · 层级管理'],''',
    '''  stream:['实时信息','采集列表 · 分页检索 · 单条删除 · AI研判加入预警 · 一键清空'],
  bookmarks:['我的收藏','收藏夹 · 文件夹 · 层级管理'],''', '栏目标题')

# ③ 页面主体（插在预警信息页之后）
rep('''  <div class="body" id="p-accounts">''',
    '''  <div class="body" id="p-stream">
    <div class="card"><h3><span class="dot"></span>实时信息 · 采集列表 <span class="dim" style="font-size:12px">浏览网页/自动浏览时自动采集；可单条删除、AI研判加入预警，或一键清空</span></h3>
      <div style="display:flex;gap:8px;align-items:center;margin-bottom:8px;flex-wrap:wrap">
        <input id="stSearch" placeholder="🔍 检索实时信息（标题 / 作者 / 链接 / 平台）" style="min-width:300px">
        <button id="btnStSearch">搜索</button>
        <button type="button" class="ghost sm" id="btnStReset">显示全部</button>
        <span class="dim" id="stCount" style="font-size:13px"></span>
        <span style="flex:1"></span>
        <button type="button" class="ghost" onclick="reqStream(1, true)">🔄 载入最新</button>
        <button type="button" class="ghost danger" onclick="clearStreamAll()">🗑 一键清空</button>
      </div>
      <div id="stPager" style="display:none;align-items:center;gap:6px;justify-content:flex-end;margin-bottom:8px;flex-wrap:wrap">
        <label class="dim" style="font-size:13px">每页
          <select id="stPageSize" style="font-size:13px;padding:1px 3px"><option value="10">10</option><option value="20" selected>20</option><option value="50">50</option><option value="100">100</option></select> 条
        </label>
        <button class="ghost sm" id="stPgFirst">« 首页</button>
        <button class="ghost sm" id="stPgPrev">‹ 上一页</button>
        <span id="stPgInfo" class="dim" style="font-size:13px"></span>
        <button class="ghost sm" id="stPgNext">下一页 ›</button>
        <button class="ghost sm" id="stPgLast">末页 »</button>
      </div>
      <div class="stream" id="stList" style="max-height:none"><div class="empty">正在载入实时信息…</div></div>
    </div>
  </div>

  <div class="body" id="p-accounts">''', '页面主体')

# ④ 消息处理：分页数据 / 操作结果
rep('''  if (d.type === 'posts') { const arr = d.items || d.data || []; if (P.stream) P.stream = arr.concat(P.stream).slice(0, 100); renderStream(); }''',
    '''  if (d.type === 'posts') { const arr = d.items || d.data || []; if (P.stream) P.stream = arr.concat(P.stream).slice(0, 100); renderStream(); }
  if (d.type === 'post_page') { const x = d.data || {}; stItems = x.items || []; stTotal = x.total || 0; stPage = x.page || 1; if (x.size) stSize = x.size; renderStreamPage(); }
  if (d.type === 'post_done') { showToast(typeof d.data === 'string' ? d.data : '操作完成'); reqStream(stPage); }''', '消息处理')

# ⑤ switchPage 钩子
rep('''  if (name === 'accounts') call('acc_state');  // 进入账号中心：实时刷新各平台登录状态''',
    '''  if (name === 'accounts') call('acc_state');  // 进入账号中心：实时刷新各平台登录状态
  if (name === 'stream') { bindStreamPage(); reqStream(1); }   // 实时信息：载入第一页''', 'switchPage 钩子')

# ⑥ 页面逻辑
rep('''/* ---------- 告警 ---------- */''',
    '''/* ---------- 实时信息（工作台栏目：分页 + 单条删除 + AI研判加入预警 + 一键清空） ---------- */
let stPage = 1, stSize = 20, stTotal = 0, stItems = [], stKw = '', stBound = false;
function reqStream(p, toast) {
  if (p) stPage = p;
  call('post_page', { page: stPage, size: stSize, kw: stKw });
  if (toast) showToast('已请求最新实时信息');
}
function renderStreamPage() {
  const box = $('#stList');
  if (!box) return;
  const pages = Math.max(1, Math.ceil(stTotal / stSize));
  if (stPage > pages) stPage = pages;
  $('#stCount').textContent = `共 ${stTotal} 条` + (stKw ? `（检索：${stKw}）` : '');
  $('#stPgInfo').textContent = `第 ${stPage} / ${pages} 页`;
  const pg = $('#stPager');
  if (pg) pg.style.display = stTotal > stSize ? 'flex' : 'none';
  ['#stPgFirst', '#stPgPrev'].forEach(s2 => { const e = $(s2); if (e) e.disabled = stPage <= 1; });
  ['#stPgNext', '#stPgLast'].forEach(s2 => { const e = $(s2); if (e) e.disabled = stPage >= pages; });
  if (!stItems.length) {
    box.innerHTML = `<div class="empty">${stKw ? '没有匹配的实时信息' : '暂无实时信息（浏览网页或开启自动浏览后自动采集）'}</div>`;
    return;
  }
  box.innerHTML = '';
  stItems.forEach(x => {
    const m = pfMeta(x.platform);
    const d = document.createElement('div');
    d.className = 'sitem';
    const ttl = esc(x.title || '(无标题)');
    const link = x.url ? `<a href="#" onclick="openPostUrl('${esc(x.url)}');return false" title="${esc(x.url)}">${ttl}</a>` : ttl;
    d.innerHTML = `<div class="pl" style="background:${m.c}">${m.n[0]}</div>
      <div style="flex:1;min-width:0">
        <div class="t">${link}</div>
        <div class="m">${esc(m.n)} · ${esc(x.author || '匿名')} · ${esc(x.time || '')}</div>
      </div>
      <button class="ghost sm" onclick="postToAlert(${x.id})" ${x.inAlerts ? 'disabled' : ''}>${x.inAlerts ? '已在预警' : '🤖 AI研判加入预警'}</button>
      <button class="ghost sm danger" onclick="postDel(${x.id})">🗑 删除</button>`;
    box.appendChild(d);
  });
}
function postDel(id) {
  if (!confirm('确认删除这条实时信息？')) return;
  call('post_del', { id: id });
}
function postToAlert(id) {
  call('post_to_alert', { id: id });
  showToast('已提交：AI研判通过后加入预警');
}
function clearStreamAll() {
  if (!confirm('确认清空全部实时信息？已入库的采集记录将被删除，且不可撤销。')) return;
  call('post_clear');
}
function openPostUrl(u) { call('open_url', { url: u }); }
function bindStreamPage() {
  if (stBound) return;
  stBound = true;
  const add = (sel, ev, fn) => { const e = $(sel); if (e) e.addEventListener(ev, fn); };
  add('#stPgFirst', 'click', () => reqStream(1));
  add('#stPgPrev', 'click', () => reqStream(Math.max(1, stPage - 1)));
  add('#stPgNext', 'click', () => reqStream(stPage + 1));
  add('#stPgLast', 'click', () => reqStream(Math.max(1, Math.ceil(stTotal / stSize))));
  add('#stPageSize', 'change', e => { stSize = parseInt(e.target.value, 10) || 20; reqStream(1); });
  add('#btnStSearch', 'click', () => { stKw = ($('#stSearch').value || '').trim(); reqStream(1); });
  add('#btnStReset', 'click', () => { stKw = ''; const i = $('#stSearch'); if (i) i.value = ''; reqStream(1); });
  add('#stSearch', 'keydown', e => { if (e.key === 'Enter') { stKw = ($('#stSearch').value || '').trim(); reqStream(1); } });
}

/* ---------- 告警 ---------- */''', '页面逻辑')
print('面板侧实现完成')
