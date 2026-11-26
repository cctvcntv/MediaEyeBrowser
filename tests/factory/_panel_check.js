{ 
const $ = s => document.querySelector(s);
/* ---------- 主题皮肤（暗 6 + 亮 14） ---------- */
const THEMES = [
  {id:'d0', n:'曜石墨', dark:1, sw:['#222632','#3a4152','#aab1c6']},
  {id:'d1', n:'深空蓝', dark:1, sw:['#162640','#2c4a78','#8ea8d0']},
  {id:'d2', n:'暮紫幻', dark:1, sw:['#2c2448','#4a3c78','#b2a4d4']},
  {id:'d3', n:'石墨青', dark:1, sw:['#102021','#192d2e','#8aaab0']},
  {id:'d4', n:'酒红夜', dark:1, sw:['#24141c','#301c26','#b0889c']},
  {id:'d5', n:'咖啡夜', dark:1, sw:['#201b16','#2b241d','#ac9a86']},
  {id:'l0', n:'晴空蓝', dark:0, sw:['#d6dcea','#ffffff','#5f6368']},
  {id:'l1', n:'暖阳米', dark:0, sw:['#e8dcc4','#fffdf6','#8a7c64']},
  {id:'l2', n:'薄荷晨', dark:0, sw:['#cfe6d8','#fcfffd','#5f8472']},
  {id:'l3', n:'樱粉雾', dark:0, sw:['#f4e7ec','#fffdfe','#9e7e8e']},
  {id:'l4', n:'丁香紫', dark:0, sw:['#e9e6f8','#ffffff','#8278b2']},
  {id:'l5', n:'海盐蓝', dark:0, sw:['#e0ecf3','#fdffff','#66829a']},
  {id:'l6', n:'蜜橘', dark:0, sw:['#f7ece1','#fffefc','#a88464']},
  {id:'l7', n:'曜石白', dark:0, sw:['#e7e9ee','#ffffff','#6e717a']},
  {id:'l8', n:'暮山茶', dark:0, sw:['#f1e6e6','#fffdfc','#9e7a7a']},
  {id:'l9', n:'春芽绿', dark:0, sw:['#eef4e3','#fefffb','#71825a']},
  {id:'l10', n:'青瓷', dark:0, sw:['#e2f0ee','#fbffff','#5f857f']},
  {id:'l11', n:'金盏', dark:0, sw:['#faf3e1','#fffef9','#96783e']},
  {id:'l12', n:'红梅', dark:0, sw:['#f8ecef','#fffdfe','#97707e']},
  {id:'l13', n:'靛光', dark:0, sw:['#e7ebf6','#fdfeff','#68729c']},
];
// 按应用侧下发的索引应用主题（不回调 theme_set，避免双向覆盖）
function applyThemeIndex(i) {
  if (typeof i !== 'number' || i < 0 || i >= THEMES.length) return;
  const t = THEMES[i];
  document.documentElement.setAttribute('data-theme', t.id);
  try { localStorage.setItem('me_theme', t.id); } catch (e) {}
  setTheme(i, true);   // 静默应用（不回推 theme_set）
}
function renderThemes() {
  const g = $('#themeGrid');
  if (!g || g.childElementCount) return;
  THEMES.forEach((t, i) => {
    const c = document.createElement('div');
    c.className = 'th-card';
    c.style.cssText = 'cursor:pointer;border-radius:11px;padding:9px;border:1.5px solid var(--line);background:var(--bg1);transition:.15s;text-align:center';
    const sw = t.sw.map(x => `<span style="display:inline-block;width:20px;height:20px;border-radius:6px;background:${x};border:1px solid rgba(128,128,128,.25)"></span>`).join('');
    c.innerHTML = `<div style="display:flex;gap:4px;justify-content:center;margin-bottom:7px">${sw}</div>
      <div style="font-size:13px">${t.dark ? '🌙 ' : '☀️ '}${t.n}</div>`;
    c.onclick = () => setTheme(i);
    g.appendChild(c);
  });
}
function setTheme(i, silent) {
  const t = THEMES[i];
  if (!t) return;
  document.documentElement.setAttribute('data-theme', t.id);
  try { localStorage.setItem('me_theme', t.id); } catch (e) {}
  // silent=true 表示「应用侧下发的同步」，绝不能回声 theme_set：否则
  // theme_set → ApplyTheme → PushState → refresh → applyThemeIndex → theme_set 形成死循环。
  if (!silent) call('theme_set', {id: i});   // 顶部浏览器栏同步换肤
  document.querySelectorAll('#themeGrid .th-card').forEach((c, k) => {
    c.style.borderColor = k === i ? 'var(--acc)' : 'var(--line)';
    c.style.background = k === i ? 'var(--bg2)' : 'var(--bg1)';
    if (k === i) c.style.boxShadow = '0 0 0 1px var(--acc) inset';
    else c.style.boxShadow = 'none';
  });
}
(function initTheme() {
  renderThemes();
  let saved = 'd0';
  try { saved = localStorage.getItem('me_theme') || 'd0'; } catch (e) {}
  const i = THEMES.findIndex(t => t.id === saved);
  const idx = i >= 0 ? i : 0;
  // 只用 localStorage 做首屏防闪；不再 theme_set 回推（否则会把 ini 里的主题改掉，
  // 表现为「主题设置不生效/主题固定」）。权威主题由应用侧 state.theme 下发。
  if (idx > 0) document.documentElement.setAttribute('data-theme', THEMES[idx].id);
  else document.documentElement.setAttribute('data-theme', 'd0');
  setTheme(idx);  // 高亮当前卡
})();
let P = {};
window.onerror = function(msg, src, line) {
  try { $('#pgSub').textContent = 'JS错误: ' + msg + ' @' + line; } catch(e) {}
};
window.addEventListener('error', function(e) {
  try { $('#pgSub').textContent = 'JS错误: ' + (e.message || e.type); } catch(err) {}
});

/* ---------- 与 C++ 通信 ---------- */
function call(cmd, params) {
  if (window.chrome && chrome.webview) chrome.webview.postMessage(JSON.stringify({cmd, params: params || {}}));
}
window.chrome && chrome.webview.addEventListener('message', e => {
  let d;
  // C++ 侧 PostWebMessageAsJson 发送时 e.data 已是解析后的对象；postMessage(字符串) 时是字符串
  if (typeof e.data === 'string') { try { d = JSON.parse(e.data); } catch { return; } }
  else d = e.data;
  if (!d || !d.type) return;
  if (d.type === 'init') { P = d.data; if (d.data && typeof d.data.theme === 'number') applyThemeIndex(d.data.theme); refreshAll(); }
  if (d.type === 'posts') { const arr = d.items || d.data || []; if (P.stream) P.stream = arr.concat(P.stream).slice(0, 100); renderStream(); }
  if (d.type === 'autoscroll') { asState = d.data || {}; renderAutoKb(); }
  if (d.type === 'md_scripts') { mdScripts = d.data || []; renderMdScripts(); }
  if (d.type === 'md_script') { const x = d.data || {}; mdEdit(x.name, x.content); }
  if (d.type === 'md_play') { mdRenderPlay(d.data || {}); }
  if (d.type === 'ping') { call('pong', {}); return; }   // 面板看门狗应答
  if (d.type === 'sync_state') { renderSync(d.data || {}); }
  if (d.type === 'backup_state') { renderBackup(d.data || {}); }
  if (d.type === 'ingest_rates') { renderIngest(d.data || []); }
  if (d.type === 'login_wall') { renderLoginWall(d.data || {}); }
  if (d.type === 'md_result') { showToast(typeof d.data === 'string' ? d.data : '操作完成'); call('md_list'); }
  if (d.type === 'post_page') { const x = d.data || {}; stItems = x.items || []; stTotal = x.total || 0; stPage = x.page || 1; if (x.size) stSize = x.size; renderStreamPage(); }
  if (d.type === 'post_done') { showToast(typeof d.data === 'string' ? d.data : '操作完成'); reqStream(stPage); }
  if (d.type === 'bm_icons') { P.bmIcons = P.bmIcons || {}; (d.data || []).forEach(x => { P.bmIcons[x.id] = x.icon; }); P.bmIconsReq = 1; }
  if (d.type === 'refresh') { const th = (d.data || {}).theme; P = Object.assign(P, d.data || {}); if (typeof th === 'number') applyThemeIndex(th); refreshAll(); }
  if (d.type === 'alert') { P.alerts = [d.item].concat(P.alerts || []).slice(0, 20); renderAlerts(); }
  if (d.type === 'acc_sync') {  // Chrome 登录态同步结果回显（清「正在同步…」态）
    const mm = d.data && d.data.msg ? d.data.msg : '';
    const bb = $('#btnChromeSync');
    if (bb) bb.disabled = false;
    if (window._syncWdt) { clearTimeout(window._syncWdt); window._syncWdt = null; }
    const am = $('#accMsg');
    if (am) { am.textContent = mm; am.style.color = mm.indexOf('完成') >= 0 ? 'var(--ok)' : 'var(--err)'; }
  }
  if (d.type === 'bm_prefill') { bmPrefill(d.data.name || '', d.data.url || ''); }  // Ctrl+D 收藏预填
  if (d.type === 'bm_edit') { bmEditById(d.data.id || 0); }                         // 收藏右键修改直达
  if (d.type === 'kw') { KWS = (d.data && d.data.arr) ? d.data.arr : (d.data || []); renderKw(); }
  if (d.type === 'toast') { const tt = d.data || {}; showToast(tt.msg || '', tt.err ? 1 : 0); }
  if (d.type === 'ai_gate_state') { P.aiGate = (d.data && d.data.txt) || ''; renderGateBar(); }
  if (d.type === 'judge_log') { P.judgeLog = (d.data && d.data.items) || []; renderJudgeLog(); }
  if (d.type === 'ai_batch') { const bb = d.data || {}; alBatchBusy = bb.busy ? 1 : 0; if (bb.msg) alBatchMsg = bb.msg; renderBatchUI(); }
  if (d.type === 'daily_done') {
    const o = $('#aiOut');
    if (o) {
      o.style.display = '';
      o.textContent = (d.data && d.data.text) ? ('📅 每日预警摘要（已自动存入研判历史）\n\n' + d.data.text)
        : ((d.data && d.data.err) ? ('⚠ ' + d.data.err) : '（无返回内容）');
      o.style.color = (d.data && d.data.err) ? 'var(--err)' : 'var(--txt)';
    }
    const bd = $('#btnDailySummary');
    if (bd) { bd.disabled = false; bd.textContent = '📅 生成今日摘要'; }
    if (d.data && d.data.text) call('judge_log_list');
  }
  if (d.type === 'ai_analysis') {
    const o = $('#aiOut');
    if (o) {
      o.style.display = '';
      o.textContent = (d.data && d.data.text) ? d.data.text : ((d.data && d.data.err) ? ('⚠ ' + d.data.err) : '（无返回内容）');
      o.style.color = (d.data && d.data.err) ? 'var(--err)' : 'var(--txt)';
    }
    const b = $('#btnAiAnalyze');
    if (b) { b.disabled = false; b.textContent = '🧠 AI 智能分析'; }
    if (P.alerts) renderAlertInsight();
  }
});
/* ---------- 大模型（AI 过滤 / 研判 / 智能分析） ---------- */
function sevCol(v) { v = parseInt(v) || 3; return ['', '#38bdf8', '#34d399', '#fbbf24', '#fb923c', '#ef4444'][Math.min(Math.max(v, 1), 5)]; }
function aiJudgePending(btn) { btn.textContent = '研判中…'; btn.disabled = true; }
function renderLlmForm() {
  const set = v => { const el = $(v); if (el) el.value = P[v.slice(1)] || ''; };
  set('#llmBase'); set('#llmModel'); set('#llmKey'); set('#llmPrompt'); set('#llmFilterPrompt');
  const af = $('#setAIFilter'); if (af) af.checked = !!P.aiFilter;
  const st = $('#llmState');
  if (st) st.textContent = (P.llmBase && P.llmKey) ? ('已配置 · ' + (P.llmModel || '')) : '未配置（AI 功能不可用）';
}
function bindLlm() {
  const sb = $('#btnSaveLLM');
  if (sb && !sb.dataset.b) {
    sb.dataset.b = '1';
    sb.onclick = () => call('llm_set', {base: $('#llmBase').value.trim(), model: $('#llmModel').value.trim(),
      key: $('#llmKey').value.trim(), prompt: $('#llmPrompt').value, aifilter: $('#setAIFilter').checked ? '1' : '0',
      filter_prompt: $('#llmFilterPrompt').value});
    const tb = $('#btnTestLLM');
    if (tb) tb.onclick = () => { call('llm_test', {}); tb.textContent = '测试中…'; setTimeout(() => { tb.textContent = '测试连接'; }, 4000); };
  }
  const ab = $('#btnAiAnalyze');
  if (ab && !ab.dataset.b) {
    ab.dataset.b = '1';
    ab.onclick = () => { ab.disabled = true; ab.textContent = '分析中…'; const o = $('#aiOut'); if (o) { o.style.display = ''; o.textContent = 'AI 智能分析中，请稍候…（预警较多时较慢）'; o.style.color = 'var(--dim)'; } call('ai_analyze', {}); };
    const cb = $('#btnAiClear');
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
  }
}
// 预警统计简报 + 五级清单（本地精确统计，AI 只做文字研判）
function renderAlertInsight() {
  const als = P.alerts || [];
  const brief = $('#aiBrief'), body = $('#aiListBody'), cnt = $('#aiListCount');
  if (brief) {
    if (!als.length) { brief.textContent = '暂无预警信息。点「AI 智能分析」将对全部预警做专家研判。'; }
    else {
      const plat = {}, sent = {正面: 0, 中性: 0, 负面: 0}, lv = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0};
      als.forEach(a => { const p = a.platform || '未知'; plat[p] = (plat[p] || 0) + 1; const s = a.sentiment || '中性'; sent[s] = (sent[s] || 0) + 1; const v = Math.min(Math.max(parseInt(a.severity) || 3, 1), 5); lv[v]++; });
      const pk = Object.entries(plat).sort((a, b) => b[1] - a[1]);
      brief.innerHTML = `共 <b>${als.length}</b> 条预警 · 覆盖 <b>${pk.length}</b> 个平台` +
        (pk.length ? '（' + pk.slice(0, 5).map(x => `${pfMeta(x[0]).n} ${x[1]}`).join('、') + (pk.length > 5 ? '…' : '') + '）' : '') +
        `　情感：正面 <b style="color:var(--ok)">${sent.正面 || 0}</b> · 中性 <b>${sent.中性 || 0}</b> · 负面 <b style="color:var(--err)">${sent.负面 || 0}</b>` +
        `　五级：` + [5, 4, 3, 2, 1].map(v => `<span style="color:${sevCol(v)}">${v}级 ${lv[v]}</span>`).join(' · ');
    }
  }
  if (body) {
    body.innerHTML = '';
    if (als.length) {
      const sorted = als.slice().sort((a, b) => ((b.severity || 3) - (a.severity || 3)) || (b.id - a.id));
      sorted.slice(0, 150).forEach(a => {
        const m = pfMeta(a.platform);
        const tr = document.createElement('tr');
        tr.innerHTML = `<td><span style="color:#fff;background:${sevCol(a.severity)};border-radius:7px;padding:1px 8px;font-size:12px">${a.severity || 3}级</span></td>
          <td><span class="pill" style="background:${m.c}22;color:${m.c}">${m.n}</span></td>
          <td style="max-width:300px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(a.title || '')}">${a.url ? '<a class="alink" href="' + esc(a.url) + '" target="_blank" style="color:inherit">' + esc(a.title || '') + '</a>' : esc(a.title || '')}</td>
          <td class="sent-${a.sentiment}">${a.sentiment || '中性'}</td>
          <td style="max-width:180px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(a.note || '')}">${esc(a.note || '')}</td>`;
        body.appendChild(tr);
      });
    }
  }
  if (cnt) cnt.textContent = als.length ? '展示前 ' + Math.min(als.length, 150) + ' / ' + als.length + ' 条（按等级降序）' : '';
}
/* ---------- AI 研判历史（智能分析页） ---------- */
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
      ? '<span style="color:#fff;background:' + sevCol(j.severity) + ';border-radius:7px;padding:0 6px;font-size:11px">' + j.severity + '级</span>' : '';
    const head = isSum ? '<b>' + esc(j.title || '每日预警摘要') + '</b>' : (esc(j.title || '') +
      (j.sentiment ? ' <span class="sent-' + j.sentiment + '" style="font-size:12px">' + esc(j.sentiment) + '</span>' : ''));
    const tr = document.createElement('tr');
    tr.innerHTML = '<td>' + kind + '</td><td>' + esc(j.time || '') + '</td>' +
      '<td><div style="max-width:560px">' + meta + head +
      '<div style="font-size:12px;opacity:.82;margin-top:1px;max-height:44px;overflow:hidden" title="' + esc(j.note || '') + '">' + esc(j.note || '') + '</div></div></td>' +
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

