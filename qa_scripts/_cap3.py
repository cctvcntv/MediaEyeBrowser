# -*- coding: utf-8 -*-
p = 'panel/panel.html'
s = open(p, encoding='utf-8').read()

# ===== H1) 预警管理页表格上方状态条 =====
o1 = '''      <div class="scroll-y" id="alScroll" style="max-height:340px">'''
n1 = '''      <div class="aigb" id="aiGateBar" style="display:none;font-size:11.5px;padding:3px 10px;border-radius:8px;background:rgba(124,58,237,.12);color:#8b5cf6;margin:0 0 6px"></div>
      <div class="scroll-y" id="alScroll" style="max-height:340px">'''
assert s.count(o1) == 1
s = s.replace(o1, n1)

# ===== H2) 系统设置卡文案改名 =====
o2 = '信息流 AI 过滤（等同信息流面板「AI过滤」勾选，剔除广告等无效信息后入流）'
n2 = '预警 AI 研判（等同信息流面板「AI研判」勾选：敏感命中/手工拖入的预警先经大模型研判再入库，采集信息同步剔除广告等无效内容）'
assert s.count(o2) == 1
s = s.replace(o2, n2)

# ===== H3) renderGateBar + listener + refreshAll =====
o3 = "  if (d.type === 'toast') { showToast(d.msg || '', d.err ? 1 : 0); }"
n3 = o3 + "\n  if (d.type === 'ai_gate_state') { P.aiGate = (d.txt || ''); renderGateBar(); }"
assert s.count(o3) == 1
s = s.replace(o3, n3)

o4 = 'function showToast(t, err) {'
n4 = '''// 预警 AI 研判过程状态条（预警管理页表格上方；文本来自 C++ 门卫队列）
function renderGateBar() {
  const el = $('#aiGateBar');
  if (!el) return;
  const txt = P.aiGate || '';
  if (txt) { el.style.display = ''; el.textContent = '🧠 ' + txt; }
  else el.style.display = 'none';
}
function showToast(t, err) {'''
assert s.count(o4) == 1
s = s.replace(o4, n4)

o5 = "  renderLlmForm(); bindLlm(); renderAlertInsight();\n  drawAnalysis(true);"
n5 = "  renderLlmForm(); bindLlm(); renderAlertInsight();\n  drawAnalysis(true);\n  renderGateBar();"
assert s.count(o5) == 1
s = s.replace(o5, n5)

open(p, 'w', encoding='utf-8').write(s)
print('panel ok')
