# -*- coding: utf-8 -*-
p = 'panel/panel.html'
s = open(p, encoding='utf-8').read()

o1 = """<label style="display:flex;align-items:center;gap:7px;flex:1 1 100%"><input type="checkbox" id="setAIFilter" style="accent-color:#7c3aed"> 预警 AI 研判（等同信息流面板「AI研判」勾选：敏感命中/手工拖入的预警先经大模型研判再入库，采集信息同步剔除广告等无效内容）</label>"""
n1 = """<label style="display:flex;align-items:center;gap:7px;flex:1 1 100%"><input type="checkbox" id="setAIFilter" style="accent-color:#7c3aed"> 信息流 AI 过滤（等同信息流面板「AI过滤」勾选：采集内容经大模型剔除广告等无效信息后再入流）</label>
        <label style="display:flex;align-items:center;gap:7px;flex:1 1 100%">AI 过滤提示词（AI 过滤时作为系统要求；留空=默认）
          <textarea id="llmFilterPrompt" rows="3" style="width:100%;font-size:12px;margin-top:4px" placeholder="你是信息流内容质量审核员…剔除广告、营销推广、纯导航等无效信息，只输出应保留序号 JSON 数组"></textarea></label>"""
print('o1 count:', s.count(o1))
assert s.count(o1) == 1
s = s.replace(o1, n1)

o2 = "  set('#llmBase'); set('#llmModel'); set('#llmKey'); set('#llmPrompt');"
n2 = "  set('#llmBase'); set('#llmModel'); set('#llmKey'); set('#llmPrompt'); set('#llmFilterPrompt');"
print('o2 count:', s.count(o2))
assert s.count(o2) == 1
s = s.replace(o2, n2)

o3 = """    sb.onclick = () => call('llm_set', {base: $('#llmBase').value.trim(), model: $('#llmModel').value.trim(),
      key: $('#llmKey').value.trim(), prompt: $('#llmPrompt').value, aifilter: $('#setAIFilter').checked ? '1' : '0'});"""
n3 = """    sb.onclick = () => call('llm_set', {base: $('#llmBase').value.trim(), model: $('#llmModel').value.trim(),
      key: $('#llmKey').value.trim(), prompt: $('#llmPrompt').value, aifilter: $('#setAIFilter').checked ? '1' : '0',
      filter_prompt: $('#llmFilterPrompt').value});"""
print('o3 count:', s.count(o3))
assert s.count(o3) == 1
s = s.replace(o3, n3)

open(p, 'w', encoding='utf-8').write(s)
print('panel split ok')