/* ---------- 全局 Toast 浮层（任何页面可见的操作反馈） ---------- */
// 预警 AI 研判过程状态条（预警管理页表格上方；文本来自 C++ 门卫队列）
function renderGateBar() {
  const el = $('#aiGateBar');
  if (!el) return;
  const txt = P.aiGate || '';
  if (txt) { el.style.display = ''; el.textContent = '🧠 ' + txt; }
  else el.style.display = 'none';
}
function showToast(t, err) {
  let el = $('#gToast');
  if (!el) { el = document.createElement('div'); el.id = 'gToast'; document.body.appendChild(el); }
  el.textContent = t; el.className = err ? 'show err' : 'show';
  clearTimeout(el._t);
  el._t = setTimeout(() => { el.className = ''; }, 3400);
}
/* ---------- 词库管理（监控设置页） ---------- */
let KWS = [];  // 词库全量（kw_list 消息填充）
function renderKw() {
  const fl = $('#kwFList'), sl = $('#kwSList');
  if (!fl || !sl) return;
  fl.innerHTML = sl.innerHTML = '';
  if (!KWS.length) { fl.innerHTML = '<span class="dim" style="font-size:12px">暂无过滤词/广告特征</span>'; sl.innerHTML = '<span class="dim" style="font-size:12px">暂无敏感词</span>'; return; }
  const mkF = k => {
    const el = document.createElement('span');
    el.style.cssText = 'background:rgba(148,163,184,.16);border:1px solid rgba(148,163,184,.34);border-radius:12px;padding:3px 10px;font-size:13px;display:inline-flex;align-items:center;gap:7px';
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
      + ';border-radius:12px;padding:3px 8px;font-size:13px;display:inline-flex;align-items:center;gap:6px;opacity:' + (on ? '1' : '.55');
    el.innerHTML = '<span>' + esc(k.word) + '</span>' +
      '<span style="background:' + pmc + '22;color:' + pmc + ';border-radius:7px;padding:0 6px;font-size:11px">' + esc(pm) + '</span>' +
      '<span style="background:' + sevCol(lv) + ';color:#fff;border-radius:7px;padding:0 6px;font-size:11px">Lv' + lv + '</span>' +
      '<button data-op="tg" class="sm ' + (on ? 'ghost' : '') + '" style="font-size:11px;padding:0 6px">' + (on ? '停用' : '启用') + '</button>' +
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
}
function bindKwForm(fid, iid, type) {
  const f = $(fid); if (!f) return;
  f.onsubmit = e => {
    e.preventDefault();
    const v = $(iid).value.trim();
    if (!v) return;
    call('kw_add', {word: v, type});
    $(iid).value = '';
    setTimeout(() => call('kw_list'), 160);
  };
}
bindKwForm('#kwFForm', '#kwFInput', 'filter');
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
}

const TITLES = {
  work:['平台首页','监控总览 · 平台直通 · 快捷入口'],
  alerts:['预警信息','预警管理 · 增删改查 · 数据检索'],
  stream:['实时信息','采集流水 · 分页 · AI 研判入库'],
  autokb:['自动键鼠','自动刷屏 · 鼠标大师脚本管理'],
  accounts:['账号中心','平台账号 · 登录状态 · Cookie 同步'],
  tasks:['任务中心','定时采集 · 关键词任务'],
  analysis:['智能分析','数据概览 · 趋势 · 研判历史'],
  monitor:['监控设置','词库治理 · 预警推送 · 运行指标'],
  bookmarks:['我的收藏','收藏夹 · 文件夹 · 层级管理'],
  history:['浏览历史','最近访问 · 一键清除'],
  settings:['系统设置','大模型 · 主题 · 存储管理']};
document.querySelectorAll('.nav').forEach(n => n.onclick = () => {
  switchPage(n.dataset.p);
  call('panel_nav', {page: n.dataset.p});
});

function switchPage(name) {
  document.querySelectorAll('.nav').forEach(x => x.classList.remove('on'));
  document.querySelectorAll('.body').forEach(x => x.classList.remove('on'));
  document.querySelectorAll('.nav').forEach(x => { if (x.dataset.p === name) x.classList.add('on'); });
  $('#p-' + name).classList.add('on');
  const [t, s] = TITLES[name];
  $('#pgTitle').textContent = t; $('#pgSub').textContent = s;
  // 每次打开预警信息栏目都拉取最新记录（右栏敏感命中实时同步）
  if (name === 'alerts') call('refresh');
  if (name === 'analysis') { drawAnalysis(); call('judge_log_list'); }
  if (name === 'monitor') call('kw_list');
  if (name === 'accounts') call('acc_state');  // 进入账号中心：实时刷新各平台登录状态
  if (name === 'stream') { bindStreamPage(); reqStream(1); }   // 实时信息：载入第一页
  if (name === 'autokb') { bindAutoKb(); call('as_get'); call('md_list'); }   // 自动键鼠：拉配置与脚本列表
  if (name === 'work') ovTick(true);
  if (name === 'settings') { bindSync(); call('sync_get'); bindBackup(); call('backup_get'); }                                        // 平台首页：立刻同步采集概览
}
window.switchPage = switchPage;

