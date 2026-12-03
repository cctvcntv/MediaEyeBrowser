# -*- coding: utf-8 -*-
"""p254c（面板）：新增「翻译设置」「模型设置」两栏
- 左栏导航 + TITLES 增加两项
- 原「大模型」卡片从 系统设置 迁到 模型设置（字段 id 不变，沿用现有 bindLLM）
- 模型设置：渠道列表 / 新增编辑 / 获取模型 / 设为默认 / 删除 / 测试
- 翻译设置：引擎（本地离线 / 大模型）+ 左右对照翻译框
"""
import io, sys

P = r"D:\AIbrower\MediaEyeBrowser\panel\panel.html"
src = io.open(P, encoding="utf-8", newline="").read()
applied = []


def rep(old, new, tag, count=1):
    global src
    n = src.count(old)
    if n != count:
        print("[FAIL] %s 期望 %d 实际 %d" % (tag, count, n))
        print("       %r" % (old[:150],))
        sys.exit(1)
    src = src.replace(old, new, count)
    applied.append(tag)


# ---------------- 1 左栏导航 ----------------
rep('  <div class="nav" data-p="settings"><span class="ico">⚙</span>系统设置</div>',
    '''  <div class="nav" data-p="translate"><span class="ico">译</span>翻译设置</div>
  <div class="nav" data-p="models"><span class="ico">🧩</span>模型设置</div>
  <div class="nav" data-p="settings"><span class="ico">⚙</span>系统设置</div>''',
    "1 导航")

# ---------------- 2 TITLES ----------------
rep("  settings:['系统设置','大模型 · 主题 · 存储管理']};",
    """  translate:['翻译设置','本地离线模型 · 大模型 · 左右对照翻译'],
  models:['模型设置','多渠道 · 获取模型列表 · 默认模型'],
  settings:['系统设置','主题 · 存储管理 · 数据同步']};""",
    "2 TITLES")

# ---------------- 3 把「大模型」卡片整块从系统设置迁走 ----------------
LLM_CARD = '''    <div class="card"><h3><span class="dot" style="background:linear-gradient(135deg,#7c3aed,#2563eb)"></span>大模型 <span class="dim" style="font-size:12px">— OpenAI 兼容 API，用于 AI 过滤 / 单条 AI 研判 / 智能分析</span></h3>
      <form style="margin-top:4px;flex-wrap:wrap">
        <label style="display:flex;align-items:center;gap:7px">接口地址<input id="llmBase" placeholder="https://api.deepseek.com/v1" style="min-width:280px"></label>
        <label style="display:flex;align-items:center;gap:7px">模型名<input id="llmModel" placeholder="deepseek-chat" style="min-width:180px"></label>
        <label style="display:flex;align-items:center;gap:7px;flex:1 1 100%">API Key<input id="llmKey" type="password" placeholder="sk-..." style="min-width:340px;flex:1"></label>
        <label style="display:flex;align-items:center;gap:7px;flex:1 1 100%"><input type="checkbox" id="setAIFilter" style="accent-color:#7c3aed"> 信息流 AI 过滤（等同信息流面板「AI过滤」勾选：采集内容经大模型剔除广告等无效信息后再入流）</label>
        <label style="display:flex;align-items:center;gap:7px;flex:1 1 100%">AI 过滤提示词（AI 过滤时作为系统要求；留空=默认）
          <textarea id="llmFilterPrompt" rows="3" style="width:100%;font-size:13px;margin-top:4px" placeholder="你是信息流内容质量审核员…剔除广告、营销推广、纯导航等无效信息，只输出应保留序号 JSON 数组"></textarea></label>
        <label style="display:flex;align-items:center;gap:7px;flex:1 1 100%">智能分析研判提示词（AI 智能分析时作为系统角色要求）
          <textarea id="llmPrompt" rows="4" style="width:100%;font-size:13px;margin-top:4px" placeholder="你是资深舆情分析师…"></textarea></label>
        <button type="button" id="btnSaveLLM" class="ghost">保存配置</button>
        <button type="button" id="btnTestLLM" class="ghost">测试连接</button>
        <span class="dim" style="font-size:12px">已配置：<span id="llmState">未配置</span></span>
      </form>
    </div>
'''
rep(LLM_CARD,
    '''    <div class="card"><h3><span class="dot" style="background:linear-gradient(135deg,#7c3aed,#2563eb)"></span>大模型 <span class="dim" style="font-size:12px">— 已迁移到左栏「模型设置」：支持多渠道、获取模型列表、默认模型切换</span></h3>
      <div class="dim" style="font-size:13px">当前默认渠道：<b id="llmState">未配置</b> · <a href="javascript:void 0" onclick="switchPage('models')" style="color:var(--acc)">前往模型设置 →</a></div>
    </div>
''',
    "3 系统设置内大模型卡片改为指引")

