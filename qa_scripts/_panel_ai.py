# -*- coding: utf-8 -*-
p = 'panel/panel.html'
s = open(p, encoding='utf-8').read()

# ========== A) 侧栏底署名 ==========
oA = '  <div class="foot">引擎 <b>●</b> 就绪<br>C++ 原生内核 · v1.0</div>'
nA = '  <div class="foot">引擎 <b>●</b> 就绪<br>C++ 原生内核 · v1.0<br>程序开发：项目组（吴）</div>'
assert s.count(oA) == 1
s = s.replace(oA, nA)

# ========== B) 系统设置·大模型卡（默认标签页卡后） ==========
oB = '''      <div class="dim" style="font-size:11px;margin-top:8px">当前默认：<span id="defTabNow" style="color:var(--acc)">空白页（about:blank）</span></div>
    </div>
    <div class="grid g2">'''
nB = '''      <div class="dim" style="font-size:11px;margin-top:8px">当前默认：<span id="defTabNow" style="color:var(--acc)">空白页（about:blank）</span></div>
    </div>
    <div class="card"><h3><span class="dot" style="background:linear-gradient(135deg,#7c3aed,#2563eb)"></span>大模型 <span class="dim" style="font-size:11px">— OpenAI 兼容 API，用于 AI 过滤 / 单条 AI 研判 / 智能分析</span></h3>
      <form style="margin-top:4px;flex-wrap:wrap">
        <label style="display:flex;align-items:center;gap:7px">接口地址<input id="llmBase" placeholder="https://api.deepseek.com/v1" style="min-width:280px"></label>
        <label style="display:flex;align-items:center;gap:7px">模型名<input id="llmModel" placeholder="deepseek-chat" style="min-width:180px"></label>
        <label style="display:flex;align-items:center;gap:7px;flex:1 1 100%">API Key<input id="llmKey" type="password" placeholder="sk-..." style="min-width:340px;flex:1"></label>
        <label style="display:flex;align-items:center;gap:7px;flex:1 1 100%"><input type="checkbox" id="setAIFilter" style="accent-color:#7c3aed"> 信息流 AI 过滤（等同信息流面板「AI过滤」勾选，剔除广告等无效信息后入流）</label>
        <label style="display:flex;align-items:center;gap:7px;flex:1 1 100%">智能分析研判提示词（AI 智能分析时作为系统角色要求）
          <textarea id="llmPrompt" rows="4" style="width:100%;font-size:12px;margin-top:4px" placeholder="你是资深舆情分析师…"></textarea></label>
        <button type="button" id="btnSaveLLM" class="ghost">保存配置</button>
        <button type="button" id="btnTestLLM" class="ghost">测试连接</button>
        <span class="dim" style="font-size:11px">已配置：<span id="llmState">未配置</span></span>
      </form>
    </div>
    <div class="grid g2">'''
assert s.count(oB) == 1
s = s.replace(oB, nB)

# ========== C) 智能分析页：AI 研判卡 + 预警清单卡 ==========
oC1 = '''  <!-- 智能分析 -->
  <div class="body" id="p-analysis">
    <div class="card"><h3><span class="dot"></span>总览</h3>'''
nC1 = '''  <!-- 智能分析 -->
  <div class="body" id="p-analysis">
    <div class="card"><h3><span class="dot" style="background:linear-gradient(135deg,#7c3aed,#2563eb)"></span>大模型智能研判 <span class="dim" style="font-size:11px">— 按系统设置中的研判提示词，对全部预警信息做专业分析（总览 · 平台分布 · 情感占比 · 五级清单）</span></h3>
      <div id="aiBrief" class="dim" style="font-size:12px;margin-bottom:8px;line-height:1.9"></div>
      <div id="aiOut" style="background:var(--bg2);border:1px solid var(--line);border-radius:10px;padding:12px 14px;font-size:12.5px;line-height:1.9;white-space:pre-wrap;max-height:340px;overflow:auto;display:none"></div>
      <div style="margin-top:10px"><button id="btnAiAnalyze" class="ghost" style="background:linear-gradient(135deg,rgba(124,58,237,.22),rgba(37,99,235,.22));border-color:rgba(124,58,237,.45)">🧠 AI 智能分析</button>
        <button id="btnAiClear" class="ghost sm" style="margin-left:8px">清除结果</button></div>
    </div>
    <div class="card"><h3><span class="dot"></span>预警信息清单 <span class="dim" style="font-size:11px">— 按五级严重度从高到低排序（5 最高）</span></h3>
      <div id="aiListWrap" style="max-height:360px;overflow:auto;border:1px solid var(--line);border-radius:10px">
        <table><thead><tr><th>等级</th><th>平台</th><th>标题</th><th>情感</th><th>备注/研判</th></tr></thead>
        <tbody id="aiListBody"></tbody></table>
      </div>
      <div class="dim" style="font-size:11px;margin-top:6px" id="aiListCount"></div>
    </div>
    <div class="card"><h3><span class="dot"></span>总览</h3>'''