/* ---------- 平台 ---------- */
const PLATS = [
  {p:'douyin',n:'抖音',c:'#fe2c55'},{p:'xiaohongshu',n:'小红书',c:'#ff2442'},{p:'bilibili',n:'B站',c:'#00a1d6'},
  {p:'weibo',n:'微博',c:'#e6162d'},{p:'kuaishou',n:'快手',c:'#ff7d00'},{p:'zhihu',n:'知乎',c:'#0084ff'},
  {p:'toutiao',n:'头条',c:'#f04142'},{p:'baidu',n:'百度热搜',c:'#2932e1'},{p:'tieba',n:'贴吧',c:'#3f7dff'},
  {p:'netease',n:'网易',c:'#d62000'},{p:'sohu',n:'搜狐',c:'#e03518'},{p:'sina',n:'新浪',c:'#e6162d'},
  {p:'qq',n:'腾讯网',c:'#1157d1'},{p:'csdn',n:'CSDN',c:'#e3342f'},
  {p:'xigua',n:'西瓜视频',c:'#ff6a00'},{p:'tiktok',n:'TikTok',c:'#111827'},{p:'douban',n:'豆瓣',c:'#2e963d'},
  {p:'weixin',n:'微信公众号',c:'#07c160'},{p:'xinhua',n:'新华网',c:'#c8102e'},{p:'people',n:'人民网',c:'#c8102e'},
  {p:'cctv',n:'央视网',c:'#c51b1f'},{p:'chinanews',n:'中国新闻网',c:'#1e6fbf'},{p:'cnr',n:'央广网',c:'#0f6bbd'},
  {p:'gmw',n:'光明网',c:'#d0342c'},{p:'ifeng',n:'凤凰网',c:'#e2452c'},{p:'thepaper',n:'澎湃新闻',c:'#0b6bb5'},
  {p:'jiemian',n:'界面新闻',c:'#2f7ed8'},{p:'caixin',n:'财新网',c:'#0b4f8a'},{p:'huanqiu',n:'环球网',c:'#123f8f'},
  {p:'guancha',n:'观察者网',c:'#b4231d'},{p:'mil81',n:'中国军网',c:'#3a5f2b'},{p:'kr36',n:'36氪',c:'#4285f4'},
  {p:'huxiu',n:'虎嗅',c:'#e5a11f'},{p:'tmtpost',n:'钛媒体',c:'#1f2937'},{p:'eastmoney',n:'东方财富',c:'#d5372f'},
  {p:'xueqiu',n:'雪球',c:'#2b6cb0'},{p:'dongchedi',n:'懂车帝',c:'#111827'},{p:'autohome',n:'汽车之家',c:'#1f6fd0'},
  {p:'hupu',n:'虎扑',c:'#d92b2b'},{p:'jianshu',n:'简书',c:'#ea6f5a'},{p:'juejin',n:'掘金',c:'#1e80ff'},
  {p:'cnblogs',n:'博客园',c:'#2b7bb9'},{p:'github',n:'GitHub',c:'#24292e'},{p:'youtube',n:'YouTube',c:'#ff0000'},
  {p:'x',n:'X（推特）',c:'#111827'},{p:'telegram',n:'Telegram',c:'#229ed9'},{p:'facebook',n:'Facebook',c:'#1877f2'},
  {p:'reddit',n:'Reddit',c:'#ff4500'},{p:'taobao',n:'淘宝',c:'#ff5000'},{p:'jd',n:'京东',c:'#e1251b'},
  {p:'smzdm',n:'什么值得买',c:'#e63a3a'},{p:'douyu',n:'斗鱼',c:'#ff7f0e'},{p:'huya',n:'虎牙',c:'#f90'},
  {p:'boss',n:'BOSS直聘',c:'#00a6a7'},{p:'maimai',n:'脉脉',c:'#0e7afe'},{p:'instagram',n:'Instagram',c:'#e1306c'},{p:'cyol',n:'中青网',c:'#1b6ba8'},{p:'tmall',n:'天猫',c:'#ff0036'},{p:'pdd',n:'拼多多',c:'#e02e24'},{p:'xianyu',n:'闲鱼',c:'#ffb400'},{p:'dewu',n:'得物',c:'#00c2b3'},
  {p:'generic',n:'通用浏览',c:'#7c6cf0'},{p:'custom',n:'自定义',c:'#22c55e'},
];
function pfMeta(p) { return PLATS.find(x => x.p === p) || {n:p || '网页', c:'#7c6cf0'}; }
function fillPlatSelect(sel) {
  // 平台下拉从收藏夹读取（账户中心/任务/检索）
  sel.innerHTML = '';
  const bms = P.bookmarks || [];
  if (!bms.length) { PLATS.forEach(x => { const o = document.createElement('option'); o.value = x.p; o.textContent = x.n; sel.appendChild(o); }); return; }
  bms.forEach(b => { const o = document.createElement('option'); o.value = b.platform || b.name; o.textContent = b.name; sel.appendChild(o); });
}
/* ---------- 收藏夹（Chrome 书签管理器风格） ---------- */
/* ---------- 默认标签页（系统设置） ---------- */
const SPOOF_NAMES = ['还原（真实浏览器）', '谷歌浏览器（Windows Chrome）', 'Yandex 浏览器', 'IE 浏览器（IE11）', '安卓手机（Android Chrome）', '鸿蒙手机（华为浏览器）', '苹果手机（iPhone Safari）'];
function renderSpoof() {
  const sel = $('#spoofSel'), now = $('#spoofNow');
  if (!sel || !now) return;
  const p = parseInt(P.spoof) || 0;
  sel.value = String(p);
  now.textContent = SPOOF_NAMES[p] || SPOOF_NAMES[0];
}
function bindSpoof() {
  const b = $('#btnSpoof');
  if (!b || b.dataset.b) return;
  b.dataset.b = '1';
  b.onclick = () => {
    const p = parseInt($('#spoofSel').value) || 0;
    b.disabled = true; b.textContent = '应用中…';
    call('spoof_set', {p});
    setTimeout(() => { b.disabled = false; b.textContent = '✔ 确定并应用'; }, 900);
  };
}
function bindPushForm() {
  const f = $('#pushForm'); if (!f || f.dataset.b) return;
  f.dataset.b = '1';
  f.onsubmit = e => {
    e.preventDefault();
    call('notify_set', {on: $('#pushOn').checked ? '1' : '0', min: parseInt($('#pushMin').value) || 3});
  };
}
function renderDefTab() {
  const sel = $('#defTabSel');
  if (!sel) return;
  const cur = P.defaultTab || '';
  const all = (P.bookmarks || []).filter(b => !b.isFolder && b.url);
  sel.innerHTML = '<option value="">空白页（about:blank）</option>';
  all.forEach(b => {
    const o = document.createElement('option');
    o.value = b.url; o.textContent = b.name;
    if (b.url === cur) o.selected = true;
    sel.appendChild(o);
  });
  const inp = $('#defTabUrl');
  if (inp && !inp.value) inp.value = cur || '';
  const now = $('#defTabNow');
  if (now) now.textContent = cur ? (cur.length > 66 ? cur.slice(0, 66) + '…' : cur) : '空白页（about:blank）';
}
function bindDefTab() {
  const sel = $('#defTabSel'), inp = $('#defTabUrl');
  if (!sel || !inp || !$('#btnDefTab')) return;
  sel.onchange = () => { inp.value = sel.value || ''; };  // 选中收藏 → 填入网址框（可再手改）
  $('#btnDefTab').onclick = () => {
    let u = (inp.value || '').trim();
    if (!u) u = sel.value || '';
    if (u && u.indexOf('://') < 0 && u.indexOf('.') >= 0) u = 'https://' + u;
    call('set_default_tab', {url: u});
    P.defaultTab = u; renderDefTab();
  };
  $('#btnDefTabClear').onclick = () => { call('set_default_tab', {url: ''}); P.defaultTab = ''; inp.value = ''; renderDefTab(); };
}
function esc(s){return (s==null?'':String(s)).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
let bmCurFolder = 0;  // 0 = 根（收藏夹）
function bmFolderName(id){ if(id===0)return '收藏夹'; const f=(P.bookmarks||[]).find(x=>x.id===id); return f?f.name:'文件夹'; }
function renderBookmarks(){
  const all = P.bookmarks || [];
  const folders = all.filter(b=>b.isFolder);
  const tree = $('#bmTree'); tree.innerHTML = '';
  const root = document.createElement('div');
  root.className = 'bmtree-item' + (bmCurFolder===0?' on':'');
  root.innerHTML = '<span>📁 收藏夹</span>';
  root.onclick = ()=>{ bmCurFolder=0; renderBookmarks(); };
  tree.appendChild(root);
  const mkTree = (pid, depth)=>{
    folders.filter(f=>f.parentId===pid).forEach(f=>{
      const it = document.createElement('div');
      it.className = 'bmtree-item' + (f.id===bmCurFolder?' on':'');
      it.style.paddingLeft = (10+depth*16)+'px';
      it.innerHTML = '<span>📁 '+esc(f.name)+'</span><span class="ops"><b data-op="ren" title="重命名">✏️</b><b data-op="del" title="删除">✕</b></span>';
      it.onclick = e=>{
        const op = e.target.dataset && e.target.dataset.op;
        if(op==='ren'){ bmRenameFolder(f.id); return; }
        if(op==='del'){ bmDelFolder(f.id); return; }
        bmCurFolder=f.id; renderBookmarks();
      };
      tree.appendChild(it);
      mkTree(f.id, depth+1);
    });
  };
  mkTree(0, 1);
  const items = all.filter(b=>b.parentId===bmCurFolder);
  $('#bmCrumb').innerHTML = (bmCurFolder!==0?'<span class="up" onclick="bmGoUp()">‹ 上级</span>':'') + '📁 ' + esc(bmFolderName(bmCurFolder));
  $('#bmCount').textContent = items.length + ' 项（含子文件夹）';
  $('#bmEmpty').style.display = items.length ? 'none' : '';
  const body = $('#bmBody'); body.innerHTML = '';
  items.forEach(b=>{
    const row = document.createElement('div');
    row.className = 'bm-row';
    if (b.isFolder) {
      row.innerHTML = '<span class="fav" style="background:transparent;font-size:15px">📁</span>'+
        '<span class="nm" title="'+esc(b.name)+'">'+esc(b.name)+'</span>'+
        '<span class="ur">文件夹</span>'+
        '<span class="ops">'+
          '<button class="sm" onclick="bmOpenFolder('+b.id+')">打开</button>'+
          '<button class="sm ghost" onclick="bmRenameFolder('+b.id+')">重命名</button>'+
          '<button class="sm danger" onclick="bmDelFolder('+b.id+')">删除</button>'+
        '</span>';
    } else {
      const m = pfMeta(b.platform);
      row.innerHTML = '<span class="fav" style="background:'+m.c+'">'+esc(b.name||'?')[0]+'</span>'+
        '<span class="nm" title="'+esc(b.name)+'">'+esc(b.name)+'</span>'+
        '<span class="ur" title="'+esc(b.url)+'">'+esc(b.url)+'</span>'+
        '<span class="ops">'+
          '<button class="sm" onclick="bmOpenBm('+b.id+')">打开</button>'+
          '<button class="sm ghost" onclick="bmEditDlg('+b.id+')">修改</button>'+
          '<button class="sm danger" onclick="call(\'bm_del\',{id:'+b.id+'})">删除</button>'+
        '</span>';
    }
    body.appendChild(row);
  });
}
function bmGoUp(){ const f=(P.bookmarks||[]).find(x=>x.id===bmCurFolder); bmCurFolder = f?f.parentId:0; renderBookmarks(); }
function bmOpenFolder(id){ bmCurFolder=id; renderBookmarks(); }
function bmOpenBm(id){ const b=(P.bookmarks||[]).find(x=>x.id===id); if(b) call('bm_open',{url:b.url,platform:b.platform||''}); }
function bmEditDlg(id){ const b=(P.bookmarks||[]).find(x=>x.id===id); if(!b)return;
  const name=prompt('名称', b.name); if(name==null)return;
  const url=prompt('网址', b.url); if(url==null)return;
  call('bm_update',{id, name, url, platform:b.platform||''}); }
function bmRenameFolder(id){ const f=(P.bookmarks||[]).find(x=>x.id===id); const n=prompt('重命名文件夹', f?f.name:''); if(n==null||!n.trim())return; call('bm_rename',{id, name:n.trim()}); }
function bmDelFolder(id){ const f=(P.bookmarks||[]).find(x=>x.id===id); if(confirm('删除文件夹「'+(f?f.name:'')+'」及其全部子项？')) call('bm_del',{id}); }
$('#btnBmNewFolder').onclick = ()=>{ const n=prompt('新建文件夹名称'); if(n==null||!n.trim())return; call('bm_add_folder',{name:n.trim(), parentId:bmCurFolder}); };
$('#btnBmAdd').onclick = ()=>{ const url=prompt('网址（https://…）'); if(url==null||!url.trim())return; const name=prompt('名称', url.trim()); if(name==null)return; call('bm_add',{name:name.trim(), url:url.trim(), platform:'', parentId:bmCurFolder}); };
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
})();
// Ctrl+D / 收藏栏右键修改：弹 prompt 直达（表单已移除）
window.bmPrefill = (name, url) => { const n=prompt('名称', name||''); if(n==null)return; call('bm_add',{name:n.trim(), url:url||'', platform:'', parentId:0}); };
window.bmEditById = (id) => bmEditDlg(id);