# ---------------- 4 新增两页（插入在 p-settings 之前） ----------------
NEW_PAGES = '''  <div class="body" id="p-translate">
    <div class="card">
      <h3><span class="dot" style="background:linear-gradient(135deg,#0ea5a4,#2563eb)"></span>翻译引擎
        <span class="dim" style="font-size:12px">— 本地离线模型完全不出网；大模型走「模型设置」里的默认渠道</span></h3>
      <form style="margin-top:4px;flex-wrap:wrap">
        <label style="display:flex;align-items:center;gap:7px"><input type="radio" name="trEngine" value="local" id="trEngLocal"> 本地离线模型（推荐 · MiniMT）</label>
        <label style="display:flex;align-items:center;gap:7px"><input type="radio" name="trEngine" value="llm" id="trEngLLM"> 大模型（默认渠道）</label>
        <label style="display:flex;align-items:center;gap:7px">目标语言
          <select id="trTarget"><option value="zh">中文</option><option value="en">English</option></select></label>
        <span class="dim" style="font-size:12px" id="trState">—</span>
      </form>
    </div>
    <div class="grid g2">
      <div class="card"><h3>原文 <span class="dim" style="font-size:12px">— 粘贴待翻译文本</span></h3>
        <textarea id="trSrc" rows="14" style="width:100%;font-size:14px;line-height:1.7" placeholder="粘贴外文段落，点击下方「翻译」"></textarea>
        <div class="dim" style="font-size:12px;margin-top:6px">字数：<span id="trCount">0</span></div>
      </div>
      <div class="card"><h3>译文 <span class="dim" style="font-size:12px" id="trMeta"></span></h3>
        <textarea id="trDst" rows="14" readonly style="width:100%;font-size:14px;line-height:1.7;background:var(--card2,#f8f9fb)" placeholder="译文显示在这里"></textarea>
        <div class="dim" style="font-size:12px;margin-top:6px">字数：<span id="trOutCount">0</span></div>
      </div>
    </div>
    <div class="card" style="display:flex;gap:10px;flex-wrap:wrap;align-items:center">
      <button type="button" id="btnTranslate" style="background:var(--acc);color:#fff;border:0;border-radius:8px;padding:9px 22px;font-weight:600;cursor:pointer">翻译</button>
      <button type="button" class="ghost" id="btnTrClear">清空</button>
      <button type="button" class="ghost" id="btnTrCopy">复制译文</button>
      <span class="dim" style="font-size:12px">本地引擎需浏览器工具栏「译」图标已启动服务（127.0.0.1:18460）；此处翻译不写库、不留痕。</span>
    </div>
  </div>

  <div class="body" id="p-models">
    <div class="card">
      <h3><span class="dot" style="background:linear-gradient(135deg,#7c3aed,#2563eb)"></span>大模型渠道
        <span class="dim" style="font-size:12px">— 可配置多个 OpenAI 兼容渠道；AI 过滤 / 单条研判 / 智能分析 / 大模型翻译统一走「默认渠道」</span></h3>
      <div id="chList" class="dim" style="font-size:13px">加载中…</div>
    </div>

    <div class="card"><h3><span class="dot"></span>新增 / 编辑渠道</h3>
      <form style="margin-top:4px;flex-wrap:wrap" onsubmit="return false">
        <label style="display:flex;align-items:center;gap:7px">渠道名称<input id="chName" placeholder="如 DeepSeek 主力" style="min-width:200px"></label>
        <label style="display:flex;align-items:center;gap:7px">接口地址<input id="chBase" placeholder="https://api.deepseek.com/v1" style="min-width:300px"></label>
        <label style="display:flex;align-items:center;gap:7px;flex:1 1 100%">API Key<input id="chKey" type="password" placeholder="留空 = 不修改已保存的 Key" style="min-width:340px;flex:1"></label>
        <label style="display:flex;align-items:center;gap:7px">默认模型
          <input id="chModel" placeholder="deepseek-chat" list="chModelList" style="min-width:220px">
          <datalist id="chModelList"></datalist></label>
        <button type="button" class="ghost" id="btnFetchModels">获取模型</button>
        <button type="button" class="ghost" id="btnSaveCh">保存渠道</button>
        <button type="button" class="ghost" id="btnNewCh">清空表单</button>
        <span class="dim" style="font-size:12px" id="chMsg"></span>
      </form>
      <div class="dim" style="font-size:12px;margin-top:6px">「获取模型」会调用 <code>{接口地址}/models</code>（OpenAI 兼容），返回结果填入下拉候选；Key 在本机用 Windows DPAPI 加密后入库。</div>
    </div>

    <div class="card"><h3><span class="dot" style="background:linear-gradient(135deg,#7c3aed,#2563eb)"></span>AI 行为 <span class="dim" style="font-size:12px">— 作用于信息流 AI 过滤与智能分析</span></h3>
      <form style="margin-top:4px;flex-wrap:wrap">
        <label style="display:flex;align-items:center;gap:7px;flex:1 1 100%"><input type="checkbox" id="setAIFilter" style="accent-color:#7c3aed"> 信息流 AI 过滤（采集内容经大模型剔除广告等无效信息后再入流）</label>
        <label style="display:flex;align-items:center;gap:7px;flex:1 1 100%">AI 过滤提示词（留空=默认）
          <textarea id="llmFilterPrompt" rows="3" style="width:100%;font-size:13px;margin-top:4px" placeholder="你是信息流内容质量审核员…只输出应保留序号 JSON 数组"></textarea></label>
        <label style="display:flex;align-items:center;gap:7px;flex:1 1 100%">智能分析研判提示词
          <textarea id="llmPrompt" rows="4" style="width:100%;font-size:13px;margin-top:4px" placeholder="你是资深舆情分析师…"></textarea></label>
        <input type="hidden" id="llmBase"><input type="hidden" id="llmModel"><input type="hidden" id="llmKey">
        <button type="button" id="btnSaveLLM" class="ghost">保存行为配置</button>
        <button type="button" id="btnTestLLM" class="ghost">测试默认渠道连接</button>
      </form>
    </div>
  </div>

'''
rep('  <div class="body" id="p-settings">', NEW_PAGES + '  <div class="body" id="p-settings">', "4 新增两页")

