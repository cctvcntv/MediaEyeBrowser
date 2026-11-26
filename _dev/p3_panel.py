# -*- coding: utf-8 -*-
# p3: panel.html — batch-judge UI, judge-history card, daily summary / report export buttons,
#      fix stale flat-message handlers (browse/toast/ai_gate_state) to read d.data.*
p = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
h = open(p, encoding='utf-8').read()
def rep(old, new, tag):
    global h
    assert h.count(old) == 1, 'anchor not unique or missing: ' + tag
    h = h.replace(old, new)
    print('ok:', tag)

# --- fixes: browse / ai_gate_state / toast handlers now read d.data.* (SendPanel wraps {type,data})
rep('''  if (d.type === 'browse') {
    const el = $('#browseState');
    if (el) {
      el.textContent = d.msg || '';
      if (/停止|完成|待机/.test(d.msg || '')) { el.classList.remove('run'); if (P.bp) P.bp.browsing = false; }
      else { el.classList.add('run'); if (P.bp) P.bp.browsing = true; }
    }
  }''',
    '''  if (d.type === 'browse') {
    const el = $('#browseState');
    const bmsg = (d.data && d.data.msg) || '';
    if (el) {
      el.textContent = bmsg;
      if (/停止|完成|待机/.test(bmsg)) { el.classList.remove('run'); if (P.bp) P.bp.browsing = false; }
      else { el.classList.add('run'); if (P.bp) P.bp.browsing = true; }
    }
  }''',
    'fix browse handler')

rep("  if (d.type === 'ai_gate_state') { P.aiGate = (d.txt || ''); renderGateBar(); }",
    "  if (d.type === 'ai_gate_state') { P.aiGate = (d.data && d.data.txt) || ''; renderGateBar(); }\n"
    "  if (d.type === 'judge_log') { P.judgeLog = (d.data && d.data.items) || []; renderJudgeLog(); }\n"
    "  if (d.type === 'ai_batch') { const bb = d.data || {}; alBatchBusy = bb.busy ? 1 : 0; if (bb.msg) alBatchMsg = bb.msg; renderBatchUI(); }\n"
    "  if (d.type === 'daily_done') {\n"
    "    const o = $('#aiOut');\n"
    "    if (o) {\n"
    "      o.style.display = '';\n"
    "      o.textContent = (d.data && d.data.text) ? ('📅 每日预警摘要（已自动存入研判历史）\\n\\n' + d.data.text)\n"
    "        : ((d.data && d.data.err) ? ('⚠ ' + d.data.err) : '（无返回内容）');\n"
    "      o.style.color = (d.data && d.data.err) ? 'var(--err)' : 'var(--txt)';\n"
    "    }\n"
    "    const bd = $('#btnDailySummary');\n"
    "    if (bd) { bd.disabled = false; bd.textContent = '📅 生成今日摘要'; }\n"
    "    if (d.data && d.data.text) call('judge_log_list');\n"
    "  }",
    'gate-state fix + new handlers')

rep("  if (d.type === 'toast') { showToast(d.msg || '', d.err ? 1 : 0); }",
    "  if (d.type === 'toast') { const tt = d.data || {}; showToast(tt.msg || '', tt.err ? 1 : 0); }",
    'fix toast handler')

# --- alerts page: hint + batch toolbar + header checkbox + row checkbox cell ---
rep('<h3><span class="dot"></span>预警信息 · 管理 <span class="dim" style="font-size:11px">右键右侧信息流条目可加入预警；敏感词命中自动收录</span></h3>',
    '<h3><span class="dot"></span>预警信息 · 管理 <span class="dim" style="font-size:11px">右键右侧信息流条目可加入预警；敏感词命中自动收录；勾选多行可 🤖 AI 批量研判</span></h3>',
    'alerts hint')

rep('''        <span class="dim" id="alCount" style="font-size:11.5px"></span>
      </div>''',
    '''        <span class="dim" id="alCount" style="font-size:11.5px"></span>
        <span style="flex:1"></span>
        <span id="bjState" class="dim" style="font-size:11px"></span>
        <button type="button" id="btnBatchJudge" class="ghost sm" style="background:linear-gradient(135deg,rgba(124,58,237,.22),rgba(37,99,235,.22));border-color:rgba(124,58,237,.45)">🤖 AI 批量研判（0）</button>
      </div>''',
    'batch button row')