/* ---------- 浏览历史 ---------- */
function renderHistory(){
  const rows = P.history || [];
  $('#histCount').textContent = '共 ' + rows.length + ' 条记录';
  $('#histEmpty').style.display = rows.length ? 'none' : '';
  const body = $('#histBody'); body.innerHTML = '';
  rows.forEach(h=>{
    const tr = document.createElement('tr');
    const m = pfMeta(h.platform);
    const plat = h.platform ? '<span class="pill" style="background:'+m.c+'22;color:'+m.c+'">'+m.n+'</span>' : '—';
    tr.innerHTML = '<td><div class="hist-t"><span class="tt" title="'+esc(h.title)+'">'+esc(h.title||h.url)+'</span>'+
      '<span class="uu" title="'+esc(h.url)+'">'+esc(h.url)+'</span></div></td>'+
      '<td>'+plat+'</td><td>'+esc(h.time)+'</td>'+
      '<td><button class="sm ghost" onclick="call(\'bm_open\',{url:\''+esc(h.url)+'\',platform:\''+esc(h.platform||'')+'\'})">打开</button>'+
      ' <button class="sm danger" onclick="call(\'history_del\',{id:'+h.id+'})">删除</button></td>';
    body.appendChild(tr);
  });
}
$('#btnHistClear').onclick = ()=>{ if(confirm('确认清空全部浏览历史？')) call('history_clear', {}); };

/* ---------- 账号 ---------- */
function accBadge(s) {
  if (s === '已登录') return 'ok';
  if (s === '登录失效') return 'warn';
  if (s === '限流') return 'warn';
  if (s === '未登录') return 'err';
  return 'dim';   // 旧值「正常」/未知 → 未检测（灰色，避免误导为已登录）
}
function accLabel(s) {
  if (s === '已登录') return '已登录';
  if (s === '登录失效') return '登录失效';
  if (s === '未登录') return '未登录';
  if (s === '限流') return '限流';
  return '未检测';   // 启动 5 秒内自动刷新会写入真实状态
}
function renderAccounts() {
  const rows = P.accounts || [];
  $('#accBody').innerHTML = '';
  $('#accEmpty').style.display = rows.length ? 'none' : '';
  rows.forEach(a => {
    const tr = document.createElement('tr');
    const m = pfMeta(a.platform);
    const bd = a.status === '未登录'
      ? '<span class="badge bd-err" title="未检测到登录 Cookie：点「打开」去平台登录，登录后自动更新">未登录</span>'
      : `<span class="badge bd-${accBadge(a.status)}" title="${a.status === '已登录' ? '检测到平台登录 Cookie' : '启动后自动检测；点右上「🔄 刷新状态」立即检测'}">${accLabel(a.status)}</span>`;
    let expTxt = '<span class="dim">—</span>';
    if (a.cookieExp === '会话级') {
      expTxt = '<span class="dim" title="会话级 Cookie：关闭浏览器后失效">会话级</span>';
    } else if (a.cookieDays != null && a.cookieDays >= 0) {
      const d = a.cookieDays;
      const col = d === 0 ? 'var(--err)' : (d < 7 ? 'var(--warn)' : 'var(--dim)');
      expTxt = `<span title="登录 Cookie 到期日：${a.cookieExp||'未知'}">${a.cookieExp||'—'}`
        + ` <b style="color:${col}">${d === 0 ? '已过期' : '剩 ' + d + ' 天'}</b></span>`;
    }
    tr.innerHTML = `<td><span class="pill" style="background:${m.c}22;color:${m.c}">${m.n}</span></td><td>${a.phone||'—'}</td><td>${a.nickname||'—'}</td>
      <td>${bd}</td><td>${expTxt}</td>
      <td><button class="sm ghost" onclick="call('acc_open',{platform:'${a.platform}'})" title="打开平台首页去登录（登录后状态自动更新）">打开</button>
          <button class="sm ghost" onclick="call('del_account',{id:${a.id}})">删除</button></td>`;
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
    tip.innerHTML = '部分平台未检测到登录态（标记为「未登录」）：点该行「打开」进入平台登录，登录后状态自动更新；也可点右上「🔄 刷新状态」立即重检';
  } else {
    tip.style.display = 'none';
  }
}

/* ---------- 任务 ---------- */
function fmtTs(ts) {
  if (!ts) return '—';
  const d = new Date(ts * 1000);
  const p = n => (n < 10 ? '0' : '') + n;
  return p(d.getMonth() + 1) + '-' + p(d.getDate()) + ' ' + p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds());
}
function renderTasks() {
  const rows = P.tasks || [];
  $('#taskBody').innerHTML = '';
  $('#taskEmpty').style.display = rows.length ? 'none' : '';
  rows.forEach(t => {
    const m = pfMeta(t.platform);
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${t.name}</td><td><span class="pill" style="background:${m.c}22;color:${m.c}">${m.n}</span></td>
      <td>${t.mode==='search'?'搜索':'信息流'}</td><td>${t.keyword||'—'}</td><td>${t.interval}s</td>
      <td><span class="badge bd-${t.enabled?'ok':'dim'}">${t.enabled?'启用':'停用'}</span></td><td>${t.count||0}<br><span class="dim" style="font-size:11px">${t.lastRun?('上次 '+fmtTs(t.lastRun)):'未执行'}</span></td>
      <td><button class="sm ghost" onclick="call('run_task',{id:${t.id}})">执行</button>
          <button class="sm ghost" onclick="call('toggle_task',{id:${t.id}})">${t.enabled?'停用':'启用'}</button>
          <button class="sm danger" onclick="call('del_task',{id:${t.id}})">删</button></td>`;
    $('#taskBody').appendChild(tr);
  });
}

/* ---------- 预警信息管理（列表 + 检索 + 分页） ---------- */
let alFilter = '', alPage = 1, alPageSize = 20;
let alSel = new Set();  // 预警管理页勾选集合（🤖 批量研判用）
function alFiltered() {
  const rows = P.alerts || [];
  if (!alFilter) return rows;
  const k = alFilter.toLowerCase();
  return rows.filter(a => (a.title || '').toLowerCase().includes(k) || (a.note || '').toLowerCase().includes(k) ||
                          (a.url || '').toLowerCase().includes(k) || (a.platform || '').toLowerCase().includes(k));
}
function renderAlertManage() {
  if (window.__fullOpen) return;   // 同上
  if (alSel.size) { const ids = new Set((P.alerts || []).map(a => a.id)); for (const x of [...alSel]) if (!ids.has(x)) alSel.delete(x); }
  const all = alFiltered();
  const pages = Math.max(1, Math.ceil(all.length / alPageSize));
  if (alPage > pages) alPage = pages;
  if (alPage < 1) alPage = 1;
  const slice = all.slice((alPage - 1) * alPageSize, alPage * alPageSize);
  $('#alBody').innerHTML = '';
  const em = $('#alEmpty');
  em.style.display = all.length ? 'none' : '';
  em.textContent = all.length ? '' : (alFilter ? '没有匹配的预警信息' : '暂无预警信息');
  slice.forEach(a => {
    const m = pfMeta(a.platform);
    const tr = document.createElement('tr');
    if (a.url) { tr.className = 'alrow'; tr.dataset.alid = a.id; tr.style.cursor = 'pointer'; }
    const chk = alSel.has(a.id) ? ' checked' : '';
    const linkPart = a.url
      ? `<a class="alink" data-alid="${a.id}" href="${(a.url || '')}" title="${(a.url || '')}" style="color:inherit;text-decoration:none"><b title="${(a.title || '').replace(/"/g, '&quot;')}">${a.title || ''}</b></a>`
      : `<b title="${(a.title || '').replace(/"/g, '&quot;')}">${a.title || ''}</b>`;
    tr.innerHTML = `<td><input type="checkbox" data-bj="${a.id}"${chk} title="勾选后参与 AI 批量研判"></td>
      <td><span class="pill" style="background:${m.c}22;color:${m.c}">${m.n}</span></td>
      <td style="max-width:320px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${(a.url || a.title || '')}">${linkPart}</td>
      <td class="sent-${a.sentiment}">${a.sentiment || '中性'} <span style="font-size:11px;color:#fff;background:${sevCol(a.severity)};border-radius:7px;padding:0 6px">${a.severity}级</span></td>
      <td style="max-width:110px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${a.note || ''}</td>
      <td>${a.time || ''}</td>
      <td style="white-space:nowrap"><button class="sm ghost" onclick="showFull('alert',${a.id})">全文</button>
          <button class="sm ghost" onclick="call('ai_judge',{id:${a.id}});aiJudgePending(this)">AI研判</button>
          <button class="sm ghost" onclick="alertEdit(${a.id})">修改</button>
          <button class="sm danger" onclick="call('alert_del',{id:${a.id}})">删除</button></td>`;
    const cb = tr.querySelector('input[data-bj]');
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
  });
  $('#alCount').textContent = (alFilter ? '检索到 ' : '共 ') + all.length + ' 条' +
    (all.length ? (' · 链接 ' + all.filter(x => x.url).length + '/' + all.length) : '');
  // 容器高度自适应：按实测行高完整展开（表头 + 行数×行高），所选条数全部可见，页面滚动承接
  const sc = $('#alScroll');
  if (sc) {
    const head = sc.querySelector('thead');
    const first = sc.querySelector('tbody tr');
    const headH = head ? head.offsetHeight : 32;
    const rowH = first ? first.offsetHeight : 32;
    const rowsOn = slice.length || (all.length ? Math.min(all.length, alPageSize) : 0);
    sc.style.maxHeight = 'none';
    sc.style.height = (headH + rowsOn * rowH + 4) + 'px';
    sc.style.overflowY = 'hidden';
  }
  const pg = $('#alPager');
  pg.style.display = 'flex';  // 始终显示（含"每页条数"选择器，单页时页码按钮禁用）
  const multi = all.length > alPageSize;
  $('#alPgInfo').textContent = multi ? `第 ${alPage} / ${pages} 页` : `共 ${all.length} 条`;
  $('#alPgFirst').disabled = !multi || alPage <= 1;
  $('#alPgPrev').disabled = !multi || alPage <= 1;
  $('#alPgNext').disabled = !multi || alPage >= pages;
  $('#alPgLast').disabled = !multi || alPage >= pages;
  const hchk = $('#alChkAll');
  if (hchk) { hchk.checked = slice.length > 0 && slice.every(x => alSel.has(x.id)); hchk.disabled = !slice.length; }
  alBatchBtn();
}
let alBatchBusy = 0, alBatchMsg = '';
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
function alBatchBtn() { renderBatchUI(); }  // 兼容旧调用名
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
function alertOpenUrl(id) {
  const a = (P.alerts || []).find(x => x.id === id);
  if (a && a.url && /^https?:\/\//.test(a.url)) call('open_url', {url: a.url});
}
function clearAllAlerts() {
  if (!confirm('确认清空全部预警信息？此操作不可撤销。')) return;
  call('alert_clear');
}
function reloadAlerts(btn) {
  call('refresh');  // 重新从数据库载入预警信息（C++ BuildState 重查 listAlerts）
  if (btn) {
    btn.textContent = '⏳ 载入中…';
    setTimeout(() => { btn.textContent = '🔄 载入最新'; }, 900);
  }
}
function alertEdit(id) {
  const a = (P.alerts || []).find(x => x.id === id);
  if (!a) return;
  const t = prompt('修改标题（留空保留原标题）', a.title || '');
  if (t === null) return;
  const n = prompt('备注（留空保留原备注）', a.note || '');
  if (n === null) return;
  const u = prompt('链接（修改/补充后可点击打开；留空不变）', a.url || '');
  if (u === null) return;
  const params = {id, title: (t || '').trim() || a.title, note: (n || '').trim()};
  if ((u || '').trim() !== (a.url || '')) params.url = (u || '').trim();
  call('alert_update', params);
}
/* ---------- 实时流 ---------- */
function renderStream() {
  const box = $('#streamBox');
  if (!box) return;  // 页面已并入右栏，仅防御
  const items = (P.stream || []).slice(0, 80);
  $('#streamCount').textContent = `会话内 ${items.length} 条`;
  if (!items.length) { $('#streamBox').innerHTML = '<div class="empty">等待采集数据推送…</div>'; return; }
  $('#streamBox').innerHTML = '';
  items.forEach(s => {
    const m = pfMeta(s.platform);
    const d = document.createElement('div');
    d.className = 'sitem';
    d.innerHTML = `<div class="pl" style="background:${m.c}">${m.n[0]}</div>
      <div style="flex:1;min-width:0"><div class="t">${s.title||''}</div>
      <div class="m">${s.author||'匿名'} · ${s.time||''} · <span class="sent-${s.sentiment}">${s.sentiment||'中性'}</span></div></div>`;
    $('#streamBox').prepend(d);
  });
}

/* ---------- 实时信息（工作台栏目：分页 + 单条删除 + AI研判加入预警 + 一键清空） ---------- */
let stPage = 1, stSize = 20, stTotal = 0, stItems = [], stKw = '', stBound = false;
function reqStream(p, toast) {
  if (p) stPage = p;
  call('post_page', { page: stPage, size: stSize, kw: stKw });
  if (toast) showToast('已请求最新实时信息');
}
let stSel = new Set();   // 实时信息页勾选集合（批量删除用）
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
  if (window.__fullOpen) return;   // 弹层打开时不重建底层表格（避免重排导致弹层闪烁）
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
    tr.className = 'strow'; tr.dataset.postid = x.id; tr.style.cursor = 'pointer';
    const ttl = esc(x.title || '(无标题)');
    const linkable = isContentUrl(x.url);
    const titleCell = linkable
      ? `<a class="alink" data-postid="${x.id}" href="${esc(x.url)}" title="${esc(x.url)}" style="color:inherit;text-decoration:none"><b title="${ttl}">${ttl}</b></a>`
      : `<b title="${ttl}（无直达链接：点击按标题搜索）">${ttl}</b>`;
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
  // 全选本页（与预警管理列表一致）
  add('#stChkAll', 'change', e => {
    stSel.clear();
    if (e.target.checked) (stItems || []).forEach(x => stSel.add(x.id));
    document.querySelectorAll('#stBody input[data-st]').forEach(cb => { cb.checked = e.target.checked; });
    stBatchBtn();
  });
  // 行点击统一由文档级委托处理（见文件末尾 document.addEventListener('click', ...)），避免双重开标签
}