# ---------------- 5 switchPage 钩子 ----------------
rep("  if (name === 'settings') { bindSync(); call('sync_get'); bindBackup(); call('backup_get'); }",
    """  if (name === 'models') { bindModels(); call('llm_ch_list'); bindLLM(); }
  if (name === 'translate') { bindTranslate(); }
  if (name === 'settings') { bindSync(); call('sync_get'); bindBackup(); call('backup_get'); }""",
    "5 switchPage 钩子")

# ---------------- 6 消息处理 ----------------
rep("  if (d.type === 'post_done') { showToast(typeof d.data === 'string' ? d.data : '操作完成'); reqStream(stPage); }",
    """  if (d.type === 'post_done') { showToast(typeof d.data === 'string' ? d.data : '操作完成'); reqStream(stPage); }
  if (d.type === 'llm_models') { onModels(d.data || {}); }
  if (d.type === 'tr_llm') {
    const x = d.data || {};
    const dst = $('#trDst');
    if (x.ok && x.text) { dst.value = x.text; $('#trMeta').textContent = '· 大模型 · ' + (x.ms || 0) + ' ms'; }
    else { dst.value = ''; showToast(x.msg || '大模型翻译失败'); }
    $('#trOutCount').textContent = (dst.value || '').length;
    const b = $('#btnTranslate'); if (b) { b.textContent = '翻译'; b.disabled = false; }
  }""",
    "6 消息处理")