rep('''      <table><thead><tr><th style="width:52px">平台</th><th>标题</th><th style="width:56px">情感</th><th style="width:120px">备注</th><th style="width:110px">时间</th><th style="width:100px">操作</th></tr></thead>
      <tbody id="alBody"></tbody></table>''',
    '''      <table><thead><tr><th style="width:30px"><input type="checkbox" id="alChkAll" title="全选本页"></th><th style="width:52px">平台</th><th>标题</th><th style="width:56px">情感</th><th style="width:120px">备注</th><th style="width:110px">时间</th><th style="width:100px">操作</th></tr></thead>
      <tbody id="alBody"></tbody></table>''',
    'header checkbox')

# --- renderAlertManage: prune stale selection + checkbox column + sync UI ---
rep('''function renderAlertManage() {
  const all = alFiltered();''',
    '''function renderAlertManage() {
  if (alSel.size) { const ids = new Set((P.alerts || []).map(a => a.id)); for (const x of [...alSel]) if (!ids.has(x)) alSel.delete(x); }
  const all = alFiltered();''',
    'prune sel')

rep('''  slice.forEach(a => {
    const m = pfMeta(a.platform);
    const tr = document.createElement('tr');
    if (a.url) { tr.className = 'alrow'; tr.dataset.alid = a.id; tr.style.cursor = 'pointer'; }''',
    '''  slice.forEach(a => {
    const m = pfMeta(a.platform);
    const tr = document.createElement('tr');
    if (a.url) { tr.className = 'alrow'; tr.dataset.alid = a.id; tr.style.cursor = 'pointer'; }
    const chk = alSel.has(a.id) ? ' checked' : '';''',
    'sel const')

rep('''    tr.innerHTML = `<td><span class="pill" style="background:${m.c}22;color:${m.c}">${m.n}</span></td>
      <td style="max-width:320px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${(a.url || a.title || '')}">${linkPart}</td>''',
    '''    tr.innerHTML = `<td><input type="checkbox" data-bj="${a.id}"${chk} title="勾选后参与 AI 批量研判"></td>
      <td><span class="pill" style="background:${m.c}22;color:${m.c}">${m.n}</span></td>
      <td style="max-width:320px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${(a.url || a.title || '')}">${linkPart}</td>''',
    'row checkbox cell')

rep('''    $('#alBody').appendChild(tr);
  });''',
    '''    const cb = tr.querySelector('input[data-bj]');
    if (cb) {
      cb.onclick = e => { e.stopPropagation(); };
      cb.onchange = () => {
        if (cb.checked) alSel.add(a.id); else alSel.delete(a.id);
        const ha = $('#alChkAll');
        if (ha) ha.checked = slice.length > 0 && slice.every(x => alSel.has(x.id));
        alBatchBtn();
      };
    }
    $('#alBody').appendChild(tr);
  });''',
    'row checkbox bind')

rep('''  $('#alPgLast').disabled = !multi || alPage >= pages;
}''',
    '''  $('#alPgLast').disabled = !multi || alPage >= pages;
  const hchk = $('#alChkAll');
  if (hchk) { hchk.checked = slice.length > 0 && slice.every(x => alSel.has(x.id)); hchk.disabled = !slice.length; }
  alBatchBtn();
}''',
    'header sync')

# --- batch state + top-level bindings (after renderAlertManage) ---
rep('''function alertOpenUrl(id) {''',
    '''let alBatchBusy = 0, alBatchMsg = '';
function renderBatchUI() {
  const b = $('#btnBatchJudge');
  if (!b) return;
  const n = alSel.size;
  b.disabled = !!alBatchBusy || !n;
  b.textContent = '🤖 AI 批量研判（' + n + '）';
  const s = $('#bjState');
  if (s) s.textContent = alBatchBusy ? ('⏳ ' + (alBatchMsg || '批量研判中…')) : (alBatchMsg && !n ? alBatchMsg : '');
  if (!alBatchBusy && alBatchMsg) { setTimeout(() => { if (!alBatchBusy) { alBatchMsg = ''; renderBatchUI(); } }, 6000); }
}
(function bindBatchUI() {
  const hchk = $('#alChkAll');
  if (hchk) hchk.onchange = () => {
    const on = hchk.checked;
    document.querySelectorAll('#alBody input[data-bj]').forEach(cb => {
      cb.checked = on;
      const id = Number(cb.dataset.bj);
      if (on) alSel.add(id); else alSel.delete(id);
    });
    alBatchBtn();
  };
  const bb = $('#btnBatchJudge');
  if (bb) bb.onclick = () => {
    if (alBatchBusy) return;
    const ids = [...alSel];
    if (!ids.length) return;
    alBatchBusy = 1;
    alBatchMsg = '批量研判中（' + ids.length + ' 条）…';
    renderBatchUI();
    call('ai_judge_batch', {ids});
  };
})();
function alertOpenUrl(id) {''',
    'batch state + bind')

