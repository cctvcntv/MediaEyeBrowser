# -*- coding: utf-8 -*-
"""p164: 工作台新增「自动键鼠」栏目（刷屏设置 + 状态 + MouseDash 脚本增删改查）"""
import io
import sys

P = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
s = io.open(P, 'r', encoding='utf-8', newline='').read()


def step(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(P, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# ---------- 1) 左侧导航 ----------
step("""  <div class="nav" data-p="stream"><span class="ico">📰</span>实时信息</div>""",
     """  <div class="nav" data-p="stream"><span class="ico">📰</span>实时信息</div>
  <div class="nav" data-p="autokb"><span class="ico">🖱</span>自动键鼠</div>""", '导航项')

# ---------- 2) 页面 ----------
PAGE = """  <!-- 自动键鼠（自动刷屏 + 鼠标大师脚本管理） -->
  <div class="body" id="p-autokb">
    <div class="card"><h3><span class="dot"></span>自动刷屏 <span class="dim" style="font-size:12px">— 像人一样定时向下滚屏，自动采集抖音/快手/B站/小红书的视频与评论；不装鼠标大师也能用</span></h3>
      <div style="display:flex;flex-wrap:wrap;gap:10px;align-items:flex-end;margin-bottom:10px">
        <label class="dim" style="font-size:13px">滚动间隔（秒）<br><input id="asInterval" type="number" min="0.5" max="120" step="0.5" style="width:110px" value="4"></label>
        <label class="dim" style="font-size:13px">间隔抖动（%）<br><input id="asJitter" type="number" min="0" max="90" step="5" style="width:110px" value="35"></label>
        <label class="dim" style="font-size:13px">单次滚动（像素）<br><input id="asStep" type="number" min="100" max="4000" step="20" style="width:120px" value="780"></label>
        <label class="dim" style="font-size:13px">刷屏时长（分钟，0=不限）<br><input id="asDur" type="number" min="0" max="1440" step="5" style="width:140px" value="30"></label>
        <button id="btnAsSave" class="ghost">💾 保存参数</button>
        <button id="btnAsStart" style="background:linear-gradient(135deg,#16a34a,#22c55e);border-color:#16a34a">▶ 开始刷屏</button>
        <button id="btnAsStop" class="ghost danger">■ 停止刷屏</button>
      </div>
      <div id="asState" style="font-size:13px;padding:8px 12px;border-radius:9px;background:var(--bg2);border:1px solid var(--line)">
        <b id="asOn" style="color:var(--dim)">未运行</b>
        <span class="dim" id="asInfo">— 点击「开始刷屏」后每隔几秒自动向下滚动一屏（带随机抖动），避免机械节奏被平台风控识别</span>
      </div>
      <div class="dim" style="font-size:12.5px;margin-top:8px">
        生效平台：抖音 / 快手 / 哔哩哔哩 / 小红书 / 西瓜视频等一切网页（滚的是当前标签页）；详细说明见下方。
      </div>
    </div>

    <div class="card"><h3><span class="dot" style="background:linear-gradient(135deg,#7c3aed,#2563eb)"></span>鼠标大师脚本 <span class="dim" style="font-size:12px">— 增删改查（存放在 tools/MouseDash/macros/，鼠标大师里也能看到同一批脚本）</span></h3>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:8px">
        <input id="mdNewName" placeholder="新脚本名称（自动补 .json）" style="min-width:240px">
        <button id="btnMdNew" class="ghost">＋ 新建空脚本</button>
        <button id="btnMdReload" class="ghost sm">🔄 刷新列表</button>
        <span class="dim" id="mdCount" style="font-size:13px"></span>
      </div>
      <div class="scroll-y" id="mdScroll" style="max-height:360px">
        <table><thead><tr><th style="width:44px">#</th><th>脚本名</th><th style="width:88px">事件数</th><th style="width:100px">大小</th><th style="width:150px">修改时间</th><th style="width:240px">操作</th></tr></thead>
        <tbody id="mdBody"></tbody></table>
      </div>
      <div class="empty" id="mdEmpty">暂无脚本（鼠标大师录制后会出现在这里）</div>
    </div>

    <div class="card"><h3><span class="dot"></span>使用说明</h3>
      <div class="help help-c">
        <p><b>开始刷屏</b>：先打开目标网站（如抖音推荐流），点「开始刷屏」或右栏「开始刷屏」按钮即可；再点一次（或「停止刷屏」）结束。</p>
        <p><b>参数含义</b>：间隔=平均几秒滚一屏；抖动=每次间隔随机上下浮动的百分比（防机械节奏）；单次滚动=滚多少像素（约半屏～一屏）；刷屏时长到点自动停。</p>
        <p><b>与采集的关系</b>：刷屏只负责滚动，内容仍由「实时信息」采集（需右栏「启用」勾选）；标题带链接的记录点开直达视频，无直达链接的点标题会按标题搜索。</p>
        <p><b>脚本管理</b>：这里管理的是鼠标大师的宏脚本；「编辑」会载入脚本 JSON，可直接改事件后保存。</p>
      </div>
    </div>
  </div>

"""
step("""  <!-- 账号中心 -->""", PAGE + """  <!-- 账号中心 -->""", '自动键鼠页面')

# ---------- 3) 导航标题映射 ----------
step("""  stream:['实时信息','采集流水 · 分页 · AI 研判入库'],""",
     """  stream:['实时信息','采集流水 · 分页 · AI 研判入库'],
  autokb:['自动键鼠','自动刷屏 · 鼠标大师脚本管理'],""", '页面标题映射')

# ---------- 4) switchPage 钩子 ----------
step("""  if (name === 'stream') { bindStreamPage(); reqStream(1); }   // 实时信息：载入第一页""",
     """  if (name === 'stream') { bindStreamPage(); reqStream(1); }   // 实时信息：载入第一页
  if (name === 'autokb') { bindAutoKb(); call('as_get'); call('md_list'); }   // 自动键鼠：拉配置与脚本列表""",
     'switchPage 钩子')

# ---------- 5) 消息分发 ----------
step("""  if (d.type === 'post_page') {""",
     """  if (d.type === 'autoscroll') { asState = d.data || {}; renderAutoKb(); }
  if (d.type === 'md_scripts') { mdScripts = d.data || []; renderMdScripts(); }
  if (d.type === 'md_script') { const x = d.data || {}; mdEdit(x.name, x.content); }
  if (d.type === 'md_result') { showToast(typeof d.data === 'string' ? d.data : '操作完成'); call('md_list'); }
  if (d.type === 'post_page') {""", '消息分发')

# ---------- 6) JS 逻辑（放到脚本末尾之前） ----------
JS = """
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
      info.innerHTML = `已运行 <b>${fmtDur(asBaseElapsed)}</b> · 已滚动 <b>${asState.scrolls || 0}</b> 次 · 间隔 ${asState.interval || 0}s ±${Math.round((asState.jitter || 0) * 100)}% · 单次 ${asState.step || 0}px`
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
    info.innerHTML = `已运行 <b>${fmtDur(el)}</b> · 已滚动 <b>${asState.scrolls || 0}</b> 次 · 间隔 ${asState.interval || 0}s ±${Math.round((asState.jitter || 0) * 100)}% · 单次 ${asState.step || 0}px`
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
function mdLoad(name) { call('md_script', { name }); }
function mdEdit(name, content) {
  const txt = prompt('编辑脚本 JSON：' + name, content || '[]');
  if (txt === null) return;
  try { JSON.parse(txt); } catch (e) { showToast('JSON 语法错误，未保存：' + e.message); return; }
  call('md_save', { name, content: txt });
}
function mdRename(name) {
  const n = prompt('新名称（可省略 .json）：', name.replace(/\\.json$/i, ''));
  if (!n) return;
  call('md_rename', { name, newName: n });
}
function mdDelete(name) {
  if (!confirm('确认删除脚本「' + name + '」？此操作不可恢复。')) return;
  call('md_del', { name });
}
"""
step("""$('#btnClear').onclick = () => { if (confirm('确认清空全部采集数据？')) call('clear_data', {}); };""",
     """$('#btnClear').onclick = () => { if (confirm('确认清空全部采集数据？')) call('clear_data', {}); };
""" + JS, '自动键鼠 JS')

# ---------- 7) 表格度量 ----------
step("""#p-accounts table{min-width:900px}""",
     """#p-autokb .scroll-y{overflow-x:auto}
    #p-autokb table{min-width:760px}
    #p-autokb table th:nth-child(1),#p-autokb table td:nth-child(1){width:44px}
    #p-autokb table th:nth-child(3),#p-autokb table td:nth-child(3){width:88px}
    #p-autokb table th:nth-child(4),#p-autokb table td:nth-child(4){width:100px}
    #p-autokb table th:nth-child(5),#p-autokb table td:nth-child(5){width:150px}
    #p-autokb table th:nth-child(6),#p-autokb table td:nth-child(6){width:240px}
    #p-accounts table{min-width:900px}""", '自动键鼠表格样式')

print('panel done')