assert s.count(oC1) == 1
s = s.replace(oC1, nC1)

# ========== D) 预警行：AI 研判按钮 + 等级徽标 ==========
oD = '''      <td class="sent-${a.sentiment}">${a.sentiment || '中性'}</td>
      <td style="max-width:110px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${a.note || ''}</td>
      <td>${a.time || ''}</td>
      <td style="white-space:nowrap"><button class="sm ghost" onclick="alertEdit(${a.id})">修改</button>
          <button class="sm danger" onclick="call('alert_del',{id:${a.id}})">删除</button></td>`;'''
nD = '''      <td class="sent-${a.sentiment}">${a.sentiment || '中性'} <span style="font-size:10px;color:#fff;background:${sevCol(a.severity)};border-radius:7px;padding:0 6px">${a.severity}级</span></td>
      <td style="max-width:110px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${a.note || ''}</td>
      <td>${a.time || ''}</td>
      <td style="white-space:nowrap"><button class="sm ghost" onclick="call('ai_judge',{id:${a.id}});aiJudgePending(this)">AI研判</button>
          <button class="sm ghost" onclick="alertEdit(${a.id})">修改</button>
          <button class="sm danger" onclick="call('alert_del',{id:${a.id}})">删除</button></td>`;'''
assert s.count(oD) == 1
s = s.replace(oD, nD)

# ========== E) JS：listener ai_analysis + 工具/绑定 ==========
oE = "  if (d.type === 'kw') { KWS = (d.data && d.data.arr) ? d.data.arr : (d.data || []); renderKw(); }\n});"
nE = """  if (d.type === 'kw') { KWS = (d.data && d.data.arr) ? d.data.arr : (d.data || []); renderKw(); }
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
  set('#llmBase'); set('#llmModel'); set('#llmKey'); set('#llmPrompt');
  const af = $('#setAIFilter'); if (af) af.checked = !!P.aiFilter;
  const st = $('#llmState');
  if (st) st.textContent = (P.llmBase && P.llmKey) ? ('已配置 · ' + (P.llmModel || '')) : '未配置（AI 功能不可用）';
}
function bindLlm() {
  const sb = $('#btnSaveLLM');
  if (sb && !sb.dataset.b) {
    sb.dataset.b = '1';
    sb.onclick = () => call('llm_set', {base: $('#llmBase').value.trim(), model: $('#llmModel').value.trim(),
      key: $('#llmKey').value.trim(), prompt: $('#llmPrompt').value, aifilter: $('#setAIFilter').checked ? '1' : '0'});
    const tb = $('#btnTestLLM');
    if (tb) tb.onclick = () => { call('llm_test', {}); tb.textContent = '测试中…'; setTimeout(() => { tb.textContent = '测试连接'; }, 4000); };
  }
  const ab = $('#btnAiAnalyze');
  if (ab && !ab.dataset.b) {
    ab.dataset.b = '1';
    ab.onclick = () => { ab.disabled = true; ab.textContent = '分析中…'; const o = $('#aiOut'); if (o) { o.style.display = ''; o.textContent = 'AI 智能分析中，请稍候…（预警较多时较慢）'; o.style.color = 'var(--dim)'; } call('ai_analyze', {}); };
    const cb = $('#btnAiClear');
    if (cb) cb.onclick = () => { const o = $('#aiOut'); if (o) { o.style.display = 'none'; o.textContent = ''; } };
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
        tr.innerHTML = `<td><span style="color:#fff;background:${sevCol(a.severity)};border-radius:7px;padding:1px 8px;font-size:11px">${a.severity || 3}级</span></td>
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
/* ---------- 词库管理（监控设置页） ---------- */"""
assert s.count(oE) == 1
s = s.replace(oE, nE)

# ========== F) refreshAll 挂 renderLlmForm/renderAlertInsight/bindLlm ==========
oF = "  renderAccounts(); renderTasks(); renderStream(); renderAlerts(); renderPf(); renderBookmarks(); renderHistory(); renderAlertManage();"
nF = "  renderAccounts(); renderTasks(); renderStream(); renderAlerts(); renderPf(); renderBookmarks(); renderHistory(); renderAlertManage();\n  renderLlmForm(); bindLlm(); renderAlertInsight();"
assert s.count(oF) == 1
s = s.replace(oF, nF)

open(p, 'w', encoding='utf-8').write(s)
print('panel ok')