# ---------------- 7 JS 逻辑（追加在文件尾部脚本内） ----------------
JS = '''
/* ---------- 模型设置（多渠道） ---------- */
let chEditId = 0;
function renderChannels() {
  const box = $('#chList'); if (!box) return;
  const arr = (P && P.llmChannels) || [];
  if (!arr.length) { box.innerHTML = '<span class="dim">尚未配置渠道。填写下方表单后点「保存渠道」；原有单渠道配置会在首次启动时自动迁移。</span>'; return; }
  box.innerHTML = arr.map(c => {
    const badge = c.isDefault
      ? '<span style="background:var(--acc);color:#fff;border-radius:6px;padding:1px 7px;font-size:11px;margin-left:6px">默认</span>'
      : '';
    const key = c.hasKey ? 'Key 已保存' : '<span style="color:#e0533d">Key 未设置</span>';
    return `<div style="display:flex;align-items:center;gap:10px;padding:9px 0;border-top:1px solid var(--line)">
      <div style="flex:1;min-width:0">
        <div style="font-weight:600">${esc(c.name || c.base)}${badge}</div>
        <div class="dim" style="font-size:12px">${esc(c.base)} · 模型 ${esc(c.model || '（未选）')} · ${key}</div>
      </div>
      <button class="ghost sm" onclick="editChannel(${c.id})">编辑</button>
      <button class="ghost sm" onclick="defaultChannel(${c.id})">设为默认</button>
      <button class="ghost sm" onclick="testChannel(${c.id})">测试</button>
      <button class="ghost sm" onclick="delChannel(${c.id})">删除</button>
    </div>`;
  }).join('');
}
function bindModels() {
  const f = $('#btnFetchModels'); if (!f || f.__b) return;
  f.__b = 1;
  f.onclick = () => {
    $('#chMsg').textContent = '正在获取模型…';
    call('llm_models', { base: $('#chBase').value.trim(), key: $('#chKey').value.trim(), id: chEditId });
  };
  $('#btnSaveCh').onclick = () => {
    const base = $('#chBase').value.trim();
    if (!base) { showToast('请填写接口地址'); return; }
    call('llm_ch_save', { id: chEditId, name: $('#chName').value.trim(), base,
      key: $('#chKey').value.trim(), model: $('#chModel').value.trim(),
      models: Array.from(($('#chModelList') || {}).children || []).map(o => o.value).join(',') });
    chEditId = 0; $('#chKey').value = '';
  };
  $('#btnNewCh').onclick = () => resetChannelForm();
}
function resetChannelForm() {
  chEditId = 0;
  ['#chName', '#chBase', '#chKey', '#chModel'].forEach(s => { const e = $(s); if (e) e.value = ''; });
  const dl = $('#chModelList'); if (dl) dl.innerHTML = '';
  const m = $('#chMsg'); if (m) m.textContent = '';
}
function editChannel(id) {
  const c = ((P && P.llmChannels) || []).find(x => x.id === id); if (!c) return;
  chEditId = id;
  $('#chName').value = c.name || ''; $('#chBase').value = c.base || '';
  $('#chModel').value = c.model || ''; $('#chKey').value = '';
  const dl = $('#chModelList'); if (dl) dl.innerHTML = (c.models || '').split(',').filter(Boolean)
    .map(m => `<option value="${esc(m)}">`).join('');
  $('#chMsg').textContent = '正在编辑：' + (c.name || c.base) + '（Key 留空表示不修改）';
  $('#p-models').scrollIntoView({ behavior: 'smooth', block: 'start' });
}
function defaultChannel(id) { call('llm_ch_default', { id }); }
function testChannel(id) { call('llm_ch_test', { id }); showToast('正在测试渠道连通性…'); }
function delChannel(id) { if (confirm('确定删除该渠道？')) call('llm_ch_del', { id }); }
function onModels(x) {
  const dl = $('#chModelList'); if (!dl) return;
  const list = x.models || [];
  dl.innerHTML = list.map(m => `<option value="${esc(m)}">`).join('');
  $('#chMsg').textContent = x.ok ? ('已获取 ' + list.length + ' 个模型，点击输入框选择')
                                 : (x.msg || '获取失败');
  if (x.ok && list.length && !$('#chModel').value) $('#chModel').value = list[0];
}

/* ---------- 翻译设置（左右对照） ---------- */
function bindTranslate() {
  const b = $('#btnTranslate'); if (!b || b.__b) return;
  b.__b = 1;
  document.querySelectorAll('input[name=trEngine]').forEach(r => {
    r.onchange = () => call('tr_engine', { engine: r.value });
  });
  $('#trSrc').oninput = () => { $('#trCount').textContent = ($('#trSrc').value || '').length; };
  b.onclick = doTranslate;
  $('#btnTrClear').onclick = () => { $('#trSrc').value = ''; $('#trDst').value = ''; $('#trCount').textContent = 0; $('#trOutCount').textContent = 0; $('#trMeta').textContent = ''; };
  $('#btnTrCopy').onclick = async () => {
    const t = $('#trDst').value; if (!t) return;
    try { await navigator.clipboard.writeText(t); showToast('译文已复制'); }
    catch { $('#trDst').select(); document.execCommand('copy'); showToast('译文已复制'); }
  };
  const eng = (P && P.trEngine) || 'local';
  const r = document.querySelector('input[name=trEngine][value="' + eng + '"]');
  if (r) r.checked = true;
  $('#trState').textContent = eng === 'llm' ? '当前：大模型（默认渠道）' : '当前：本地离线模型';
}
async function doTranslate() {
  const src = ($('#trSrc').value || '').trim();
  if (!src) { showToast('请先粘贴要翻译的文本'); return; }
  const target = $('#trTarget').value || 'zh';
  const eng = (document.querySelector('input[name=trEngine]:checked') || {}).value || 'local';
  const btn = $('#btnTranslate'), dst = $('#trDst');
  btn.disabled = true; btn.textContent = '翻译中…';
  const t0 = Date.now();
  if (eng === 'llm') { call('tr_llm', { text: src, target }); return; }
  try {
    const r = await fetch('http://127.0.0.1:18460/translate', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ texts: [src], from: 'auto', to: target })
    });
    const j = await r.json();
    if (!j.ok) throw new Error(j.error || '翻译失败');
    dst.value = (j.texts || [])[0] || '';
    $('#trMeta').textContent = '· 本地模型 · ' + (Date.now() - t0) + ' ms · 源语言 ' + (j.from || '?') + (j.pivot ? ' · 经英语中转' : '');
  } catch (e) {
    dst.value = '';
    showToast('本地翻译服务不可用：' + (e.message || e) + '（请先在浏览器工具栏点击「译」启动）');
  } finally {
    $('#trOutCount').textContent = (dst.value || '').length;
    btn.disabled = false; btn.textContent = '翻译';
  }
}

'''
anchor = "window.switchPage = switchPage;"
rep(anchor, JS + anchor, "7 JS 逻辑")

# refreshAll 里补一次渠道渲染（init 时 P 已有数据）
rep("function refreshAll() {", "function refreshAll() {\n  try { renderChannels(); bindTranslate(); } catch (e) {}", 1, )

io.open(P, "w", encoding="utf-8", newline="").write(src)
print("[OK] panel.html 应用 %d 处：" % len(applied))
for a in applied:
    print("     -", a)