# --- analysis page: buttons (daily summary + export) ---
rep('''      <div style="margin-top:10px"><button id="btnAiAnalyze" class="ghost" style="background:linear-gradient(135deg,rgba(124,58,237,.22),rgba(37,99,235,.22));border-color:rgba(124,58,237,.45)">🧠 AI 智能分析</button>
        <button id="btnAiClear" class="ghost sm" style="margin-left:8px">清除结果</button></div>''',
    '''      <div style="margin-top:10px;display:flex;align-items:center;flex-wrap:wrap;gap:8px">
        <button id="btnAiAnalyze" class="ghost" style="background:linear-gradient(135deg,rgba(124,58,237,.22),rgba(37,99,235,.22));border-color:rgba(124,58,237,.45)">🧠 AI 智能分析</button>
        <button id="btnDailySummary" class="ghost" style="background:linear-gradient(135deg,rgba(16,185,129,.2),rgba(37,99,235,.16));border-color:rgba(16,185,129,.42)">📅 生成今日摘要</button>
        <button id="btnAiClear" class="ghost sm">清除结果</button>
        <span style="flex:1"></span>
        <span style="display:inline-flex;gap:6px;align-items:center"><select id="repRange" style="font-size:11.5px;padding:2px 5px"><option value="all">全部预警</option><option value="today">今日预警</option></select>
        <button type="button" id="btnRepExport" class="ghost sm">📄 导出报告</button></span>
      </div>''',
    'analysis buttons')

# --- analysis page: judge history card (before 预警信息清单 card) ---
rep('''    <div class="card"><h3><span class="dot"></span>预警信息清单 <span class="dim" style="font-size:11px">— 按五级严重度从高到低排序（5 最高）</span></h3>''',
    '''    <div class="card"><h3><span class="dot" style="background:linear-gradient(135deg,#0ea5e9,#8b5cf6)"></span>AI 研判历史 <span class="dim" style="font-size:11px">— 单条/批量/门卫研判与每日摘要留痕（保留最近 100 条）</span>
      <span style="float:right"><button class="sm danger" onclick="clearJudgeLogs()">🗑 清空历史</button></span></h3>
      <div id="jlCount" class="dim" style="font-size:11px;margin:4px 0"></div>
      <div class="empty" id="jlEmpty">暂无研判历史</div>
      <div style="max-height:250px;overflow:auto;border:1px solid var(--line);border-radius:10px">
      <table><thead><tr><th style="width:50px">类型</th><th style="width:112px">时间</th><th>内容 / 研判要点</th><th style="width:52px">等级</th><th style="width:52px"></th></tr></thead>
      <tbody id="jlBody"></tbody></table></div>
    </div>
    <div class="card"><h3><span class="dot"></span>预警信息清单 <span class="dim" style="font-size:11px">— 按五级严重度从高到低排序（5 最高）</span></h3>''',
    'judge history card')