/* ---------- 告警 ---------- */
function renderAlerts() {
  const items = P.alerts || [];
  if (!items.length) { $('#alertBox').innerHTML = '<div class="empty">暂无告警 🎉</div>'; return; }
  $('#alertBox').innerHTML = '';
  items.forEach(a => {
    const d = document.createElement('div');
    d.className = 'sitem';
    d.innerHTML = `<div style="flex:1"><div class="t">${a.msg||''}</div><div class="m">${a.time||''}</div></div>`;
    $('#alertBox').appendChild(d);
  });
}

/* ---------- 分析图表 ---------- */
function drawBar(cv, data, color) {
  const ctx = cv.getContext('2d');
  const W = cv.width = cv.clientWidth * 2, H = cv.height = cv.clientHeight * 2;
  ctx.scale(2, 2); ctx.clearRect(0, 0, W, H);
  const cw = cv.clientWidth, ch = cv.clientHeight;
  const max = Math.max(...data.map(d => d.v), 1);
  const bw = (cw - 30) / Math.max(data.length, 1);
  ctx.font = '10px sans-serif'; ctx.textAlign = 'center';
  data.forEach((d, i) => {
    const h = (d.v / max) * (ch - 30);
    ctx.fillStyle = color; ctx.fillRect(16 + i * bw + 4, ch - 20 - h, bw - 12, h);
    ctx.fillStyle = '#8b96ad'; ctx.fillText(d.l, 16 + i * bw + bw / 2, ch - 6);
    ctx.fillStyle = '#e5ecf8'; ctx.fillText(String(d.v), 16 + i * bw + bw / 2, ch - 24 - h);
  });
}
function drawDonut(cv, data) {
  const ctx = cv.getContext('2d');
  const W = cv.width = cv.clientWidth * 2, H = cv.height = cv.clientHeight * 2;
  ctx.scale(2, 2); ctx.clearRect(0, 0, W, H);
  const cw = cv.clientWidth, ch = cv.clientHeight;
  const total = data.reduce((a, b) => a + b.v, 0) || 1;
  const r = Math.min(cw, ch) / 2 - 14, cx = cw / 2, cy = ch / 2;
  let a = -Math.PI / 2;
  data.forEach(d => {
    const ang = (d.v / total) * Math.PI * 2;
    ctx.beginPath(); ctx.moveTo(cx, cy); ctx.arc(cx, cy, r, a, a + ang); ctx.closePath();
    ctx.fillStyle = d.c; ctx.fill();
    a += ang;
  });
  ctx.beginPath(); ctx.arc(cx, cy, r * 0.62, 0, Math.PI * 2); ctx.fillStyle = '#111827'; ctx.fill();
  ctx.fillStyle = '#e5ecf8'; ctx.font = 'bold 13px sans-serif'; ctx.textAlign = 'center';
  ctx.fillText(String(total), cx, cy + 4);
}
function drawAnalysis(force) {
  if (!force && !$('#cvPlat')) return;
  const cv = $('#cvPlat'), cv2 = $('#cvSent');
  // 页面刚切换（display 由 none→block）时布局未就绪 canvas 尺寸为 0 → 延迟一帧重画
  if (cv && cv.clientWidth < 10) { setTimeout(() => drawAnalysis(true), 80); return; }
  // 智能分析页统计 = 预警信息维度（需求 5：对预警做总览/平台分布/情感占比）
  const als = P.alerts || [];
  const neg = als.filter(a => (a.sentiment || '') === '负面').length;
  const pos = als.filter(a => (a.sentiment || '') === '正面').length;
  const neu = als.length - neg - pos;
  $('#anTotal').textContent = als.length;
  $('#anPos').textContent = pos;
  $('#anNeu').textContent = neu;
  $('#anNeg').textContent = neg;
  // 平台分布：预警来源计数（Top 12）
  const pc = {};
  als.forEach(a => { const k = a.platform || '未知'; pc[k] = (pc[k] || 0) + 1; });
  const platTop = Object.entries(pc).sort((a, b) => b[1] - a[1]).slice(0, 12)
    .map(x => ({l: pfMeta(x[0]).n.length > 6 ? pfMeta(x[0]).n.slice(0, 6) : pfMeta(x[0]).n, v: x[1]}));
  drawBar($('#cvPlat'), platTop, '#22d3ee');
  drawDonut($('#cvSent'), [{l:'正面',v:pos,c:'#34d399'},{l:'中性',v:neu,c:'#8b96ad'},{l:'负面',v:neg,c:'#f87171'}]);
}

/* ---------- 登录墙提示（采集不到内容时给出可执行引导，而不是静默失败） ---------- */
function renderLoginWall(d) {
  if (!d.platform) return;
  let bar = document.getElementById('loginWallBar');
  if (!bar) {
    bar = document.createElement('div');
    bar.id = 'loginWallBar';
    bar.style.cssText = 'margin:10px 0;padding:10px 12px;border-radius:10px;font-size:13px;'
      + 'border:1px solid rgba(239,68,68,.45);background:rgba(239,68,68,.10);color:var(--foreground)';
    const host = document.querySelector('#p-work .body.on') || document.querySelector('#p-work');
    if (host) host.insertBefore(bar, host.firstChild);
  }
  bar.innerHTML = '<b>⚠ ' + esc(d.name || d.platform) + ' 需要登录</b> — 检测到登录提示/登录浮层，'
    + '该平台当前采集不到内容。<button type="button" class="ghost sm" style="margin-left:8px" '
    + 'onclick="call(\'login_open\',{platform:\'' + esc(d.platform) + '\'})">打开登录页</button>'
    + '<span class="dim" style="margin-left:8px">登录后回到本页，成功率会自动恢复</span>';
  showToast('⚠ ' + (d.name || d.platform) + ' 需要登录，已提示「打开登录页」');
}

/* P3：窗口最小化/切到后台时暂停动画（配合 CSS body.doc-hidden） */
(function () {
  function sync() { document.body.classList.toggle('doc-hidden', document.hidden); }
  document.addEventListener('visibilitychange', sync);
  sync();
})();

/* ---------- 各平台采集成功率（入库 ÷ 平台给出条数） ---------- */
const ING_PLAT = { douyin:'抖音', kuaishou:'快手', bilibili:'B站', xiaohongshu:'小红书', weibo:'微博',
                   zhihu:'知乎', toutiao:'头条', tieba:'百度贴吧', baidu:'百度', generic:'通用' };
const ING_SRC = { sniff:'接口嗅探', net:'响应层', dom:'页面卡片', store:'入库闸门',
                 login:'登录墙', dupe:'重复跳过' };
function renderIngest(rows) {
  const tb = $('#ingestBody');
  if (!tb) return;
  if (!rows || !rows.length) {
    tb.innerHTML = '<tr><td colspan="6" class="dim">今日暂无数据（浏览/刷一下页面后自动统计）</td></tr>';
    return;
  }
  const agg = {};
  rows.forEach(r => {
    const k = r.platform || 'generic';
    const a = agg[k] = agg[k] || { seen: 0, stored: 0, rejected: 0, dupe: 0, src: [] };
    a.seen += r.seen || 0; a.stored += r.stored || 0; a.rejected += r.rejected || 0; a.dupe += r.dupe || 0;
    a.src.push((ING_SRC[r.source] || r.source) + ' ' + (r.rate || 0).toFixed(0) + '%');
  });
  tb.innerHTML = Object.keys(agg).sort((x, y) => agg[y].seen - agg[x].seen).map(p => {
    const a = agg[p];
    const rate = a.seen ? ((a.seen - a.rejected) * 100 / a.seen) : 0;   // 覆盖率：重复不算失败
    const gap = Math.max(0, a.seen - a.stored - a.dupe - a.rejected);
    const color = rate >= 95 ? 'var(--ok)' : rate >= 80 ? '#eab308' : 'var(--err)';
    return '<tr><td>' + esc(ING_PLAT[p] || p) + '</td><td class="dim" style="font-size:12px">' + esc(a.src.join(' / ')) + '</td>'
      + '<td>' + a.seen + '</td><td>' + a.stored + '</td><td>' + (a.rejected || '') + '</td>'
      + '<td style="color:' + color + ';font-weight:600">' + rate.toFixed(1) + '%'
      + (gap > 0 ? '<span class="dim" style="font-weight:400;font-size:11px"> 缺口' + gap + '</span>' : '') + '</td></tr>';
  }).join('');
}

/* ---------- 预警自动备份（只备份预警，不含实时信息） ---------- */
/* ---------- 预警自动备份（只备份预警，不含实时信息） ---------- */
function renderBackup(d) {
  const el = $('#bkState');
  if (el) {
    el.innerHTML = (d.enabled ? '<span style="color:var(--ok)">已启用</span>' : '<span class="dim">未启用</span>')
      + (d.hours !== undefined ? ` · 每 ${d.hours} 小时` : '')
      + (d.msg ? ' · ' + esc(String(d.msg)) : '')
      + (d.last ? ` · 最近备份 ${esc(String(d.last))}（${d.lastCount || 0} 条预警）` : ' · 尚无备份')
      + (d.files !== undefined ? ` · 现有 ${d.files} 份` : '')
      + (d.alerts !== undefined ? ` · 当前预警 ${d.alerts} 条` : '');
  }
  if ($('#bkOn') && d.enabled !== undefined) $('#bkOn').checked = !!d.enabled;
  if ($('#bkHours') && d.hours !== undefined && document.activeElement !== $('#bkHours')) $('#bkHours').value = d.hours;
  if ($('#bkKeep') && d.keep !== undefined && document.activeElement !== $('#bkKeep')) $('#bkKeep').value = d.keep;
}
function bindBackup() {
  const save = $('#btnBkSave');
  if (!save || save.dataset.b) return;
  save.dataset.b = '1';
  save.onclick = () => call('backup_set', {
    enabled: !!($('#bkOn') || {}).checked,
    hours: parseInt(($('#bkHours') || {}).value, 10),
    keep: parseInt(($('#bkKeep') || {}).value, 10)
  });
  $('#btnBkNow').onclick = () => call('backup_now', {});
  $('#btnBkOpen').onclick = () => call('backup_open', {});
  call('backup_get');
}

