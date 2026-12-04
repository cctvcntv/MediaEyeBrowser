# -*- coding: utf-8 -*-
"""p271: 翻译引擎页生产级状态卡 + 引擎切换即时生效反馈
- 新增 tr_status 渲染（引擎/网关/本地服务/大模型渠道/累计请求段数/失败/最近错误）
- 引擎单选切换后：写 ini → 刷新状态卡 + 顶部提示实际生效引擎
- 进入栏目即拉取状态；断网/缺渠道时给出可操作建议
"""
import io, sys

PNL = r"D:\AIbrower\MediaEyeBrowser\panel\panel.html"
done = []


def patch(path, edits):
    s = io.open(path, encoding="utf-8", newline="").read()
    for tag, old, new, cnt in edits:
        n = s.count(old)
        if n != cnt:
            print("[FAIL] %s/%s 期望 %d 实际 %d\n  %r" % (path, tag, cnt, n, old[:150]))
            sys.exit(1)
        s = s.replace(old, new, cnt)
        done.append(tag)
    io.open(path, "w", encoding="utf-8", newline="").write(s)


patch(PNL, [
    # 1) 状态卡 HTML（放在引擎选择卡之后）
    ("1 状态卡",
     '''    <div class="grid g2">
      <div class="card"><h3>原文 <span class="dim" style="font-size:12px">— 粘贴待翻译文本</span></h3>''',
     '''    <div class="card" id="trStatusCard">
      <h3><span class="dot" style="background:linear-gradient(135deg,#22c55e,#0ea5e9)"></span>引擎状态
        <span class="dim" style="font-size:12px">— 整页翻译与下方对照翻译共用同一引擎</span></h3>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px;margin-top:6px">
        <div><div class="dim" style="font-size:12px">当前引擎</div><div id="trStEngine" style="font-weight:600">—</div></div>
        <div><div class="dim" style="font-size:12px">翻译网关</div><div id="trStGate">—</div></div>
        <div><div class="dim" style="font-size:12px">本地服务 (18460)</div><div id="trStLocal">—</div></div>
        <div><div class="dim" style="font-size:12px">大模型渠道</div><div id="trStLlm">—</div></div>
        <div><div class="dim" style="font-size:12px">累计请求 / 段数</div><div id="trStStat">—</div></div>
        <div><div class="dim" style="font-size:12px">失败 / 回退</div><div id="trStFail">—</div></div>
      </div>
      <div class="dim" id="trStErr" style="font-size:12px;margin-top:8px;color:var(--err)"></div>
      <div style="margin-top:8px"><button type="button" class="ghost" id="btnTrStatus">刷新状态</button>
        <span class="dim" style="font-size:12px">日志：logs\\translate.log</span></div>
    </div>
    <div class="grid g2">
      <div class="card"><h3>原文 <span class="dim" style="font-size:12px">— 粘贴待翻译文本</span></h3>''', 1),

    # 2) 分发 tr_status
    ("2 分发",
     "  if (d.type === 'llm_models') { onModels(d.data || {}); }",
     '''  if (d.type === 'llm_models') { onModels(d.data || {}); }
  if (d.type === 'tr_status') {
    const x = d.data || {};
    const engTxt = x.engine === 'llm' ? '大模型（默认渠道）' : '本地离线模型';
    const set = (id, v, color) => { const e = $('#' + id); if (e) { e.textContent = v; if (color) e.style.color = color; } };
    set('trStEngine', engTxt, 'var(--acc)');
    set('trStGate', x.gate ? '运行中 :18463' : '未启动（开启「译」后自动启动）', x.gate ? 'var(--ok)' : 'var(--dim)');
    set('trStLocal', x.local ? '正常' : '未启动', x.local ? 'var(--ok)' : 'var(--err)');
    set('trStLlm', x.llmReady ? ('已配置 · ' + (x.llmModel || '')) : '未配置（仅有本地引擎可用）', x.llmReady ? 'var(--ok)' : 'var(--err)');
    set('trStStat', (x.req || 0) + ' 次 / ' + (x.segs || 0) + ' 段');
    set('trStFail', (x.fail || 0) + ' / ' + (x.fallback || 0), (x.fail || x.fallback) ? 'var(--err)' : 'var(--dim)');
    set('trStErr', x.lastErr ? ('最近错误：' + x.lastErr) : '');
    $('#trState').textContent = '当前：' + engTxt;
  }''', 1),

    # 3) 切换引擎 → 立即反馈 + 刷新状态
    ("3 引擎切换反馈",
     '''  document.querySelectorAll('input[name=trEngine]').forEach(r => {
    r.onchange = () => call('tr_engine', { engine: r.value });
  });''',
     '''  document.querySelectorAll('input[name=trEngine]').forEach(r => {
    r.onchange = () => {
      call('tr_engine', { engine: r.value });
      $('#trState').textContent = r.value === 'llm' ? '当前：大模型（默认渠道）' : '当前：本地离线模型';
      showToast(r.value === 'llm' ? '已切换到大模型：整页翻译与对照翻译都走大模型（未配置渠道时自动回退本地）'
                                  : '已切换到本地离线模型：完全不出网');
      setTimeout(() => call('tr_status'), 400);
    };
  });
  const bs = $('#btnTrStatus'); if (bs) bs.onclick = () => call('tr_status');
  call('tr_status');''', 1),

    # 4) 进入栏目即拉状态
    ("4 进入栏目",
     "  if (name === 'translate') { bindTranslate(); }",
     "  if (name === 'translate') { bindTranslate(); call('tr_status'); }", 1),

    # 5) 说明文案更新（不再说"整页固定本地"）
    ("5 说明",
     "引擎选择只作用于本页「左右对照翻译」；浏览器<b>整页翻译</b>固定用本地模型（速度优先，避免整页几十次接口调用）。",
     "引擎选择对<b>本页对照翻译</b>与浏览器<b>整页翻译</b>同时生效：选大模型时整页按每批 10 段合并成一次调用；大模型不可用会自动回退本地并在气泡中标注。", 1),
])
print("[OK] panel 应用 %d 处: %s" % (len(done), ", ".join(done)))
