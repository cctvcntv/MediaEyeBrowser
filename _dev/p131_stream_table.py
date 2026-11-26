# -*- coding: utf-8 -*-
"""p131: 「实时信息」栏目采集列表改成和「预警信息」管理列表同一套表格样式
- 结构一致：.scroll-y 容器 + <table><thead> 同列宽（30 复选 / 52 平台 / 标题 / 56 情感 / 120 作者 / 110 时间 / 100 操作）
- 单元格写法一致：pill 平台徽标、sent-XXX 情感、省略号截断、sm ghost / sm danger 按钮
- 高度自适应一致：按表头 + 行数展开（同 alScroll 的算法）
- 空态一致：表外 .empty 提示
- 顺带把勾选列做成可用（全选 + 删除选中），不做死控件
"""
import io
import sys

P = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
s = io.open(P, 'r', encoding='utf-8', newline='').read()


def rep(old, new, tag):
    global s
    if s.count(old) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new)
    io.open(P, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# ---------- 1) 结构：div.stream → 与预警一致的 table ----------
rep("""      <div class="stream" id="stList" style="max-height:none"><div class="empty">正在载入实时信息…</div></div>""",
    """      <div class="scroll-y" id="stScroll" style="max-height:340px">
      <table><thead><tr><th style="width:30px"><input type="checkbox" id="stChkAll" title="全选本页"></th><th style="width:52px">平台</th><th>标题</th><th style="width:56px">情感</th><th style="width:120px">作者</th><th style="width:110px">时间</th><th style="width:100px">操作</th></tr></thead>
      <tbody id="stBody"></tbody></table>
      </div>
      <div class="empty" id="stEmpty">正在载入实时信息…</div>""", 'stList → 表格结构')

# ---------- 2) 工具栏：补「删除选中」（对齐预警页的批量操作位置） ----------
rep("""        <button type="button" class="ghost danger" onclick="clearStreamAll()">🗑 一键清空</button>""",
    """        <button type="button" class="ghost sm" id="btnStDelSel" style="display:none" onclick="delSelectedPosts()">🗑 删除选中（0）</button>
        <button type="button" class="ghost danger" onclick="clearStreamAll()">🗑 一键清空</button>""", '删除选中按钮')

# ---------- 3) 渲染：改为表格行（与 renderAlertManage 同款写法） ----------
old_fn_start = "function renderStreamPage() {\n  const box = $('#stList');"
i = s.find(old_fn_start)
if i < 0:
    print('[FAIL] renderStreamPage 未找到'); sys.exit(1)
j = s.find('\nfunction postDel(id)', i)
if j < 0:
    print('[FAIL] renderStreamPage 结尾未找到'); sys.exit(1)

NEW_FN = r"""let stSel = new Set();   // 实时信息页勾选集合（批量删除用）
function stBatchBtn() {
  const b = $('#btnStDelSel');
  if (!b) return;
  if (stSel.size) { b.style.display = ''; b.textContent = `🗑 删除选中（${stSel.size}）`; }
  else b.style.display = 'none';
}
function delSelectedPosts() {
  if (!stSel.size) return;
  if (!confirm(`确认删除选中的 ${stSel.size} 条实时信息？`)) return;
  [...stSel].forEach(id => call('post_del', { id: id }));
  stSel.clear();
  stBatchBtn();
  reqStream(stPage);
}
function renderStreamPage() {
  const body = $('#stBody');
  if (!body) return;
  const pages = Math.max(1, Math.ceil(stTotal / stSize));
  if (stPage > pages) stPage = pages;
  $('#stCount').textContent = `共 ${stTotal} 条` + (stKw ? `（检索：${stKw}）` : '');
  $('#stPgInfo').textContent = `第 ${stPage} / ${pages} 页`;
  const pg = $('#stPager');
  if (pg) pg.style.display = stTotal > stSize ? 'flex' : 'none';
  ['#stPgFirst', '#stPgPrev'].forEach(s2 => { const e = $(s2); if (e) e.disabled = stPage <= 1; });
  ['#stPgNext', '#stPgLast'].forEach(s2 => { const e = $(s2); if (e) e.disabled = stPage >= pages; });

  // 勾选集合与实际数据对齐（翻页/删除后清理失效 id）
  const idsNow = new Set((stItems || []).map(x => x.id));
  for (const x of [...stSel]) if (!idsNow.has(x)) stSel.delete(x);

  body.innerHTML = '';
  const em = $('#stEmpty');
  if (em) {
    em.style.display = stItems.length ? 'none' : '';
    em.textContent = stItems.length ? '' : (stKw ? '没有匹配的实时信息' : '暂无实时信息（浏览网页或执行采集任务后自动采集）');
  }
  stItems.forEach(x => {
    const m = pfMeta(x.platform);
    const tr = document.createElement('tr');
    if (x.url) { tr.className = 'strow'; tr.dataset.postid = x.id; tr.style.cursor = 'pointer'; }
    const ttl = esc(x.title || '(无标题)');
    const titleCell = x.url
      ? `<a class="alink" data-postid="${x.id}" href="${esc(x.url)}" title="${esc(x.url)}" style="color:inherit;text-decoration:none"><b title="${ttl}">${ttl}</b></a>`
      : `<b title="${ttl}">${ttl}</b>`;
    const chk = stSel.has(x.id) ? ' checked' : '';
    tr.innerHTML = `<td><input type="checkbox" data-st="${x.id}"${chk} title="勾选后可批量删除"></td>
      <td><span class="pill" style="background:${m.c}22;color:${m.c}">${m.n}</span></td>
      <td style="max-width:320px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(x.url || x.title || '')}">${titleCell}</td>
      <td class="sent-${x.sentiment}">${x.sentiment || '中性'}</td>
      <td style="max-width:110px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(x.author || '匿名')}</td>
      <td>${esc(x.time || '')}</td>
      <td style="white-space:nowrap"><button class="sm ghost" onclick="showFull('post',${x.id})">全文</button>
          <button class="sm ghost" onclick="postToAlert(${x.id})"${x.inAlerts ? ' disabled' : ''}>${x.inAlerts ? '已在预警' : 'AI研判'}</button>
          <button class="sm danger" onclick="postDel(${x.id})">删除</button></td>`;
    const cb = tr.querySelector('input[data-st]');
    if (cb) {
      cb.onclick = e => e.stopPropagation();
      cb.onchange = () => {
        if (cb.checked) stSel.add(x.id); else stSel.delete(x.id);
        const ha = $('#stChkAll');
        if (ha) ha.checked = stItems.length > 0 && stItems.every(y => stSel.has(y.id));
        stBatchBtn();
      };
    }
    body.appendChild(tr);
  });
  const ha = $('#stChkAll');
  if (ha) ha.checked = stItems.length > 0 && stItems.every(y => stSel.has(y.id));
  stBatchBtn();

  // 容器高度自适应（与预警管理列表同一算法：表头 + 行数×行高）
  const sc = $('#stScroll');
  if (sc) {
    const head = sc.querySelector('thead');
    const first = sc.querySelector('tbody tr');
    const headH = head ? head.offsetHeight : 32;
    const rowH = first ? first.offsetHeight : 32;
    const rowsOn = stItems.length || (stTotal ? Math.min(stTotal, stSize) : 0);
    sc.style.maxHeight = 'none';
    sc.style.height = (headH + rowsOn * rowH + 4) + 'px';
    sc.style.overflowY = 'hidden';
  }
}
"""
s = s[:i] + NEW_FN + s[j:]
io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('[ok] renderStreamPage → 表格渲染')

# ---------- 4) 绑定：全选 / 行点击开原文 ----------
rep("""  add('#stSearch', 'keydown', e => { if (e.key === 'Enter') { stKw = ($('#stSearch').value || '').trim(); reqStream(1); } });""",
    """  add('#stSearch', 'keydown', e => { if (e.key === 'Enter') { stKw = ($('#stSearch').value || '').trim(); reqStream(1); } });
  // 全选本页（与预警管理列表一致）
  add('#stChkAll', 'change', e => {
    stSel.clear();
    if (e.target.checked) (stItems || []).forEach(x => stSel.add(x.id));
    document.querySelectorAll('#stBody input[data-st]').forEach(cb => { cb.checked = e.target.checked; });
    stBatchBtn();
  });
  // 行点击 → 打开原文（标题链接自身已处理，这里兜住整行点击）
  add('#stBody', 'click', e => {
    if (e.target.closest('button') || e.target.closest('input') || e.target.closest('a')) return;
    const tr = e.target.closest('tr[data-postid]');
    if (!tr) return;
    const x = (stItems || []).find(y => String(y.id) === tr.dataset.postid);
    if (x && x.url) openPostUrl(x.url);
  });""", '绑定全选 + 行点击')

print('done')