/* ---------- 同步预警（只读 HTTP 接口） ---------- */
function renderSync(d) {
  const on = !!d.enabled, up = !!d.listening;
  const st = $('#syncState');
  if (st) {
    st.innerHTML = (on ? (up ? '<span style="color:var(--ok)">● 监听中</span>' : '<span style="color:var(--err)">● 已启用但未监听</span>')
                       : '<span class="dim">— 未启用</span>')
      + (d.msg ? ' · ' + esc(String(d.msg)) : '')
      + (d.reqCount ? ' · 已服务 ' + d.reqCount + ' 次' : '')
      + (d.lastReq ? ' · 最近：' + esc(String(d.lastReq)).slice(0, 60) : '');
  }
  if ($('#syncOn') && d.enabled !== undefined) $('#syncOn').checked = on;
  if ($('#syncPort') && d.port && document.activeElement !== $('#syncPort')) $('#syncPort').value = d.port;
  if ($('#syncAclMode') && d.aclMode !== undefined) $('#syncAclMode').value = String(d.aclMode);
  if ($('#syncAclList') && d.aclList !== undefined && document.activeElement !== $('#syncAclList'))
    $('#syncAclList').value = String(d.aclList || '');
  if ($('#syncIpSel') && d.ip) {
    const has = Array.from($('#syncIpSel').options).some(o => o.value === String(d.ip));
    if (!has) { const o = document.createElement('option'); o.value = d.ip; o.textContent = d.ip; $('#syncIpSel').appendChild(o); }
    $('#syncIpSel').value = String(d.ip);
  }
  if ($('#syncBaseUrl') && d.baseUrl) $('#syncBaseUrl').textContent = d.baseUrl;
  if ($('#syncToken') && d.token) $('#syncToken').value = d.token;
  if ($('#syncState') && d.token && !d.msg) $('#syncState').innerHTML += ' · 令牌已启用';
}
function bindSync() {
  const save = $('#btnSyncSave');
  if (!save || save.dataset.b) return;
  save.dataset.b = '1';
  save.onclick = () => call('sync_set', {
    enabled: !!($('#syncOn') || {}).checked,
    ip: $('#syncIpSel').value || '127.0.0.1',
    port: parseInt(($('#syncPort') || {}).value, 10) || 8899,
    aclMode: parseInt(($('#syncAclMode') || {}).value, 10) || 0,
    aclList: ($('#syncAclList') || {}).value || ''
  });
  $('#btnSyncCopy').onclick = () => {
    const t = ($('#syncBaseUrl') || {}).textContent || '';
    if (navigator.clipboard) navigator.clipboard.writeText(t);
    showToast('已复制：' + t);
  };
  $('#btnSyncProbe').onclick = () => {
    const base = (($('#syncBaseUrl') || {}).textContent || '').trim();
    fetch(base + '/api/health').then(r => r.json()).then(j => showToast('自检通过：' + JSON.stringify(j).slice(0, 120)))
      .catch(e => showToast('自检失败：' + e.message));
  };
  const tokCopy = $('#btnSyncTokCopy');
  if (tokCopy && !tokCopy.dataset.b) {
    tokCopy.dataset.b = '1';
    tokCopy.onclick = () => {
      const v = ($('#syncToken') || {}).value || '';
      if (navigator.clipboard) navigator.clipboard.writeText(v).then(() => showToast('令牌已复制'), () => showToast('复制失败，请手动选择'));
    };
  }
  const tokReset = $('#btnSyncTokReset');
  if (tokReset && !tokReset.dataset.b) {
    tokReset.dataset.b = '1';
    tokReset.onclick = () => { if (confirm('重置后其他系统必须更新 X-API-Key，确定？')) call('sync_token_reset', {}); };
  }
  call('sync_get');
}

/* ---------- 采集概览（打开工作台首页时统计一次；不再后台轮询） ---------- */
let ovTimer = null, ovLast = 0;
function ovTick(force) {
  const page = document.querySelector('.body.on');
  const onWork = !page || page.id === 'p-work';
  if (!onWork && !force) return;
  const now = Date.now();
  if (!force && now - ovLast < 4800) return;
  ovLast = now;
  call('refresh_state', {});
  call('ingest_rates', {});
}
function bindOverview() {
  const b = $('#btnOvRefresh');
  if (b && !b.dataset.b) { b.dataset.b = '1'; b.onclick = () => { ovTick(true); call('ingest_rates', {}); }; }
  if (ovTimer) { clearInterval(ovTimer); ovTimer = null; }   // 不再后台轮询：多次 COUNT 查询没必要
}

/* ---------- 刷新 ---------- */
function refreshAll() {
  // 主程序推的是扁平字段（total/today/neg/platforms…），旧代码只读 P.stats → 概览永远 0。
  // 两种形状都兼容，并给数字加千分位。
  const st = Object.assign({}, P, P.stats || {});
  const nf = v => (v === 0 || v) ? Number(v).toLocaleString('zh-CN') : '0';
  const setTxt = (sel, v) => { const e = $(sel); if (e) e.textContent = nf(v); };
  setTxt('#stTotal', st.total);
  setTxt('#stToday', st.today);
  setTxt('#stNeg', st.neg);
  const plats = st.platforms || [];
  if ($('#stPlats')) $('#stPlats').textContent = Array.isArray(plats) ? plats.length : (plats || 0);
  if ($('#stPos')) setTxt('#stPos', st.pos);
  if ($('#stNeu')) setTxt('#stNeu', st.neu);
  if ($('#stNeg2')) setTxt('#stNeg2', st.neg);
  $('#moRuns').textContent = st.runs || 0;
  $('#moOk').textContent = st.ok || 0;
  $('#moFail').textContent = st.fail || 0;
  $('#moAvg').textContent = st.runs ? (st.ok / st.runs).toFixed(1) : 0;
  renderAccounts(); renderTasks(); renderStream(); renderAlerts(); renderBookmarks(); renderHistory(); renderAlertManage();
  renderLlmForm(); bindLlm(); renderAlertInsight(); renderJudgeLog();
  drawAnalysis(true);
  renderGateBar();
  if (P.notifyOn !== undefined && $('#pushOn')) { $('#pushOn').checked = !!P.notifyOn; $('#pushMin').value = String(P.notifyMin || 3); }
  fillPlatSelect($('#accPlatform')); fillPlatSelect($('#taskPlatform')); fillPlatSelect($('#alPlatform'));
  renderDefTab();
  renderSpoof(); bindSpoof();
  if (!P._defTabBound) { P._defTabBound = 1; bindDefTab(); }
}