# --- renderJudgeLog + clearJudgeLogs (after renderAlertInsight) ---
rep('''/* ---------- 词库管理（监控设置页） ---------- */

/* ---------- 全局 Toast 浮层（任何页面可见的操作反馈） ---------- */''',
    '''/* ---------- AI 研判历史（智能分析页） ---------- */
function renderJudgeLog() {
  const em = $('#jlEmpty'), body = $('#jlBody');
  if (!em || !body) return;
  if (!P.judgeLog) { em.style.display = ''; em.textContent = '进入智能分析页自动加载研判历史…'; return; }
  body.innerHTML = '';
  em.style.display = P.judgeLog.length ? 'none' : '';
  em.textContent = '暂无研判历史';
  $('#jlCount').textContent = '共 ' + P.judgeLog.length + ' 条';
  P.judgeLog.forEach(j => {
    const isSum = !j.alertId;
    const kind = isSum
      ? '<span class="pill" style="background:rgba(16,185,129,.18);color:#34d399">📅 摘要</span>'
      : '<span class="pill" style="background:rgba(139,92,246,.18);color:#a78bfa">⚖ 研判</span>';
    const meta = j.platform ? '<span style="color:var(--dim)">[' + esc(j.platform) + '] </span>' : '';
    const sev = (j.severity >= 1 && j.severity <= 5)
      ? '<span style="color:#fff;background:' + sevCol(j.severity) + ';border-radius:7px;padding:0 6px;font-size:10px">' + j.severity + '级</span>' : '';
    const head = isSum ? '<b>' + esc(j.title || '每日预警摘要') + '</b>' : (esc(j.title || '') +
      (j.sentiment ? ' <span class="sent-' + j.sentiment + '" style="font-size:11px">' + esc(j.sentiment) + '</span>' : ''));
    const tr = document.createElement('tr');
    tr.innerHTML = '<td>' + kind + '</td><td>' + esc(j.time || '') + '</td>' +
      '<td><div style="max-width:560px">' + meta + head +
      '<div style="font-size:11px;opacity:.82;margin-top:1px;max-height:44px;overflow:hidden" title="' + esc(j.note || '') + '">' + esc(j.note || '') + '</div></div></td>' +
      '<td>' + sev + '</td><td><button class="sm danger" data-jl="' + j.id + '" title="删除该条">删</button></td>';
    body.appendChild(tr);
    const db = tr.querySelector('button[data-jl]');
    if (db) db.onclick = () => call('judge_log_del', {id: j.id});
  });
}
function clearJudgeLogs() {
  if (!confirm('确认清空全部 AI 研判历史？')) return;
  call('judge_log_clear');
}
/* ---------- 词库管理（监控设置页） ---------- */

/* ---------- 全局 Toast 浮层（任何页面可见的操作反馈） ---------- */''',
    'renderJudgeLog')

# --- bindLlm: daily summary + export buttons ---
rep('''    const cb = $('#btnAiClear');
    if (cb) cb.onclick = () => { const o = $('#aiOut'); if (o) { o.style.display = 'none'; o.textContent = ''; } };
  }''',
    '''    const cb = $('#btnAiClear');
    if (cb) cb.onclick = () => { const o = $('#aiOut'); if (o) { o.style.display = 'none'; o.textContent = ''; } };
    const db2 = $('#btnDailySummary');
    if (db2 && !db2.dataset.b) {
      db2.dataset.b = '1';
      db2.onclick = () => {
        db2.disabled = true; db2.textContent = '生成中…';
        const o = $('#aiOut'); if (o) { o.style.display = ''; o.textContent = '每日预警摘要生成中，请稍候…（今日预警较多时较慢）'; o.style.color = 'var(--dim)'; }
        call('daily_summary', {});
      };
    }
    const rp = $('#btnRepExport');
    if (rp && !rp.dataset.b) {
      rp.dataset.b = '1';
      rp.onclick = () => {
        const range = ($('#repRange') || {}).value || 'all';
        rp.disabled = true; rp.textContent = '导出中…';
        setTimeout(() => { rp.disabled = false; rp.textContent = '📄 导出报告'; }, 1500);
        call('report_export', {range});
      };
    }
  }''',
    'bind daily/export')

# --- switchPage: fetch history on entering analysis ---
rep('''  if (name === 'analysis') drawAnalysis();''',
    '''  if (name === 'analysis') { drawAnalysis(); call('judge_log_list'); }''',
    'switchPage fetch')

# --- refreshAll: render judge log + batch UI state ---
rep('''  renderAccounts(); renderTasks(); renderStream(); renderAlerts(); renderPf(); renderBookmarks(); renderHistory(); renderAlertManage();
  renderLlmForm(); bindLlm(); renderAlertInsight();''',
    '''  renderAccounts(); renderTasks(); renderStream(); renderAlerts(); renderPf(); renderBookmarks(); renderHistory(); renderAlertManage();
  renderLlmForm(); bindLlm(); renderAlertInsight(); renderJudgeLog();''',
    'refreshAll hook')

open(p, 'w', encoding='utf-8', newline='').write(h)
print('panel.html patched ALL OK')
