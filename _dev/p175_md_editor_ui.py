# -*- coding: utf-8 -*-
"""p175: 工作台-自动键鼠 → 鼠标大师脚本「动作编辑器」（参考鼠标大师：每个动作可设坐标/参数/延时/时长，
支持增删、上下移、复制、保存、另存为、在当前标签试运行）"""
import io
import sys

P = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
s = io.open(P, 'r', encoding='utf-8', newline='').read()


def rep(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(P, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# ---------------- ① 卡片：脚本列表 + 动作编辑器 ----------------
old_card = """    <div class="card"><h3><span class="dot" style="background:linear-gradient(135deg,#7c3aed,#2563eb)"></span>鼠标大师脚本 <span class="dim" style="font-size:12px">— 增删改查（存放在 tools/MouseDash/macros/，鼠标大师里也能看到同一批脚本）</span></h3>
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
    </div>"""

new_card = """    <div class="card"><h3><span class="dot" style="background:linear-gradient(135deg,#7c3aed,#2563eb)"></span>鼠标大师脚本 <span class="dim" style="font-size:12px">— 增删改查（存放在 tools/MouseDash/macros/，鼠标大师里也能看到同一批脚本）</span></h3>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:8px">
        <input id="mdNewName" placeholder="新脚本名称（自动补 .json）" style="min-width:240px">
        <button id="btnMdNew" class="ghost">＋ 新建空脚本</button>
        <button id="btnMdReload" class="ghost sm">🔄 刷新列表</button>
        <span class="dim" id="mdCount" style="font-size:13px"></span>
      </div>
      <div class="scroll-y" id="mdScroll" style="max-height:300px">
        <table><thead><tr><th style="width:44px">#</th><th>脚本名</th><th style="width:88px">步骤数</th><th style="width:100px">大小</th><th style="width:150px">修改时间</th><th style="width:280px">操作</th></tr></thead>
        <tbody id="mdBody"></tbody></table>
      </div>
      <div class="empty" id="mdEmpty">暂无脚本（鼠标大师录制后会出现在这里）</div>
    </div>

    <div class="card" id="mdEditorCard" style="display:none">
      <h3><span class="dot" style="background:linear-gradient(135deg,#f59e0b,#ef4444)"></span>动作编辑器
        <span class="dim" id="mdEdName" style="font-size:12px"></span></h3>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:flex-end;margin-bottom:10px">
        <label class="dim" style="font-size:13px">动作类型<br>
          <select id="mdAddType" style="min-width:150px">
            <option value="move">移动鼠标</option>
            <option value="click">左键单击</option>
            <option value="dblclick">左键双击</option>
            <option value="rclick">右键单击</option>
            <option value="scroll">滚轮滚动</option>
            <option value="key">按键</option>
            <option value="text">输入文本</option>
            <option value="wait">等待</option>
            <option value="goto">打开网址</option>
          </select></label>
        <button id="btnMdAdd" class="ghost">＋ 添加步骤</button>
        <button id="btnMdPlay" class="ghost">▶ 在当前标签试运行</button>
        <button id="btnMdPlayStop" class="ghost sm">■ 停止</button>
        <span style="flex:1"></span>
        <button id="btnMdSave" class="ghost">💾 保存</button>
        <button id="btnMdSaveAs" class="ghost sm">另存为…</button>
        <button id="btnMdClose" class="ghost sm">关闭</button>
      </div>
      <div class="scroll-y" id="mdStepsScroll" style="max-height:430px">
        <table id="mdStepsTable"><thead><tr>
          <th style="width:40px">#</th><th style="width:118px">动作</th>
          <th style="width:96px">X / DX</th><th style="width:96px">Y / DY</th>
          <th>参数（按键 / 文本 / 网址）</th>
          <th style="width:100px">延时(ms)</th><th style="width:100px">时长(ms)</th>
          <th style="width:170px">操作</th></tr></thead>
          <tbody id="mdStepsBody"></tbody></table>
      </div>
      <div class="empty" id="mdStepsEmpty">还没有步骤：选好动作类型后点「＋ 添加步骤」</div>
      <div class="dim" id="mdPlayInfo" style="font-size:13px;padding:8px 12px;border-radius:9px;background:var(--bg2);border:1px solid var(--line);margin-top:8px">
        未试运行 · 点击「▶ 在当前标签试运行」会用真实鼠标键盘事件在当前页面回放（不会改动脚本文件）
      </div>
      <div class="dim" style="font-size:12.5px;margin-top:8px">
        <b>延时</b>＝该动作开始前等多久；<b>时长</b>＝动作本身持续多久（移动鼠标为滑动时长，点击/滚轮一般留 0）。
        坐标是页面 CSS 像素；按键支持 enter/tab/esc/space/up/down/left/right/home/end/pageup/pagedown/backspace/delete 和单个字符。
        保存后鼠标大师（tools/MouseDash）打开同一份脚本即可直接播放。
      </div>
    </div>"""
rep(old_card, new_card, '脚本列表 + 动作编辑器卡片')

# ---------------- ② 编辑器 JS（替换 prompt 版编辑） ----------------
old_js = """function mdLoad(name) { call('md_script', { name }); }
function mdEdit(name, content) {
  const txt = prompt('编辑脚本 JSON：' + name, content || '[]');
  if (txt === null) return;
  try { JSON.parse(txt); } catch (e) { showToast('JSON 语法错误，未保存：' + e.message); return; }
  call('md_save', { name, content: txt });
}"""

new_js = """/* ---------- 鼠标大师：动作编辑器 ---------- */
let mdSteps = [], mdCurName = '', mdPlayOn = false;
const MD_TYPES = { move: '移动鼠标', click: '左键单击', dblclick: '左键双击', rclick: '右键单击',
                   scroll: '滚轮滚动', key: '按键', text: '输入文本', wait: '等待', goto: '打开网址' };
const MD_KEY_HINT = 'enter/tab/esc/space/up/down/left/right/home/end/pageup/pagedown/backspace/delete';

// 每种动作需要哪些字段
function mdShape(t) {
  if (t === 'move') return { xy: true, dur: true, param: '' };
  if (t === 'click' || t === 'dblclick' || t === 'rclick') return { xy: true, dur: false, param: '' };
  if (t === 'scroll') return { xy: true, dur: false, param: '', dxdy: true };
  if (t === 'key') return { xy: false, dur: false, param: 'key' };
  if (t === 'text') return { xy: false, dur: false, param: 'text' };
  if (t === 'goto') return { xy: false, dur: false, param: 'url' };
  return { xy: false, dur: false, param: '' };            // wait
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
    else if (t === 'key_press') out.push({ type: 'key', key: String(e.key || '').replace(/^Key\\./, ''), time: tm });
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
  if (sh.param) {
    const ph = sh.param === 'key' ? MD_KEY_HINT : (sh.param === 'url' ? 'https://…' : '要输入的文本');
    pCell = `<input data-i="${i}" data-k="${sh.param === 'url' ? 'text' : sh.param}" style="width:100%" placeholder="${ph}" value="${esc(String(s[sh.param] || ''))}">`;
  }
  const durCell = sh.dur ? num('dur', s.dur) : '<span class="dim">—</span>';
  const tCell = `<input data-i="${i}" data-k="time" type="number" step="50" style="width:100%" value="${Math.round((+s.time || 0) * 1000)}" title="毫秒">`;
  return `<tr data-i="${i}">
    <td>${i + 1}</td>
    <td><select data-i="${i}" data-k="type" style="width:100%">${opts}</select></td>
    <td>${xCell}</td><td>${yCell}</td><td>${pCell}</td><td>${tCell}</td><td>${durCell}</td>
    <td style="white-space:nowrap">
      <button class="sm ghost" data-md="up" data-i="${i}" title="上移">↑</button>
      <button class="sm ghost" data-md="down" data-i="${i}" title="下移">↓</button>
      <button class="sm ghost" data-md="dup" data-i="${i}" title="复制">⧉</button>
      <button class="sm danger" data-md="del" data-i="${i}" title="删除">✕</button>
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
  if (k === 'key' || k === 'text') { mdSteps[i][k] = el.value; return; }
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
    mdSteps.push(st);
    renderMdSteps();
  };
  $('#btnMdSave').onclick = () => {
    if (!mdCurName) { showToast('请先从脚本列表里选择脚本'); return; }
    call('md_save', { name: mdCurName, content: JSON.stringify(mdFromSteps(mdSteps)) });
  };
  $('#btnMdSaveAs').onclick = () => {
    const n = prompt('另存为（新脚本名，可省略 .json）', (mdCurName || 'script').replace(/\\.json$/i, '_副本'));
    if (!n) return;
    mdCurName = /\\.json$/i.test(n) ? n : n + '.json';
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
function mdLoad(name) { call('md_script', { name }); }"""
rep(old_js, new_js, '动作编辑器 JS')

# ---------------- ③ 消息分发：md_play 状态 + 载入后打开编辑器 ----------------
rep("""  if (d.type === 'md_script') { const x = d.data || {}; mdEdit(x.name, x.content); }""",
    """  if (d.type === 'md_script') { const x = d.data || {}; mdEdit(x.name, x.content); }
  if (d.type === 'md_play') { mdRenderPlay(d.data || {}); }""",
    'md_play 状态分发')

# ---------------- ④ 初始化时绑定编辑器 ----------------
rep("""bindPushForm();
bindKwSForm();
call('init', {});""",
    """bindPushForm();
bindKwSForm();
bindMdEditor();
call('init', {});""", '初始化绑定编辑器')

# ---------------- ⑤ 列表加「编辑」提示（步骤数文案） ----------------
rep("""      <td>${x.events || 0}</td><td>${fmtSize(x.size)}</td><td>${fmtTime(x.mtime)}</td>""",
    """      <td>${x.events || 0}</td><td>${fmtSize(x.size)}</td><td>${fmtTime(x.mtime)}</td>""",
    '列表列（保持）')

print('done')