/* ---------- 事件 ---------- */
$('#accForm').onsubmit = e => {
  e.preventDefault();
  call('add_account', {platform: $('#accPlatform').value, phone: $('#accPhone').value,
    nickname: $('#accNick').value, cookie: $('#accCookie').value});
  $('#accMsg').textContent = '已提交，等待结果…';
};
const accRef = $('#btnAccRefresh');
if (accRef && !accRef.dataset.b) {
  accRef.dataset.b = '1';
  accRef.onclick = () => {
    const o = accRef.textContent;
    accRef.disabled = true; accRef.textContent = '检测中…';
    call('acc_state');
    setTimeout(() => { accRef.disabled = false; accRef.textContent = o; }, 1200);
  };
}
$('#btnChromeSync').onclick = () => {
  const b = $('#btnChromeSync');
  b.disabled = true;
  $('#accMsg').textContent = '正在同步 Chrome 登录态（如 Chrome 未关闭会失败，请先关闭后重试）…';
  if (window._syncWdt) clearTimeout(window._syncWdt);
  window._syncWdt = setTimeout(() => {
    b.disabled = false;
    $('#accMsg').textContent = '同步超时：请确认 Chrome 已关闭后再次点击「⇄ 同步 Chrome 登录态」';
  }, 12000);
  call('sync_chrome', {});
};
$('#taskForm').onsubmit = e => {
  e.preventDefault();
  call('create_task', {name: $('#taskName').value, platform: $('#taskPlatform').value,
    mode: $('#taskMode').value, keyword: $('#taskKeyword').value, interval: parseInt($('#taskInterval').value)});
};
$('#btnAlertSearch').onclick = () => { alFilter = ($('#alSearch').value || '').trim(); alPage = 1; renderAlertManage(); };
$('#alSearch').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); $('#btnAlertSearch').click(); } });
$('#btnAlertReset').onclick = () => { alFilter = ''; $('#alSearch').value = ''; alPage = 1; renderAlertManage(); };
$('#alPageSize').onchange = () => { alPageSize = parseInt($('#alPageSize').value) || 20; alPage = 1; renderAlertManage(); };
$('#alPgFirst').onclick = () => { alPage = 1; renderAlertManage(); };
$('#alPgPrev').onclick = () => { if (alPage > 1) { alPage--; renderAlertManage(); } };
$('#alPgNext').onclick = () => { const p = Math.ceil(alFiltered().length / alPageSize); if (alPage < p) { alPage++; renderAlertManage(); } };
$('#alPgLast').onclick = () => { alPage = Math.ceil(alFiltered().length / alPageSize); renderAlertManage(); };
$('#btnAlertAdd').onclick = () => {
  const t = $('#alTitle').value.trim();
  if (!t) { $('#alTitle').focus(); return; }
  call('alert_add', {platform: $('#alPlatform').value, title: t, author: '', sentiment: '中性', note: '手动添加', url: ($('#alUrl').value || '').trim()});
  $('#alTitle').value = '';
  $('#alUrl').value = '';
  setTimeout(() => call('refresh'), 200);
};
document.addEventListener('click', ev => {
  if (ev.target.closest && ev.target.closest('button')) return;  // 操作按钮（修改/删除）不触发行点击
  // 预警信息列表：整行或标题链接
  const el = ev.target.closest && ev.target.closest('.alink, .alrow');
  if (el && el.dataset.alid) {
    ev.preventDefault();  // 面板内不整页导航，改由应用新标签打开（等效 _blank）
    const a = (P.alerts || []).find(x => x.id === Number(el.dataset.alid));
    if (a && a.url && /^https?:\/\//.test(a.url)) call('open_url', {url: a.url, platform: a.platform || ''});
    return;
  }
  // 实时信息采集列表：标题链接 / 整行（关键：这里必须 preventDefault，
  // 否则 WebView2 会把「面板自己」导航到该网址，工作台页面就被顶掉了，点标签也回不来）
  const stEl = ev.target.closest && ev.target.closest('a[data-postid], tr[data-postid]');
  if (stEl) {
    ev.preventDefault();
    const pid = stEl.dataset.postid || (stEl.closest('tr[data-postid]') || {}).dataset?.postid;
    const x = (stItems || []).find(y => String(y.id) === String(pid));
    if (x) openPostBest(x);
  }
});
// 内容型链接判定：只有这些路径才是「这条内容自己的页面」；
// 首页/作者页/搜索页/空链接点开必然和标题对不上 → 改为按标题搜索
function isContentUrl(u) {
  return /^https?:\/\/\S+\/(video|note|article|explore|p|question|answer|status|watch|short-video|detail)\b/i.test(u || '');
}
function searchUrlFor(platform, kw) {
  const q = encodeURIComponent((kw || '').slice(0, 80));
  if (!q) return '';
  switch (platform) {
    case 'douyin': return 'https://www.douyin.com/search/' + q;
    case 'toutiao': return 'https://so.toutiao.com/search?keyword=' + q;
    case 'kuaishou': return 'https://www.kuaishou.com/search/video?searchKey=' + q;
    case 'xiaohongshu': return 'https://www.xiaohongshu.com/search_result?keyword=' + q;
    case 'bilibili': return 'https://search.bilibili.com/all?keyword=' + q;
    case 'weibo': return 'https://s.weibo.com/weibo?q=' + q;
    case 'zhihu': return 'https://www.zhihu.com/search?type=content&q=' + q;
    case 'tieba': return 'https://tieba.baidu.com/f/search/res?qw=' + q;
    default: return 'https://www.baidu.com/s?wd=' + q;
  }
}
function openPostBest(x) {
  const url = (x && x.url) || '';
  if (isContentUrl(url)) { call('open_url', {url: url, platform: x.platform || ''}); return; }
  const s2 = searchUrlFor(x && x.platform, x && x.title);
  if (s2) { call('open_url', {url: s2, platform: x.platform || ''}); showToast('该条无直达链接，已按标题搜索'); }
  else showToast('该条没有可打开的链接');
}
$('#btnClear').onclick = () => { if (confirm('确认清空全部采集数据？')) call('clear_data', {}); };

/* ---------- 自动键鼠（自动刷屏 + 鼠标大师脚本管理） ---------- */
let asState = {}, mdScripts = [], asTimer = null, asBaseElapsed = 0, asBaseAt = 0;
function fmtDur(sec) {
  sec = Math.max(0, Math.floor(sec || 0));
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s2 = sec % 60;
  return (h ? h + '时' : '') + (h || m ? m + '分' : '') + s2 + '秒';
}
function renderAutoKb() {
  const on = !!asState.on;
  const b = $('#asOn');
  if (b) { b.textContent = on ? '● 正在刷屏' : '未运行'; b.style.color = on ? 'var(--ok)' : 'var(--dim)'; }
  const info = $('#asInfo');
  if (info) {
    if (on) {
      asBaseElapsed = asState.elapsed || 0;
      asBaseAt = Date.now();
      info.innerHTML = `正在刷：<b>${esc((asState.tab || '当前标签页')).slice(0, 40)}</b> · 已运行 <b>${fmtDur(asBaseElapsed)}</b> · 已滚动 <b>${asState.scrolls || 0}</b> 次 · 间隔 ${asState.interval || 0}s ±${Math.round((asState.jitter || 0) * 100)}% · 单次 ${asState.step || 0}px`
        + (asState.err ? ` · <span style="color:var(--err)">${esc(asState.err)}</span>` : '');
    } else {
      info.textContent = asState.err ? ('上次异常：' + asState.err) : '— 点击「开始刷屏」后每隔几秒自动向下滚动一屏（带随机抖动），避免机械节奏被平台风控识别';
    }
  }
  const iv = $('#asInterval'), jt = $('#asJitter'), st = $('#asStep'), du = $('#asDur');
  if (iv && document.activeElement !== iv && asState.interval) iv.value = asState.interval;
  if (jt && document.activeElement !== jt && asState.jitter != null) jt.value = Math.round(asState.jitter * 100);
  if (st && document.activeElement !== st && asState.step) st.value = asState.step;
  if (du && document.activeElement !== du && asState.dur != null) du.value = asState.dur;
  const sb = $('#btnAsStart'), tb = $('#btnAsStop');
  if (sb) sb.disabled = on;
  if (tb) tb.disabled = !on;
}
function bindAutoKb() {
  const save = $('#btnAsSave');
  if (save && !save.dataset.b) {
    save.dataset.b = '1';
    save.onclick = () => call('as_set', {
      interval: parseFloat($('#asInterval').value) || 4,
      jitter: (parseFloat($('#asJitter').value) || 0) / 100,
      step: parseInt($('#asStep').value, 10) || 780,
      dur: parseInt($('#asDur').value, 10) || 0
    });
    $('#btnAsStart').onclick = () => call('as_start');
    $('#btnAsStop').onclick = () => call('as_stop');
    $('#btnMdReload').onclick = () => call('md_list');
    $('#btnMdNew').onclick = () => {
      const n = ($('#mdNewName').value || '').trim();
      if (!n) { showToast('请输入脚本名称'); return; }
      call('md_new', { name: n, content: '[]' });
      $('#mdNewName').value = '';
    };
  }
  renderAutoKb();
  if (asTimer) clearInterval(asTimer);
  asTimer = setInterval(() => {                       // 本地秒表：两次推送之间也让时长动起来
    if (!asState.on) return;
    const info = $('#asInfo');
    if (!info) return;
    const el = asBaseElapsed + (Date.now() - asBaseAt) / 1000;
    info.innerHTML = `正在刷：<b>${esc((asState.tab || '当前标签页')).slice(0, 40)}</b> · 已运行 <b>${fmtDur(el)}</b> · 已滚动 <b>${asState.scrolls || 0}</b> 次 · 间隔 ${asState.interval || 0}s ±${Math.round((asState.jitter || 0) * 100)}% · 单次 ${asState.step || 0}px`
      + (asState.err ? ` · <span style="color:var(--err)">${esc(asState.err)}</span>` : '');
  }, 1000);
}
function fmtSize(n) {
  n = n || 0;
  if (n < 1024) return n + ' B';
  if (n < 1024 * 1024) return (n / 1024).toFixed(1) + ' KB';
  return (n / 1024 / 1024).toFixed(2) + ' MB';
}
function fmtTime(ts) {
  if (!ts) return '—';
  const d = new Date(ts * 1000), p = n => (n < 10 ? '0' : '') + n;
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}
function renderMdScripts() {
  const body = $('#mdBody');
  if (!body) return;
  body.innerHTML = '';
  const em = $('#mdEmpty');
  if (em) em.style.display = mdScripts.length ? 'none' : '';
  $('#mdCount').textContent = `共 ${mdScripts.length} 个脚本`;
  mdScripts.forEach((x, i) => {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${i + 1}</td>
      <td style="max-width:340px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(x.name)}">${esc(x.name)}</td>
      <td>${x.events || 0}</td><td>${fmtSize(x.size)}</td><td>${fmtTime(x.mtime)}</td>
      <td style="white-space:nowrap">
        <button class="sm ghost" onclick="mdLoad('${esc(x.name)}')">编辑</button>
        <button class="sm ghost" onclick="mdRename('${esc(x.name)}')">重命名</button>
        <button class="sm danger" onclick="mdDelete('${esc(x.name)}')">删除</button>
      </td>`;
    body.appendChild(tr);
  });
}
/* ---------- 鼠标大师：动作编辑器 ---------- */
let mdSteps = [], mdCurName = '', mdPlayOn = false;
const MD_TYPES = { move: '移动鼠标', click: '左键单击', dblclick: '左键双击', rclick: '右键单击',
                   scroll: '滚轮滚动', key: '按键', text: '输入文本', wait: '等待', goto: '打开网址',
                   repeat_begin: '循环开始(次数)', repeat_end: '循环结束', cond: '条件判断(JS)',
                   pixcmp: '区域截图比对' };
const MD_KEY_HINT = 'enter/tab/esc/space/up/down/left/right/home/end/pageup/pagedown/backspace/delete';

// 每种动作需要哪些字段
function mdShape(t) {
  if (t === 'move') return { xy: true, dur: true, param: '' };
  if (t === 'click' || t === 'dblclick' || t === 'rclick') return { xy: true, dur: false, param: '' };
  if (t === 'scroll') return { xy: true, dur: false, param: '', dxdy: true };
  if (t === 'key') return { xy: false, dur: false, param: 'key' };
  if (t === 'text') return { xy: false, dur: false, param: 'text' };
  if (t === 'goto') return { xy: false, dur: false, param: 'url' };
  if (t === 'repeat_begin') return { xy: false, dur: false, param: '', extra: 'count' };
  if (t === 'cond') return { xy: false, dur: false, param: 'js', extra: 'skip' };
  if (t === 'pixcmp') return { xy: true, dur: false, param: 'wh', extra: 'skip' };
  return { xy: false, dur: false, param: '' };            // wait / repeat_end
}

// 录制的事件（鼠标大师原始格式）→ 可编辑步骤
function mdToSteps(raw) {
  if (!Array.isArray(raw)) return [];
  const out = [];
  for (let i = 0; i < raw.length; i++) {
    const e = raw[i] || {}, t = String(e.type || ''), tm = +e.time || 0;
    if (t === 'move') out.push({ type: 'move', x: Math.round(+e.x || 0), y: Math.round(+e.y || 0), dur: Math.round(+e.dur || 0), time: tm });
    else if (t === 'click') {
      if (e.pressed === false) continue;                   // 只保留按下（配对成单击）
      const right = String(e.button || '').indexOf('right') >= 0;
      out.push({ type: right ? 'rclick' : 'click', x: Math.round(+e.x || 0), y: Math.round(+e.y || 0), time: tm });
    }
    else if (t === 'scroll') out.push({ type: 'scroll', dx: Math.round(+e.dx || 0), dy: Math.round(+e.dy || 0), time: tm });
    else if (t === 'key_press') out.push({ type: 'key', key: String(e.key || '').replace(/^Key\./, ''), time: tm });
    else if (t === 'key_release') continue;
    else if (MD_TYPES[t]) {
      const st = { type: t, time: tm };
      if (e.x != null) st.x = Math.round(+e.x || 0);
      if (e.y != null) st.y = Math.round(+e.y || 0);
      if (e.dur != null) st.dur = Math.round(+e.dur || 0);
      if (e.key != null) st.key = String(e.key);
      if (e.text != null) st.text = String(e.text);
      out.push(st);
    }
  }
  return out;
}

// 步骤 → 落盘 JSON（数值字段一律数字，时间统一用秒）
function mdFromSteps(steps) {
  return steps.map(s => {
    const o = { type: s.type, time: Math.max(0, (+s.time || 0)) };
    const sh = mdShape(s.type);
    if (sh.dxdy) { o.dx = Math.round(+s.dx || 0); o.dy = Math.round(+s.dy || 0); }
    else if (sh.xy) { o.x = Math.round(+s.x || 0); o.y = Math.round(+s.y || 0); }
    if (sh.dur) o.dur = Math.max(0, Math.round(+s.dur || 0));
    if (sh.param === 'key') o.key = String(s.key || '').trim();
    if (sh.param === 'text') o.text = String(s.text || '');
    if (sh.param === 'url') o.text = String(s.text || '').trim();
    if (sh.param === 'js') o.js = String(s.js || '').trim();
    if (sh.param === 'wh') { o.w = Math.max(1, Math.round(+s.w || 1)); o.h = Math.max(1, Math.round(+s.h || 1)); o.tol = Math.max(0, +s.tol || 0); }
    if (sh.extra === 'count') o.count = Math.max(0, Math.round(+s.count || 0));
    if (sh.extra === 'skip') o.skip = Math.max(0, Math.round(+s.skip || 0));
    return o;
  });
}

function mdEdit(name, content) {
  let raw = [];
  try { raw = JSON.parse(content || '[]'); } catch (e) { showToast('脚本 JSON 解析失败：' + e.message); return; }
  mdSteps = mdToSteps(raw);
  mdCurName = name;
  const card = $('#mdEditorCard');
  if (card) card.style.display = '';
  const nm = $('#mdEdName');
  if (nm) nm.textContent = '— ' + name + '（' + mdSteps.length + ' 步）';
  mdPlayOn = false;
  renderMdSteps();
  if (card && card.scrollIntoView) card.scrollIntoView({ block: 'nearest' });
}

function mdStepRow(s, i) {
  const sh = mdShape(s.type);
  const opts = Object.keys(MD_TYPES).map(k => `<option value="${k}"${k === s.type ? ' selected' : ''}>${MD_TYPES[k]}</option>`).join('');
  const num = (k, v) => `<input data-i="${i}" data-k="${k}" type="number" style="width:100%" value="${v == null ? 0 : v}">`;
  const xCell = sh.dxdy ? num('dx', s.dx) : (sh.xy ? num('x', s.x) : '<span class="dim">—</span>');
  const yCell = sh.dxdy ? num('dy', s.dy) : (sh.xy ? num('y', s.y) : '<span class="dim">—</span>');
  let pCell = '<span class="dim">—</span>';
  if (sh.param === 'wh') {
    const wh = `${s.w || 0},${s.h || 0},${s.tol != null ? s.tol : 2}`;
    pCell = `<input data-i="${i}" data-k="wh" style="width:100%" placeholder="宽,高,容差%  例：300,120,2" value="${esc(wh)}">`;
  } else if (sh.param) {
    const ph = sh.param === 'key' ? MD_KEY_HINT
      : (sh.param === 'url' ? 'https://…'
      : (sh.param === 'js' ? 'document.querySelector(".x")!==null' : '要输入的文本'));
    pCell = `<input data-i="${i}" data-k="${sh.param}" style="width:100%" placeholder="${ph}" value="${esc(String(s[sh.param] || ''))}">`;
  }
  const eCell = sh.extra
    ? `<input data-i="${i}" data-k="${sh.extra}" type="number" style="width:100%" value="${s[sh.extra] != null ? s[sh.extra] : (sh.extra === 'count' ? 2 : 0)}" title="${sh.extra === 'count' ? '循环次数' : '不满足时跳过的后续步数'}">`
    : '<span class="dim">—</span>';
  const durCell = sh.dur ? num('dur', s.dur) : '<span class="dim">—</span>';
  const tCell = `<input data-i="${i}" data-k="time" type="number" step="50" style="width:100%" value="${Math.round((+s.time || 0) * 1000)}" title="毫秒">`;
  return `<tr data-i="${i}">
    <td>${i + 1}</td>
    <td><select data-i="${i}" data-k="type" style="width:100%">${opts}</select></td>
    <td>${xCell}</td><td>${yCell}</td><td>${pCell}</td><td>${eCell}</td><td>${tCell}</td><td>${durCell}</td>
    <td style="white-space:nowrap">
      <button class="sm ghost" data-md="up" data-i="${i}" title="上移" aria-label="上移该动作">↑</button>
      <button class="sm ghost" data-md="down" data-i="${i}" title="下移" aria-label="下移该动作">↓</button>
      <button class="sm ghost" data-md="dup" data-i="${i}" title="复制" aria-label="复制该动作">⧉</button>
      <button class="sm danger" data-md="del" data-i="${i}" title="删除" aria-label="删除该动作">✕</button>
    </td></tr>`;
}

function renderMdSteps() {
  const body = $('#mdStepsBody');
  if (!body) return;
  body.innerHTML = mdSteps.map(mdStepRow).join('');
  const em = $('#mdStepsEmpty');
  if (em) em.style.display = mdSteps.length ? 'none' : '';
  const nm = $('#mdEdName');
  if (nm && mdCurName) nm.textContent = '— ' + mdCurName + '（' + mdSteps.length + ' 步）';
}

function mdEditField(el) {
  const i = +el.dataset.i, k = el.dataset.k;
  if (!mdSteps[i]) return;
  if (k === 'type') { mdSteps[i] = { type: el.value, time: mdSteps[i].time || 0 }; renderMdSteps(); return; }
  if (k === 'time') { mdSteps[i].time = Math.max(0, (+el.value || 0) / 1000); return; }
  if (k === 'key' || k === 'text' || k === 'js') { mdSteps[i][k] = el.value; return; }
  if (k === 'wh') {                                        // "宽,高,容差%" → w/h/tol
    const p = String(el.value || '').split(',');
    mdSteps[i].w = Math.max(1, Math.round(+p[0] || 0));
    mdSteps[i].h = Math.max(1, Math.round(+p[1] || 0));
    mdSteps[i].tol = Math.max(0, +p[2] || 0);
    return;
  }
  mdSteps[i][k] = Math.round(+el.value || 0);
}

function bindMdEditor() {
  const card = $('#mdEditorCard');
  if (!card || card.dataset.b) return;
  card.dataset.b = '1';
  card.addEventListener('input', e => { if (e.target.dataset && e.target.dataset.k) mdEditField(e.target); });
  card.addEventListener('change', e => { if (e.target.dataset && e.target.dataset.k) mdEditField(e.target); });
  card.addEventListener('click', e => {
    const b = e.target.closest ? e.target.closest('button[data-md]') : null;
    if (!b) return;
    const i = +b.dataset.i, act = b.dataset.md;
    if (act === 'up' && i > 0) { const t = mdSteps[i - 1]; mdSteps[i - 1] = mdSteps[i]; mdSteps[i] = t; }
    else if (act === 'down' && i < mdSteps.length - 1) { const t = mdSteps[i + 1]; mdSteps[i + 1] = mdSteps[i]; mdSteps[i] = t; }
    else if (act === 'dup') { mdSteps.splice(i + 1, 0, JSON.parse(JSON.stringify(mdSteps[i]))); }
    else if (act === 'del') { mdSteps.splice(i, 1); }
    renderMdSteps();
  });
  $('#btnMdAdd').onclick = () => {
    const t = $('#mdAddType').value;
    const st = { type: t, time: 0.3 };
    if (mdShape(t).xy) { st.x = 400; st.y = 300; }
    if (t === 'scroll') { st.dx = 0; st.dy = 600; }
    if (mdShape(t).dur) st.dur = 300;
    if (t === 'key') st.key = 'enter';
    if (t === 'text') st.text = '';
    if (t === 'goto') st.text = 'https://';
    if (t === 'cond') st.js = '';
    if (t === 'repeat_begin') st.count = 3;
    if (t === 'pixcmp') { st.x = 100; st.y = 120; st.w = 300; st.h = 120; st.tol = 2; }
    mdSteps.push(st);
    renderMdSteps();
  };
  $('#btnMdSave').onclick = () => {
    if (!mdCurName) { showToast('请先从脚本列表里选择脚本'); return; }
    call('md_save', { name: mdCurName, content: JSON.stringify(mdFromSteps(mdSteps)) });
  };
  $('#btnMdSaveAs').onclick = () => {
    const n = prompt('另存为（新脚本名，可省略 .json）', (mdCurName || 'script').replace(/\.json$/i, '_副本'));
    if (!n) return;
    mdCurName = /\.json$/i.test(n) ? n : n + '.json';
    call('md_new', { name: mdCurName, content: JSON.stringify(mdFromSteps(mdSteps)) });
    const nm = $('#mdEdName'); if (nm) nm.textContent = '— ' + mdCurName + '（' + mdSteps.length + ' 步）';
  };
  $('#btnMdPlay').onclick = () => {
    if (!mdSteps.length) { showToast('没有步骤可试运行'); return; }
    mdPlayOn = true;
    call('md_play', { content: JSON.stringify(mdFromSteps(mdSteps)) });
  };
  $('#btnMdPlayStop').onclick = () => call('md_play_stop', {});
  $('#btnMdClose').onclick = () => { $('#mdEditorCard').style.display = 'none'; mdCurName = ''; };
  mdRenderPlay({ on: false });
}

function mdRenderPlay(d) {
  const el = $('#mdPlayInfo');
  if (!el) return;
  mdPlayOn = !!d.on;
  const pb = $('#btnMdPlay'), sb = $('#btnMdPlayStop');
  if (pb) pb.disabled = mdPlayOn;
  if (sb) sb.disabled = !mdPlayOn;
  if (d.on) {
    el.innerHTML = `● 正在试运行 <b>${d.idx || 0}/${d.total || mdSteps.length}</b> 步（${esc(d.type || '')}）— 想中止点「■ 停止」`;
  } else {
    el.innerHTML = d.why === 'done'
      ? `✓ 试运行完成（共 ${d.total || mdSteps.length || 0} 步）· ${d.total || mdSteps.length} 个动作已回放到当前标签`
      : '未试运行 · 点击「▶ 在当前标签试运行」会用真实鼠标键盘事件在当前页面回放（不会改动脚本文件）';
    if (d.why && d.why !== 'done' && d.why !== 'restart') el.innerHTML = '已停止试运行' + (d.err ? '：' + esc(d.err) : '');
  }
}
function mdLoad(name) { call('md_script', { name }); }
function mdRename(name) {
  const n = prompt('新名称（可省略 .json）：', name.replace(/\.json$/i, ''));
  if (!n) return;
  call('md_rename', { name, newName: n });
}
function mdDelete(name) {
  if (!confirm('确认删除脚本「' + name + '」？此操作不可恢复。')) return;
  call('md_del', { name });
}


fillPlatSelect($('#accPlatform')); fillPlatSelect($('#taskPlatform')); fillPlatSelect($('#alPlatform'));
bindPushForm();
bindKwSForm();
bindMdEditor();
bindOverview();
bindSync();
bindBackup();
call('init', {});
 }
{ 
(function(){
  var cur = '';
  window.__fullOpen = false;
  function lockPageScroll(lock){
    // 弹层开着时锁死背景滚动：否则滚到底后滚轮冒泡，背后 .body 跟着滚，
    // 头部还有 backdrop-filter，每帧重绘整屏 → 看起来就是「全文窗口老闪」。
    try {
      if (lock) {
        if (window.__savedScroll === undefined) {
          window.__savedScroll = [];
          var targets = [document.body].concat([].slice.call(document.querySelectorAll('.body, .main, .side .bmtree')));
          targets.forEach(function(el){
            if (!el) return;
            window.__savedScroll.push([el, el.style.overflow]);
            el.style.overflow = 'hidden';
          });
        }
        document.documentElement.classList.add('modal-open');
      } else if (window.__savedScroll) {
        window.__savedScroll.forEach(function(p){ p[0].style.overflow = p[1] || ''; });
        window.__savedScroll = undefined;
        document.documentElement.classList.remove('modal-open');
      }
    } catch (e) {}
  }
  function modal(show){
    var m = document.getElementById('fullModal');
    if (m) m.style.display = show ? 'block' : 'none';
    window.__fullOpen = !!show;
    lockPageScroll(!!show);
    if (!show) {   // 关闭时补一次刷新（弹层期间跳过的列表渲染）
      try { if (typeof renderStreamPage === 'function') renderStreamPage(); } catch (e) {}
      try { if (typeof renderAlertManage === 'function') renderAlertManage(); } catch (e) {}
    }
  }
  window.showFull = function(kind, id){
    cur = '';
    document.getElementById('fullBody').textContent = '加载中…';
    document.getElementById('fullMeta').textContent = (kind === 'alert' ? '预警 ' : '实时信息 ') + '#' + id;
    modal(true);
    var params = kind === 'alert' ? {id:0, aid:id} : {id:id};
    if (typeof call === 'function') call('post_full', params);
  };
  document.addEventListener('click', function(e){
    var t = e.target;
    if (!t) return;
    if (t.id === 'fullClose' || t.id === 'fullModal') modal(false);
    if (t.id === 'fullCopy' && cur) {
      try { navigator.clipboard.writeText(cur); t.textContent = '已复制'; setTimeout(function(){ t.textContent='复制'; }, 1500); } catch(err){}
    }
    if (t.id === 'btnSensSave') {
      var v = (document.getElementById('sensWords').value || '');
      if (typeof call === 'function') call('sens_save', { text: v });
      var h = document.getElementById('sensHint');
      if (h) h.textContent = '已保存';
    }
  });
  try {
    chrome.webview.addEventListener('message', function(e){
      var d = null;
      try { d = typeof e.data === 'string' ? JSON.parse(e.data) : e.data; } catch(err){ return; }
      if (!d) return;
      // C++ 侧 SendPanel("post_full", {id, content}) 发的是 {type, data:{...}}；
      // 老代码读顶层 d.content → 永远对不上，弹层就停在「加载中」。
      var pl = (d && d.data && typeof d.data === 'object') ? d.data : d;
      if (typeof pl.content === 'string' && pl.id !== undefined && pl.alerts === undefined && pl.stream === undefined) {
        cur = pl.content || '';
        var body = document.getElementById('fullBody');
        if (body) body.textContent = cur || '（暂无全文：该条目还没有累积正文，浏览页面或滚动评论区后会自动补齐）';
        var meta = document.getElementById('fullMeta');
        if (meta) {
          var stamp = meta.textContent.replace(/ · \d+ 字$/, '');
          meta.textContent = stamp + ' · ' + cur.length + ' 字';
        }
      }
      if (d.sensWords !== undefined) {
        var ta = document.getElementById('sensWords');
        if (ta && document.activeElement !== ta) ta.value = d.sensWords;
      }
    });
  } catch(err){}
})();
 }